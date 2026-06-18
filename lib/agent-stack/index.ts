import * as cdk from "aws-cdk-lib";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as iam from "aws-cdk-lib/aws-iam";
import * as logs from "aws-cdk-lib/aws-logs";
import * as sfn from "aws-cdk-lib/aws-stepfunctions";
import * as tasks from "aws-cdk-lib/aws-stepfunctions-tasks";
import * as sns from "aws-cdk-lib/aws-sns";
import * as events from "aws-cdk-lib/aws-events";
import * as targets from "aws-cdk-lib/aws-events-targets";
import * as cr from "aws-cdk-lib/custom-resources";
import * as codebuild from "aws-cdk-lib/aws-codebuild";
import { Construct } from "constructs";
import * as path from "path";
import { Shared } from "../shared";
import { SystemConfig } from "../shared/types";
import { NagSuppressions } from "cdk-nag";
import { RuntimeMappingTableConstruct } from "./runtime-mapping-table-construct";
import { ProxyLambdaConstruct } from "./proxy-lambda-construct";
import { GatewayConstruct } from "./gateway-construct";
import { AgentRegistrationConstruct } from "./agent-registration-construct";
import { AgentTokenConstruct } from "./agent-token-construct";
import { TestExternalAgentConstruct } from "./test-external-agent-construct";
import * as cognito from "aws-cdk-lib/aws-cognito";
import * as lambdaEventSources from "aws-cdk-lib/aws-lambda-event-sources";

export interface AgentStackProps {
  readonly shared: Shared;
  readonly config: SystemConfig;
  readonly messagesTopic: sns.Topic;
  readonly ragEngines?: {
    workspacesTable: dynamodb.ITable;
    openSearchCollectionEndpoint?: string;
  };
  /**
   * Cognito User Pool — AgentTokenConstruct의 REST API Gateway Authorizer용.
   * 구독자가 /oauth/token, /oauth/revoke를 호출할 때 Cognito ID 토큰으로 인증한다.
   */
  readonly userPool?: cognito.IUserPool;
}

export class AgentStack extends Construct {
  public readonly agentsTable: dynamodb.Table;
  public readonly runtimeMappingTable: dynamodb.Table;
  public readonly agentArtifactsBucket: s3.IBucket;
  public readonly deploymentStateMachine: sfn.StateMachine;
  public readonly cleanupAgentResourcesFunction: lambda.Function;
  public readonly agentRegistrationFunction: lambda.Function;
  public readonly gatewayUrl: string;
  public readonly gatewayId: string;
  public readonly gatewayArn: string;
  public readonly gatewayExecutionRoleArn: string;
  public readonly proxyLambdaArn: string;
  public readonly usWest2BucketName: string;
  public readonly agentTeamsTable: dynamodb.Table;
  public readonly agentCatalogTable: dynamodb.Table;
  public readonly agentSubscriptionsTable: dynamodb.Table;
  public readonly agentTokenDenylistTable?: dynamodb.Table;
  public readonly agentTokenIssuerUrl?: string;
  public readonly agentTokenTokenEndpoint?: string;
  public readonly agentTokenRevocationEndpoint?: string;
  public readonly agentTokenJwksUri?: string;
  public readonly testExternalAgentUrl?: string;

  constructor(scope: Construct, id: string, props: AgentStackProps) {
    super(scope, id);

    // Generate a deterministic random 4-character suffix for S3 bucket names
    // This prevents naming conflicts across deployments while remaining stable across updates
    // cdk.Names.uniqueId() is deterministic based on construct path, so it won't change on stack updates
    // 🚨 (원복) 효과없음!
    // const randomSuffix = cdk.Names.uniqueId(this).slice(-4).toLowerCase();

    // ========================================================================
    // DynamoDB Table for Agent Metadata
    // ========================================================================
    const agentsTable = new dynamodb.Table(this, "AgentsTable", {
      partitionKey: { name: "agentId", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      removalPolicy:
        props.config.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN
          : cdk.RemovalPolicy.DESTROY,
      stream: dynamodb.StreamViewType.NEW_AND_OLD_IMAGES,
    });

    // GSI for querying by userId
    agentsTable.addGlobalSecondaryIndex({
      indexName: "byUserId",
      partitionKey: { name: "userId", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "createdAt", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    // GSI for querying by agentName (used by Proxy Lambda)
    agentsTable.addGlobalSecondaryIndex({
      indexName: "byAgentName",
      partitionKey: { name: "agentName", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    // GSI for querying by userId + agentName (for duplicate check)
    agentsTable.addGlobalSecondaryIndex({
      indexName: "byUserIdAndAgentName",
      partitionKey: { name: "userId", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "agentName", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    // ========================================================================
    // Runtime Mapping Table for Multi-Agent Gateway
    // ========================================================================
    const runtimeMappingTableConstruct = new RuntimeMappingTableConstruct(
      this,
      "RuntimeMappingTable",
      {
        retainOnDelete: props.config.retainOnDelete,
        logRetention: props.config.logRetention,
      }
    );

    const runtimeMappingTable = runtimeMappingTableConstruct.table;

    // ========================================================================
    // Proxy Lambda for Multi-Agent Gateway
    // ========================================================================
    const proxyLambdaConstruct = new ProxyLambdaConstruct(
      this,
      "ProxyLambda",
      {
        agentsTable: agentsTable,  // Changed from runtimeMappingTable
        config: props.config,
      }
    );

    const proxyLambda = proxyLambdaConstruct.lambdaFunction;

    // Grant proxy lambda access to catalog table for external agent lookup
    // (env var and permissions added after agentCatalogTable creation below)

    // ========================================================================
    // AgentCore Gateway for Multi-Agent Orchestration
    // ========================================================================
    const gatewayConstruct = new GatewayConstruct(this, "Gateway", {
      proxyLambdaArn: proxyLambda.functionArn,
      shared: props.shared,
      config: props.config,
    });

    // Store Gateway properties for use by other constructs
    const gatewayUrl = gatewayConstruct.gatewayUrl;
    const gatewayId = gatewayConstruct.gatewayId;
    const gatewayArn = gatewayConstruct.gatewayArn;

    // ========================================================================
    // Agent Registration Lambda for Dynamic Gateway Target Registration
    // ========================================================================
    const agentRegistrationConstruct = new AgentRegistrationConstruct(
      this,
      "AgentRegistration",
      {
        gatewayId: gatewayId,
        gatewayArn: gatewayArn,
        proxyLambdaArn: proxyLambda.functionArn,
        agentsTable: agentsTable,  // Changed from runtimeMappingTable
      }
    );

    const agentRegistrationLambda = agentRegistrationConstruct.lambdaFunction;

    // ========================================================================
    // S3 Bucket for Agent Artifacts (ap-northeast-2)
    // ========================================================================
    // Create S3 bucket in ap-northeast-2 (same region as CAESAR stack)
    // This simplifies the architecture by avoiding cross-region EventBridge setup
    const agentArtifactsBucket = new s3.Bucket(this, "AgentArtifactsBucket", {
      // bucketName: `agentcore-artifacts-${cdk.Aws.REGION}-${cdk.Aws.ACCOUNT_ID}-${randomSuffix}`,
      bucketName: `agentcore-artifacts-${cdk.Aws.REGION}-${cdk.Aws.ACCOUNT_ID}`,
      versioned: true,
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      enforceSSL: true, // Require SSL/TLS for all requests
      removalPolicy: cdk.RemovalPolicy.DESTROY,
      autoDeleteObjects: true,
      cors: [
        {
          allowedHeaders: ["*"],
          allowedMethods: [
            s3.HttpMethods.GET,
            s3.HttpMethods.PUT,
            s3.HttpMethods.POST,
            s3.HttpMethods.DELETE,
            s3.HttpMethods.HEAD,
          ],
          allowedOrigins: ["*"],
          exposedHeaders: ["ETag"],
          maxAge: 3000,
        },
      ],
      eventBridgeEnabled: true, // Enable EventBridge notifications
      lifecycleRules: [
        {
          id: "DeleteOldVersions",
          enabled: true,
          noncurrentVersionExpiration: cdk.Duration.days(90),
        },
      ],
    });

    // ========================================================================
    // S3 Bucket for AgentCore Deployment (us-west-2)
    // ========================================================================
    // Create S3 bucket in us-west-2 using Custom Resource Lambda
    // This bucket is used by AgentCore Runtime to load agent code
    // const usWest2BucketName = `bedrock-agentcore-sources-${cdk.Aws.ACCOUNT_ID}-us-west-2-${randomSuffix}`;
    const usWest2BucketName = `bedrock-agentcore-codebuild-sources-${cdk.Aws.ACCOUNT_ID}-us-west-2`;

    // Lambda function to configure S3 bucket with all settings sequentially
    // This prevents "conflicting conditional operation" errors
    const configureS3BucketFunction = new lambda.Function(
      this,
      "ConfigureS3Bucket",
      {
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/configure-s3-bucket")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(5),
        memorySize: 256,
        logGroup: new logs.LogGroup(this, "ConfigureS3BucketLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        environment: {
          ...props.shared.defaultEnvironmentVariables,
        },
      }
    );

    // Grant S3 permissions to Lambda
    // Note: HeadBucket requires s3:ListBucket permission per AWS documentation
    const s3BucketPolicy = configureS3BucketFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "s3:CreateBucket",
          "s3:ListBucket",
          "s3:GetBucketLocation",
          "s3:PutBucketVersioning",
          "s3:GetBucketVersioning",
          "s3:PutEncryptionConfiguration",
          "s3:GetEncryptionConfiguration",
          "s3:PutBucketPublicAccessBlock",
          "s3:GetBucketPublicAccessBlock",
          "s3:ListBucketVersions",
          "s3:DeleteObject",
          "s3:DeleteObjectVersion",
          "s3:DeleteBucket",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:s3:::${usWest2BucketName}`,
          `arn:${cdk.Aws.PARTITION}:s3:::${usWest2BucketName}/*`,
        ],
      })
    );

    // Custom Resource to invoke Lambda
    const configureUsWest2Bucket = new cdk.CustomResource(
      this,
      "ConfigureUsWest2Bucket",
      {
        serviceToken: configureS3BucketFunction.functionArn,
        properties: {
          BucketName: usWest2BucketName,
          Region: "us-west-2",
        },
      }
    );

    // CRITICAL: Ensure IAM role policy is attached before Custom Resource executes
    // This prevents "403 Forbidden" errors due to IAM eventual consistency
    if (configureS3BucketFunction.role) {
      configureUsWest2Bucket.node.addDependency(configureS3BucketFunction.role);
    }

    // ========================================================================
    // ECR Repository for Container Deployments (us-west-2)
    // ========================================================================
    // Create ECR repository in us-west-2 (same region as AgentCore)
    // AgentCore requires container images to be in the same region
    const usWest2EcrRepositoryName = "bedrock-agentcore-agents";

    // Create ECR repository in us-west-2 using Custom Resource
    const createUsWest2EcrRepository = new cr.AwsCustomResource(
      this,
      "CreateUsWest2EcrRepository",
      {
        onCreate: {
          service: "ECR",
          action: "createRepository",
          parameters: {
            repositoryName: usWest2EcrRepositoryName,
            imageScanningConfiguration: {
              scanOnPush: true,
            },
            imageTagMutability: "MUTABLE",
            encryptionConfiguration: {
              encryptionType: "AES256",
            },
          },
          region: "us-west-2",
          physicalResourceId: cr.PhysicalResourceId.of("UsWest2EcrRepositoryCreation"),
        },
        onDelete: props.config.retainOnDelete
          ? undefined
          : {
              service: "ECR",
              action: "deleteRepository",
              parameters: {
                repositoryName: usWest2EcrRepositoryName,
                force: true, // Delete even if images exist
              },
              region: "us-west-2",
            },
        policy: cr.AwsCustomResourcePolicy.fromStatements([
          new iam.PolicyStatement({
            actions: [
              "ecr:CreateRepository",
              "ecr:DeleteRepository",
              "ecr:DescribeRepositories",
              "ecr:PutImageScanningConfiguration",
              "ecr:PutImageTagMutability",
              "ecr:PutEncryptionConfiguration",
              "ecr:ListImages",
              "ecr:BatchDeleteImage",
            ],
            resources: [
              `arn:${cdk.Aws.PARTITION}:ecr:us-west-2:${cdk.Aws.ACCOUNT_ID}:repository/${usWest2EcrRepositoryName}`,
            ],
          }),
        ]),
      }
    );

    // Set lifecycle policy on us-west-2 ECR repository
    const setUsWest2EcrLifecyclePolicy = new cr.AwsCustomResource(
      this,
      "SetUsWest2EcrLifecyclePolicy",
      {
        onCreate: {
          service: "ECR",
          action: "putLifecyclePolicy",
          parameters: {
            repositoryName: usWest2EcrRepositoryName,
            lifecyclePolicyText: JSON.stringify({
              rules: [
                {
                  rulePriority: 1,
                  description: "Remove untagged images after 7 days",
                  selection: {
                    tagStatus: "untagged",
                    countType: "sinceImagePushed",
                    countUnit: "days",
                    countNumber: 7,
                  },
                  action: {
                    type: "expire",
                  },
                },
                {
                  rulePriority: 2,
                  description: "Keep last 10 images per agent",
                  selection: {
                    tagStatus: "any",
                    countType: "imageCountMoreThan",
                    countNumber: 10,
                  },
                  action: {
                    type: "expire",
                  },
                },
              ],
            }),
          },
          region: "us-west-2",
          physicalResourceId: cr.PhysicalResourceId.of("UsWest2EcrLifecyclePolicy"),
        },
        policy: cr.AwsCustomResourcePolicy.fromStatements([
          new iam.PolicyStatement({
            actions: [
              "ecr:PutLifecyclePolicy",
              "ecr:GetLifecyclePolicy",
            ],
            resources: [
              `arn:${cdk.Aws.PARTITION}:ecr:us-west-2:${cdk.Aws.ACCOUNT_ID}:repository/${usWest2EcrRepositoryName}`,
            ],
          }),
        ]),
      }
    );
    setUsWest2EcrLifecyclePolicy.node.addDependency(createUsWest2EcrRepository);

    // Set repository policy to allow AgentCore service principal
    const setUsWest2EcrRepositoryPolicy = new cr.AwsCustomResource(
      this,
      "SetUsWest2EcrRepositoryPolicy",
      {
        onCreate: {
          service: "ECR",
          action: "setRepositoryPolicy",
          parameters: {
            repositoryName: usWest2EcrRepositoryName,
            policyText: JSON.stringify({
              Version: "2012-10-17",
              Statement: [
                {
                  Sid: "AllowAgentCorePull",
                  Effect: "Allow",
                  Principal: {
                    Service: "bedrock-agentcore.amazonaws.com",
                  },
                  Action: [
                    "ecr:GetDownloadUrlForLayer",
                    "ecr:BatchGetImage",
                    "ecr:BatchCheckLayerAvailability",
                  ],
                },
              ],
            }),
          },
          region: "us-west-2",
          physicalResourceId: cr.PhysicalResourceId.of("UsWest2EcrRepositoryPolicy"),
        },
        policy: cr.AwsCustomResourcePolicy.fromStatements([
          new iam.PolicyStatement({
            actions: [
              "ecr:SetRepositoryPolicy",
              "ecr:GetRepositoryPolicy",
              "ecr:DeleteRepositoryPolicy",
            ],
            resources: [
              `arn:${cdk.Aws.PARTITION}:ecr:us-west-2:${cdk.Aws.ACCOUNT_ID}:repository/${usWest2EcrRepositoryName}`,
            ],
          }),
        ]),
      }
    );
    setUsWest2EcrRepositoryPolicy.node.addDependency(createUsWest2EcrRepository);

    // Reference to us-west-2 ECR repository for permissions
    const usWest2EcrRepositoryArn = `arn:${cdk.Aws.PARTITION}:ecr:us-west-2:${cdk.Aws.ACCOUNT_ID}:repository/${usWest2EcrRepositoryName}`;
    const usWest2EcrRepositoryUri = `${cdk.Aws.ACCOUNT_ID}.dkr.ecr.us-west-2.amazonaws.com/${usWest2EcrRepositoryName}`;

    // Reference to us-west-2 bucket for permissions
    const usWest2BucketRef = s3.Bucket.fromBucketName(
      this,
      "UsWest2BucketRef",
      usWest2BucketName
    );

    // Note: CDK Nag suppressions for Custom Resource Lambda functions
    // are handled in the parent stack (ax-on-mastery-stack.ts, or aws-genai-caesar-stack.ts for example) because this construct
    // is now inside a nested stack and the resource paths are different.

    // ========================================================================
    // Lambda Functions
    // ========================================================================

    // 0. Validate Agent ZIP
    // This Lambda validates the uploaded agent ZIP file structure and detects the entrypoint
    const validateAgentZipFunction = new lambda.Function(
      this,
      "ValidateAgentZip",
      {
        vpc: props.shared.vpc,
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/validate-agent-zip")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(5),
        memorySize: 512,
        logGroup: new logs.LogGroup(this, "ValidateAgentZipLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
        },
      }
    );

    // Grant S3 read permissions to download and validate ZIP
    agentArtifactsBucket.grantRead(validateAgentZipFunction);

    // 1. Create Agent Infrastructure
    const createAgentInfraFunction = new lambda.Function(
      this,
      "CreateAgentInfra",
      {
        vpc: props.shared.vpc,
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/create-agent-infrastructure")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(10),
        memorySize: 1024,
        logGroup: new logs.LogGroup(this, "CreateAgentInfraLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          AGENTS_TABLE_NAME: agentsTable.tableName,
          AWS_ACCOUNT_ID: cdk.Aws.ACCOUNT_ID,
          AGENTCORE_REGION: "us-west-2",
          // Gateway MCP URL for supervisor agent permissions
          GATEWAY_MCP_URL: gatewayUrl,
          // RAG infrastructure config for agent execution role permissions
          WORKSPACES_TABLE_NAME: props.ragEngines?.workspacesTable.tableName ?? "",
          OPEN_SEARCH_COLLECTION_ENDPOINT: props.ragEngines?.openSearchCollectionEndpoint ?? "",
          // RAG resources region (may be different from AgentCore region)
          RAG_REGION: props.ragEngines?.workspacesTable.stack.region ?? "",
        },
      }
    );

    agentsTable.grantReadWriteData(createAgentInfraFunction);

    // Grant permissions to create IAM roles
    createAgentInfraFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "iam:CreateRole",
          "iam:GetRole",
          "iam:AttachRolePolicy",
          "iam:PutRolePolicy",
          "iam:TagRole",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:iam::${cdk.Aws.ACCOUNT_ID}:role/agent-*`,
        ],
      })
    );

    // Grant permissions to create ECR repositories (us-west-2)
    createAgentInfraFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "ecr:CreateRepository",
          "ecr:DescribeRepositories",
          "ecr:PutImageScanningConfiguration",
          "ecr:PutImageTagMutability",
          "ecr:PutLifecyclePolicy",
          "ecr:SetRepositoryPolicy",
          "ecr:TagResource",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:ecr:us-west-2:${cdk.Aws.ACCOUNT_ID}:repository/bedrock-agentcore-*`,
        ],
      })
    );

    // Grant permissions to update OpenSearch Serverless Data Access Policy
    // This is needed to grant agent execution roles access to OpenSearch collections
    if (props.ragEngines?.openSearchCollectionEndpoint) {
      createAgentInfraFunction.addToRolePolicy(
        new iam.PolicyStatement({
          actions: [
            "aoss:ListCollections",
            "aoss:ListAccessPolicies",
            "aoss:GetAccessPolicy",
            "aoss:UpdateAccessPolicy",
          ],
          resources: ["*"], // Access policies are account-level resources
        })
      );
    }

    // 2.5. Copy to us-west-2
    // NOTE: This Lambda is NOT in VPC to allow cross-region S3 access
    const copyToUsWest2Function = new lambda.Function(
      this,
      "CopyToUsWest2",
      {
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/copy-to-us-west-2")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(10),
        memorySize: 1024,
        logGroup: new logs.LogGroup(this, "CopyToUsWest2LogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          AWS_ACCOUNT_ID: cdk.Aws.ACCOUNT_ID,
          TARGET_BUCKET_NAME: usWest2BucketName,
        },
      }
    );

    // Ensure us-west-2 bucket is created before Lambda can use it
    copyToUsWest2Function.node.addDependency(configureUsWest2Bucket);

    // Grant read access to source bucket (ap-northeast-2)
    agentArtifactsBucket.grantRead(copyToUsWest2Function);

    // Grant cross-region S3 access to us-west-2 bucket (read/write only, no create)
    copyToUsWest2Function.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "s3:PutObject",
          "s3:PutObjectAcl",
          "s3:GetObject",
          "s3:HeadObject",
          "s3:HeadBucket",
          "s3:GetBucketLocation",
          "s3:ListBucket",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:s3:::${usWest2BucketName}`,
          `arn:${cdk.Aws.PARTITION}:s3:::${usWest2BucketName}/*`,
        ],
      })
    );

    // ========================================================================
    // CodeBuild Project for Agent Package Building
    // ========================================================================

    // CodeBuild Role
    const codeBuildRole = new iam.Role(this, "AgentBuilderRole", {
      assumedBy: new iam.ServicePrincipal("codebuild.amazonaws.com"),
      description: "Role for CodeBuild to build agent packages with dependencies",
    });

    // Grant S3 access to us-west-2 bucket
    codeBuildRole.addToPolicy(
      new iam.PolicyStatement({
        actions: [
          "s3:GetObject",
          "s3:PutObject",
          "s3:ListBucket",
          "s3:HeadObject",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:s3:::${usWest2BucketName}`,
          `arn:${cdk.Aws.PARTITION}:s3:::${usWest2BucketName}/*`,
        ],
      })
    );

    // Grant ECR access for container builds (us-west-2)
    codeBuildRole.addToPolicy(
      new iam.PolicyStatement({
        actions: [
          "ecr:GetAuthorizationToken",
        ],
        resources: ["*"], // GetAuthorizationToken requires wildcard
      })
    );

    codeBuildRole.addToPolicy(
      new iam.PolicyStatement({
        actions: [
          "ecr:BatchCheckLayerAvailability",
          "ecr:GetDownloadUrlForLayer",
          "ecr:BatchGetImage",
          "ecr:PutImage",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:ecr:us-west-2:${cdk.Aws.ACCOUNT_ID}:repository/bedrock-agentcore-*`,
        ],
      })
    );

    // Grant CloudWatch Logs access
    codeBuildRole.addToPolicy(
      new iam.PolicyStatement({
        actions: [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:logs:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:log-group:/aws/codebuild/agent-builder*`,
        ],
      })
    );

    // CodeBuild Project for Direct Code Deploy (ZIP)
    const agentBuilderLogGroup = new logs.LogGroup(this, "AgentBuilderLogGroup", {
      logGroupName: "/aws/codebuild/agent-builder",
      retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
      removalPolicy:
        props.config.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
    });

    const agentBuilderProject = new codebuild.Project(this, "AgentBuilderProject", {
      projectName: "agent-builder",
      description: "Build agent packages with pre-installed dependencies",
      role: codeBuildRole,
      environment: {
        buildImage: codebuild.LinuxArmBuildImage.AMAZON_LINUX_2_STANDARD_3_0,
        computeType: codebuild.ComputeType.LARGE,
        privileged: false,
      },
      buildSpec: codebuild.BuildSpec.fromAsset(
        path.join(__dirname, "buildspecs", "direct-code-build.yml")
      ),
      timeout: cdk.Duration.minutes(15),
      logging: {
        cloudWatch: {
          logGroup: agentBuilderLogGroup,
        },
      },
    });

    // CodeBuild Project for Container Deploy (ECR)
    const agentBuilderContainerLogGroup = new logs.LogGroup(this, "AgentBuilderContainerLogGroup", {
      logGroupName: "/aws/codebuild/agent-builder-container",
      retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
      removalPolicy:
        props.config.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
    });

    const agentBuilderContainerProject = new codebuild.Project(
      this,
      "AgentBuilderContainerProject",
      {
        projectName: "agent-builder-container",
        description: "Build agent container images with Docker",
        role: codeBuildRole,
        environment: {
          buildImage: codebuild.LinuxArmBuildImage.AMAZON_LINUX_2_STANDARD_3_0,
          computeType: codebuild.ComputeType.LARGE,
          privileged: true, // Required for Docker builds
        },
        buildSpec: codebuild.BuildSpec.fromAsset(
          path.join(__dirname, "buildspecs", "container-build.yml")
        ),
        timeout: cdk.Duration.minutes(30),
        logging: {
          cloudWatch: {
            logGroup: agentBuilderContainerLogGroup,
          },
        },
      }
    );

    // 2.6. Build Agent Package
    // NOTE: This Lambda is NOT in VPC to allow CodeBuild API access
    const buildAgentPackageFunction = new lambda.Function(
      this,
      "BuildAgentPackage",
      {
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/build-agent-package")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(15),
        memorySize: 512,
        logGroup: new logs.LogGroup(this, "BuildAgentPackageLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          CODEBUILD_PROJECT_NAME: agentBuilderProject.projectName,
          CODEBUILD_CONTAINER_PROJECT_NAME: agentBuilderContainerProject.projectName,
          TARGET_BUCKET_NAME: usWest2BucketName,
          AWS_ACCOUNT_ID: cdk.Aws.ACCOUNT_ID,
          AGENTS_TABLE_NAME: agentsTable.tableName,
        },
      }
    );

    // Grant DynamoDB read access to retrieve agentVersion
    agentsTable.grantReadData(buildAgentPackageFunction);

    // Grant CodeBuild permissions for both projects
    buildAgentPackageFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "codebuild:StartBuild",
          "codebuild:BatchGetBuilds",
        ],
        resources: [
          agentBuilderProject.projectArn,
          agentBuilderContainerProject.projectArn,
        ],
      })
    );

    // Grant S3 read access to us-west-2 bucket for reading imageDetail.json
    buildAgentPackageFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "s3:GetObject",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:s3:::${usWest2BucketName}/*`,
        ],
      })
    );

    // 2.7. Prepare Dockerfile (for container deployments)
    const prepareDockerfileFunction = new lambda.Function(
      this,
      "PrepareDockerfile",
      {
        vpc: props.shared.vpc,
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/prepare-dockerfile")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(5),
        memorySize: 512,
        logGroup: new logs.LogGroup(this, "PrepareDockerfileLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
        },
      }
    );

    // Grant S3 read/write access
    agentArtifactsBucket.grantReadWrite(prepareDockerfileFunction);

    // 3. Deploy to AgentCore
    // NOTE: This Lambda is NOT in VPC to allow direct internet access to us-west-2 AgentCore API
    // VPC Lambda would require NAT Gateway for internet access, which adds cost and complexity
    const deployToAgentCoreFunction = new lambda.Function(
      this,
      "DeployToAgentCore",
      {
        // vpc: props.shared.vpc,  // Removed - needs internet access to us-west-2 AgentCore
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/deploy-to-agentcore")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(15),
        memorySize: 1024,
        logGroup: new logs.LogGroup(this, "DeployToAgentCoreLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          AGENTS_TABLE_NAME: agentsTable.tableName,
          AGENTCORE_REGION: "us-west-2",
          // Gateway MCP URL for Supervisor Agent
          GATEWAY_MCP_URL: gatewayUrl,
          // RAG infrastructure config for agents that need workspace access
          WORKSPACES_TABLE_NAME: props.ragEngines?.workspacesTable.tableName ?? "",
          OPEN_SEARCH_COLLECTION_ENDPOINT: props.ragEngines?.openSearchCollectionEndpoint ?? "",
          // RAG resources region (may be different from AgentCore region)
          RAG_REGION: props.ragEngines?.workspacesTable.stack.region ?? "",
          WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME: "byObjectType",
        },
      }
    );

    agentsTable.grantReadWriteData(deployToAgentCoreFunction);

    // Grant BedrockAgentCore full access (required for CreateAgentRuntime)
    deployToAgentCoreFunction.role?.addManagedPolicy(
      iam.ManagedPolicy.fromAwsManagedPolicyName("BedrockAgentCoreFullAccess")
    );

    // Grant PassRole permission for agent execution roles
    deployToAgentCoreFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["iam:PassRole"],
        resources: [
          `arn:${cdk.Aws.PARTITION}:iam::${cdk.Aws.ACCOUNT_ID}:role/agent-*`,
        ],
        conditions: {
          StringEquals: {
            "iam:PassedToService": "bedrock-agentcore.amazonaws.com",
          },
        },
      })
    );

    // 4. Check AgentCore Status
    // NOTE: This Lambda is NOT in VPC to allow direct internet access to us-west-2 AgentCore API
    const checkAgentCoreStatusFunction = new lambda.Function(
      this,
      "CheckAgentCoreStatus",
      {
        // vpc: props.shared.vpc,  // Removed - needs internet access to us-west-2 AgentCore
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/check-agentcore-status")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(2),
        memorySize: 256,
        logGroup: new logs.LogGroup(this, "CheckAgentCoreStatusLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          AGENTS_TABLE_NAME: agentsTable.tableName,
          AGENTCORE_REGION: "us-west-2",
        },
      }
    );

    agentsTable.grantReadData(checkAgentCoreStatusFunction);

    checkAgentCoreStatusFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["bedrock-agentcore:GetAgentRuntime"],
        resources: [
          `arn:${cdk.Aws.PARTITION}:bedrock-agentcore:us-west-2:${cdk.Aws.ACCOUNT_ID}:runtime/*`,
        ],
      })
    );

    // 5. Save Agent Metadata
    const saveAgentMetadataFunction = new lambda.Function(
      this,
      "SaveAgentMetadata",
      {
        vpc: props.shared.vpc,
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/save-agent-metadata")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(2),
        memorySize: 256,
        logGroup: new logs.LogGroup(this, "SaveAgentMetadataLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          AGENTS_TABLE_NAME: agentsTable.tableName,
          AGENTCORE_REGION: "us-west-2",
        },
      }
    );

    agentsTable.grantReadWriteData(saveAgentMetadataFunction);

    // Grant catalog table access to save-agent-metadata Lambda (added after table creation below)
    // See: agentCatalogTable.grantReadWriteData(saveAgentMetadataFunction) below

    // 6. Notify Deployment Status
    const notifyDeploymentStatusFunction = new lambda.Function(
      this,
      "NotifyDeploymentStatus",
      {
        vpc: props.shared.vpc,
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/notify-deployment-status")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(2),
        memorySize: 256,
        logGroup: new logs.LogGroup(this, "NotifyDeploymentStatusLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          MESSAGES_TOPIC_ARN: props.messagesTopic.topicArn,
          AGENTS_TABLE_NAME: agentsTable.tableName,
          AGENTCORE_REGION: "us-west-2",
        },
      }
    );

    props.messagesTopic.grantPublish(notifyDeploymentStatusFunction);
    agentsTable.grantReadWriteData(notifyDeploymentStatusFunction);

    // 7. Cleanup Agent Resources
    // NOTE: This Lambda is NOT in VPC to allow direct internet access to us-west-2 AgentCore API
    const cleanupAgentResourcesFunction = new lambda.Function(
      this,
      "CleanupAgentResources",
      {
        // vpc: props.shared.vpc,  // Removed - needs internet access to us-west-2 AgentCore
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/cleanup-agent-resources")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(5),
        memorySize: 512,
        logGroup: new logs.LogGroup(this, "CleanupAgentResourcesLogGroup", {
          retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
          removalPolicy:
            props.config.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          AGENTS_TABLE_NAME: agentsTable.tableName,
          RUNTIME_MAPPING_TABLE_NAME: runtimeMappingTable.tableName,
          GATEWAY_ID: gatewayId,
          GATEWAY_REGION: cdk.Aws.REGION,  // Gateway is in the same region as the stack
          SOURCE_BUCKET_NAME: agentArtifactsBucket.bucketName,
          TARGET_BUCKET_NAME: usWest2BucketName,
          SOURCE_REGION: cdk.Aws.REGION,
          AGENTCORE_REGION: "us-west-2",
        },
      }
    );

    agentsTable.grantReadWriteData(cleanupAgentResourcesFunction);
    runtimeMappingTable.grantReadWriteData(cleanupAgentResourcesFunction);
    agentArtifactsBucket.grantReadWrite(cleanupAgentResourcesFunction);
    usWest2BucketRef.grantReadWrite(cleanupAgentResourcesFunction);

    // Grant permissions to delete AWS resources
    cleanupAgentResourcesFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "iam:DeleteRole",
          "iam:DeleteRolePolicy",
          "iam:DetachRolePolicy",
          "iam:ListAttachedRolePolicies",
          "iam:ListRolePolicies",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:iam::${cdk.Aws.ACCOUNT_ID}:role/agent-*`,
        ],
      })
    );

    cleanupAgentResourcesFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "bedrock-agentcore:DeleteAgentRuntime",
          "bedrock-agentcore:DeleteAgentRuntimeEndpoint",
          "bedrock-agentcore:DeleteWorkloadIdentity",
          "bedrock-agentcore:GetAgentRuntime",
          "bedrock-agentcore:DeleteGatewayTarget",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:bedrock-agentcore:us-west-2:${cdk.Aws.ACCOUNT_ID}:runtime/*`,
          `arn:${cdk.Aws.PARTITION}:bedrock-agentcore:us-west-2:${cdk.Aws.ACCOUNT_ID}:workload-identity-directory/*`,
          `arn:${cdk.Aws.PARTITION}:bedrock-agentcore:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:gateway/${gatewayId}`,
        ],
      })
    );

    // Grant permissions to delete ECR repositories (us-west-2)
    cleanupAgentResourcesFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "ecr:DeleteRepository",
          "ecr:DescribeRepositories",
          "ecr:ListImages",
          "ecr:BatchDeleteImage",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:ecr:us-west-2:${cdk.Aws.ACCOUNT_ID}:repository/bedrock-agentcore-*`,
        ],
      })
    );

    // Grant CloudWatch metrics permissions
    cleanupAgentResourcesFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["cloudwatch:PutMetricData"],
        resources: ["*"],
        conditions: {
          StringEquals: {
            "cloudwatch:namespace": "CAESAR/AgentCleanup",
          },
        },
      })
    );

    // ========================================================================
    // Step Function for Agent Deployment Workflow
    // ========================================================================

    // Define tasks with retry configuration for transient failures
    // Following AWS best practices for exponential backoff
    const validateAgentZipTask = new tasks.LambdaInvoke(
      this,
      "ValidateAgentZipTask",
      {
        lambdaFunction: validateAgentZipFunction,
        outputPath: "$.Payload",
        retryOnServiceExceptions: true,
        taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(5)),
      }
    ).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    const createInfraTask = new tasks.LambdaInvoke(
      this,
      "CreateInfrastructure",
      {
        lambdaFunction: createAgentInfraFunction,
        outputPath: "$.Payload",
        retryOnServiceExceptions: true,
        taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(10)),  // Match Lambda timeout
      }
    ).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    const copyToUsWest2Task = new tasks.LambdaInvoke(
      this,
      "CopyToUsWest2Task",
      {
        lambdaFunction: copyToUsWest2Function,
        outputPath: "$.Payload",
        retryOnServiceExceptions: true,
        taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(10)),
      }
    ).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    const buildAgentPackageTask = new tasks.LambdaInvoke(
      this,
      "BuildAgentPackageTask",
      {
        lambdaFunction: buildAgentPackageFunction,
        outputPath: "$.Payload",
        retryOnServiceExceptions: true,
        taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(15)),  // Match Lambda timeout
      }
    ).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    const prepareDockerfileTask = new tasks.LambdaInvoke(
      this,
      "PrepareDockerfileTask",
      {
        lambdaFunction: prepareDockerfileFunction,
        outputPath: "$.Payload",
        retryOnServiceExceptions: true,
        taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(5)),
      }
    ).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    const deployToAgentCoreTask = new tasks.LambdaInvoke(
      this,
      "DeployToAgentCoreTask",
      {
        lambdaFunction: deployToAgentCoreFunction,
        outputPath: "$.Payload",
        retryOnServiceExceptions: true,
        taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(15)),
      }
    ).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    const checkStatusTask = new tasks.LambdaInvoke(
      this,
      "CheckDeploymentStatus",
      {
        lambdaFunction: checkAgentCoreStatusFunction,
        outputPath: "$.Payload",
        retryOnServiceExceptions: true,
        taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(2)),
      }
    ).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    const saveMetadataTask = new tasks.LambdaInvoke(this, "SaveMetadata", {
      lambdaFunction: saveAgentMetadataFunction,
      outputPath: "$.Payload",
      retryOnServiceExceptions: true,
      taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(2)),
    }).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    // Register agent with Gateway for multi-agent orchestration
    const registerAgentTask = new tasks.LambdaInvoke(this, "RegisterAgent", {
      lambdaFunction: agentRegistrationLambda,
      payload: sfn.TaskInput.fromObject({
        "agentId.$": "$.agentId",
        "userId.$": "$.userId",
        "agentName.$": "$.agentName",  // Now available from SaveMetadata output
        "agentDescription.$": "$.metadata.description",  // From DynamoDB metadata
        "runtimeArn.$": "$.agentRuntimeArn",  // Now available from SaveMetadata output
      }),
      outputPath: "$.Payload",
      retryOnServiceExceptions: true,
      taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(5)),
    }).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(2),
      maxAttempts: 3,
      backoffRate: 2.0,
    });

    const notifySuccessTask = new tasks.LambdaInvoke(this, "NotifySuccess", {
      lambdaFunction: notifyDeploymentStatusFunction,
      payload: sfn.TaskInput.fromObject({
        status: "ACTIVE",
        "agentId.$": "$.agentId",
        "userId.$": "$.userId",
        "agentName.$": "$.agentName",  // Include for better notification context
        "runtimeArn.$": "$.runtimeArn",  // Include for better notification context
      }),
      retryOnServiceExceptions: true,
      taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(2)),
    }).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(1),
      maxAttempts: 2,
      backoffRate: 2.0,
    });

    // Single failure notification task for all error scenarios
    const notifyFailureTask = new tasks.LambdaInvoke(this, "NotifyFailure", {
      lambdaFunction: notifyDeploymentStatusFunction,
      payload: sfn.TaskInput.fromObject({
        status: "FAILED",
        "agentId.$": "$.agentId",
        "userId.$": "$.userId",
        "error.$": "States.JsonToString($)",
      }),
      retryOnServiceExceptions: true,
      taskTimeout: sfn.Timeout.duration(cdk.Duration.minutes(2)),
    }).addRetry({
      errors: ["Lambda.ServiceException", "Lambda.TooManyRequestsException"],
      interval: cdk.Duration.seconds(1),
      maxAttempts: 2,
      backoffRate: 2.0,
    });

    // Wait states
    const waitForBuild = new sfn.Wait(this, "WaitForBuild", {
      time: sfn.WaitTime.duration(cdk.Duration.seconds(30)),
    });

    const waitForDeployment = new sfn.Wait(this, "WaitForDeployment", {
      time: sfn.WaitTime.duration(cdk.Duration.seconds(30)),
    });

    // Choice states
    const checkDeploymentType = new sfn.Choice(this, "CheckDeploymentType")
      .when(
        sfn.Condition.stringEquals("$.deploymentType", "container"),
        prepareDockerfileTask
      )
      .otherwise(copyToUsWest2Task);

    const isBuildComplete = new sfn.Choice(this, "IsBuildComplete")
      .when(
        sfn.Condition.stringEquals("$.buildStatus", "SUCCEEDED"),
        deployToAgentCoreTask
      )
      .when(
        sfn.Condition.stringEquals("$.buildStatus", "IN_PROGRESS"),
        waitForBuild
      )
      .otherwise(notifyFailureTask);  // Use single failure task

    const isDeploymentComplete = new sfn.Choice(this, "IsDeploymentComplete")
      .when(
        sfn.Condition.stringEquals("$.status", "READY"),
        saveMetadataTask
      )
      .when(
        sfn.Condition.stringEquals("$.status", "ACTIVE"),
        saveMetadataTask
      )
      .when(
        sfn.Condition.stringEquals("$.status", "CREATE_FAILED"),
        notifyFailureTask  // Use single failure task
      )
      .when(
        sfn.Condition.stringEquals("$.status", "UPDATE_FAILED"),
        notifyFailureTask  // Use single failure task
      )
      .when(
        sfn.Condition.stringEquals("$.status", "FAILED"),
        notifyFailureTask  // Use single failure task
      )
      .otherwise(waitForDeployment);

    // Define workflow - start with ValidateAgentZip, then CreateInfrastructure, then branch by deployment type
    const definition = validateAgentZipTask
      .addCatch(notifyFailureTask, {
        resultPath: "$.error",
      })
      .next(
        createInfraTask.addCatch(notifyFailureTask, {
          resultPath: "$.error",
        })
      )
      .next(checkDeploymentType);

    // Container deployment path: PrepareDockerfile -> CopyToUsWest2 -> BuildContainer
    prepareDockerfileTask
      .addCatch(notifyFailureTask, {
        resultPath: "$.error",
      })
      .next(copyToUsWest2Task);

    // Direct code deployment path: CopyToUsWest2 -> BuildZip
    copyToUsWest2Task
      .addCatch(notifyFailureTask, {
        resultPath: "$.error",
      })
      .next(buildAgentPackageTask);

    buildAgentPackageTask
      .addCatch(notifyFailureTask, {  // Use single failure task
        resultPath: "$.error",
      })
      .next(isBuildComplete);

    waitForBuild.next(buildAgentPackageTask);

    deployToAgentCoreTask
      .addCatch(notifyFailureTask, {
        resultPath: "$.error",
      })
      .next(waitForDeployment);

    waitForDeployment.next(checkStatusTask);

    checkStatusTask
      .addCatch(notifyFailureTask, {
        resultPath: "$.error",
      })
      .next(isDeploymentComplete);

    saveMetadataTask
      .addCatch(notifyFailureTask, {
        resultPath: "$.error",
      })
      .next(registerAgentTask);

    registerAgentTask
      .addCatch(notifyFailureTask, {
        resultPath: "$.error",
      })
      .next(notifySuccessTask);

    // Create state machine
    const deploymentStateMachine = new sfn.StateMachine(
      this,
      "AgentDeploymentWorkflow",
      {
        definitionBody: sfn.DefinitionBody.fromChainable(definition),
        timeout: cdk.Duration.hours(2),
        tracingEnabled: true,
        logs: {
          destination: new logs.LogGroup(this, "StateMachineLogGroup", {
            retention:
              props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
            removalPolicy:
              props.config.retainOnDelete === true
                ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
                : cdk.RemovalPolicy.DESTROY,
          }),
          level: sfn.LogLevel.ALL,
        },
      }
    );

    // ========================================================================
    // EventBridge Rule: S3 Object Created → Step Functions
    // ========================================================================
    // Simple same-region EventBridge rule to trigger Step Functions when agent code is uploaded

    const s3ToStepFunctionsRole = new iam.Role(this, "S3ToStepFunctionsRole", {
      assumedBy: new iam.ServicePrincipal("events.amazonaws.com"),
      description: "Role for EventBridge to invoke Step Functions",
    });

    deploymentStateMachine.grantStartExecution(s3ToStepFunctionsRole);

    // EventBridge rule to trigger Step Functions on S3 Object Created
    const s3ObjectCreatedRule = new events.Rule(this, "S3ObjectCreatedRule", {
      description: "Trigger agent deployment when source.zip file is uploaded to S3",
      eventPattern: {
        source: ["aws.s3"],
        detailType: ["Object Created"],
        detail: {
          bucket: {
            name: [agentArtifactsBucket.bucketName],
          },
          object: {
            key: [{ suffix: "/source.zip" }],
          },
        },
      },
    });

    s3ObjectCreatedRule.addTarget(
      new targets.SfnStateMachine(deploymentStateMachine, {
        role: s3ToStepFunctionsRole,
        input: events.RuleTargetInput.fromEventPath("$.detail"),
      })
    );

    // ========================================================================
    // Outputs
    // ========================================================================
    // Note: Outputs are now defined in AgentStackWrapper (nested stack)
    // to avoid duplication and provide better visibility at the stack level.

    // ========================================================================
    // CDK Nag Suppressions
    // ========================================================================
    // Note: All CDK Nag suppressions are handled in the parent stack
    // (aws-genai-caesar-stack.ts) because this construct is now inside
    // a nested stack and resource paths need to include the nested stack name.

    // ========================================================================
    // Exports
    // ========================================================================
    this.agentsTable = agentsTable;
    this.runtimeMappingTable = runtimeMappingTable;
    this.agentArtifactsBucket = agentArtifactsBucket;
    this.deploymentStateMachine = deploymentStateMachine;
    this.cleanupAgentResourcesFunction = cleanupAgentResourcesFunction;
    this.agentRegistrationFunction = agentRegistrationLambda;
    this.gatewayUrl = gatewayUrl;
    this.gatewayId = gatewayId;
    this.gatewayArn = gatewayArn;
    this.gatewayExecutionRoleArn = gatewayConstruct.gatewayRoleArn || '';
    this.proxyLambdaArn = proxyLambda.functionArn;
    this.usWest2BucketName = usWest2BucketName;

    // ========================================================================
    // DynamoDB Table for Agent Teams
    // ========================================================================
    const agentTeamsTable = new dynamodb.Table(this, "AgentTeamsTable", {
      partitionKey: { name: "teamId", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      timeToLiveAttribute: "expiresAt",
      stream: dynamodb.StreamViewType.NEW_AND_OLD_IMAGES,
      removalPolicy: props.config.retainOnDelete === true
        ? cdk.RemovalPolicy.RETAIN : cdk.RemovalPolicy.DESTROY,
    });

    agentTeamsTable.addGlobalSecondaryIndex({
      indexName: "byUserId",
      partitionKey: { name: "userId", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "createdAt", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    this.agentTeamsTable = agentTeamsTable;

    // Grant create-agent-infrastructure Lambda read access to teams table
    // (for team supervisor gateway permission lookup)
    agentTeamsTable.grantReadData(createAgentInfraFunction);
    createAgentInfraFunction.addEnvironment("TEAMS_TABLE_NAME", agentTeamsTable.tableName);

    // ========================================================================
    // DynamoDB Table for Agent Catalog
    // ========================================================================
    const agentCatalogTable = new dynamodb.Table(this, "AgentCatalogTable", {
      partitionKey: { name: "agentCardId", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      removalPolicy: props.config.retainOnDelete === true
        ? cdk.RemovalPolicy.RETAIN : cdk.RemovalPolicy.DESTROY,
    });

    agentCatalogTable.addGlobalSecondaryIndex({
      indexName: "byOwner",
      partitionKey: { name: "ownerTeam", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "createdAt", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    agentCatalogTable.addGlobalSecondaryIndex({
      indexName: "byStatus",
      partitionKey: { name: "status", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "name", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    agentCatalogTable.addGlobalSecondaryIndex({
      indexName: "byDeploymentType",
      partitionKey: { name: "deploymentType", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "createdAt", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    this.agentCatalogTable = agentCatalogTable;

    // Grant catalog table access to save-agent-metadata Lambda for auto-registration
    agentCatalogTable.grantReadWriteData(saveAgentMetadataFunction);
    saveAgentMetadataFunction.addEnvironment("CATALOG_TABLE_NAME", agentCatalogTable.tableName);

    // Grant subscriptions table access for owner auto-subscription
    // (moved after agentSubscriptionsTable declaration below)

    // ========================================================================
    // Agent Health Check Lambda (EventBridge 5분 간격)
    // ========================================================================
    const healthCheckFunction = new lambda.Function(this, "HealthCheckAgents", {
      runtime: props.shared.pythonRuntime,
      handler: "index.handler",
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/health-check-agents")
      ),
      architecture: props.shared.lambdaArchitecture,
      timeout: cdk.Duration.minutes(5),
      memorySize: 256,
      logGroup: new logs.LogGroup(this, "HealthCheckLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy: props.config.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        CATALOG_TABLE_NAME: agentCatalogTable.tableName,
      },
    });

    agentCatalogTable.grantReadWriteData(healthCheckFunction);

    new events.Rule(this, "HealthCheckSchedule", {
      schedule: events.Schedule.rate(cdk.Duration.minutes(5)),
      targets: [new targets.LambdaFunction(healthCheckFunction)],
    });

    // Grant proxy lambda access to catalog table for external agent routing
    agentCatalogTable.grantReadData(proxyLambda);
    proxyLambda.addEnvironment("CATALOG_TABLE_NAME", agentCatalogTable.tableName);

    // ========================================================================
    // DynamoDB Table for Agent Subscriptions
    // ========================================================================
    const agentSubscriptionsTable = new dynamodb.Table(this, "AgentSubscriptionsTable", {
      partitionKey: { name: "subscriptionId", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      timeToLiveAttribute: "expiresAt",
      removalPolicy: props.config.retainOnDelete === true
        ? cdk.RemovalPolicy.RETAIN : cdk.RemovalPolicy.DESTROY,
    });

    agentSubscriptionsTable.addGlobalSecondaryIndex({
      indexName: "byUserId",
      partitionKey: { name: "userId", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "createdAt", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    agentSubscriptionsTable.addGlobalSecondaryIndex({
      indexName: "byAgentCardId",
      partitionKey: { name: "agentCardId", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "createdAt", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    this.agentSubscriptionsTable = agentSubscriptionsTable;

    // Grant subscriptions table access to save-agent-metadata for owner auto-subscription
    agentSubscriptionsTable.grantReadWriteData(saveAgentMetadataFunction);
    saveAgentMetadataFunction.addEnvironment("SUBSCRIPTIONS_TABLE_NAME", agentSubscriptionsTable.tableName);

    // ========================================================================
    // Agent Subscription Token (OAuth 2.0 JWT 발급/검증/해지)
    // ========================================================================
    // userPool이 전달된 경우에만 활성화 — 기존 배포 호환성 유지.
    if (props.userPool) {
      const agentToken = new AgentTokenConstruct(this, "AgentToken", {
        shared: props.shared,
        config: props.config,
        userPool: props.userPool,
        subscriptionsTable: agentSubscriptionsTable,
        tokenTtlSeconds: 900, // 15분 — MVP는 refresh 없이 재발급으로 대체
      });

      this.agentTokenDenylistTable = agentToken.denylistTable;
      this.agentTokenIssuerUrl = agentToken.issuerUrl;
      this.agentTokenTokenEndpoint = agentToken.tokenEndpoint;
      this.agentTokenRevocationEndpoint = agentToken.revocationEndpoint;
      this.agentTokenJwksUri = agentToken.jwksUri;

      // ======================================================================
      // Test External Agent — 6단계 E2E 검증용 외부 agent 시뮬레이터
      // (AuthType=NONE Function URL; JWT로 자체 접근 제어)
      // ======================================================================
      const testExternalAgent = new TestExternalAgentConstruct(this, "TestExternalAgent", {
        shared: props.shared,
        config: props.config,
        issuerUrl: agentToken.issuerUrl,
        jwksUri: agentToken.jwksUri,
      });
      this.testExternalAgentUrl = testExternalAgent.agentUrl;
    }

    // ========================================================================
    // Team Cleanup Lambda (triggered by DynamoDB Streams TTL deletion)
    // ========================================================================
    const teamCleanupFunction = new lambda.Function(this, "TeamCleanupFunction", {
      runtime: props.shared.pythonRuntime,
      handler: "index.handler",
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/cleanup-agent-teams")
      ),
      architecture: props.shared.lambdaArchitecture,
      timeout: cdk.Duration.minutes(5),
      memorySize: 512,
      logGroup: new logs.LogGroup(this, "TeamCleanupLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy: props.config.retainOnDelete === true
          ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
          : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        AGENT_TEAMS_TABLE_NAME: agentTeamsTable.tableName,
        CLEANUP_AGENT_FUNCTION_NAME: cleanupAgentResourcesFunction.functionName,
      },
    });

    teamCleanupFunction.addEventSource(
      new lambdaEventSources.DynamoEventSource(agentTeamsTable, {
        startingPosition: lambda.StartingPosition.LATEST,
        batchSize: 10,
        retryAttempts: 3,
      })
    );

    cleanupAgentResourcesFunction.grantInvoke(teamCleanupFunction);

    // ========================================================================
    // CDK-nag suppressions for new Agent Catalog resources
    // ========================================================================
    NagSuppressions.addResourceSuppressions(
      [proxyLambda, saveAgentMetadataFunction, healthCheckFunction],
      [
        {
          id: "AwsSolutions-IAM5",
          reason: "DynamoDB GSI access requires wildcard permissions for index paths",
          appliesTo: [
            `Resource::<AgentDeployerAgentCatalogTableF68A6B6F.Arn>/index/*`,
          ],
        },
      ],
      true
    );

    NagSuppressions.addResourceSuppressions(
      saveAgentMetadataFunction,
      [
        {
          id: "AwsSolutions-IAM5",
          reason: "DynamoDB GSI access requires wildcard permissions for subscriptions table index paths",
          appliesTo: [
            `Resource::<AgentDeployerAgentSubscriptionsTable3DB19B9E.Arn>/index/*`,
          ],
        },
      ],
      true
    );

    NagSuppressions.addResourceSuppressions(
      healthCheckFunction,
      [
        {
          id: "AwsSolutions-IAM4",
          reason: "Lambda basic execution role is required for CloudWatch Logs",
          appliesTo: [
            "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
          ],
        },
        {
          id: "AwsSolutions-L1",
          reason: "Using shared Python runtime from Shared construct for consistency",
        },
      ],
      true
    );
  }
}
