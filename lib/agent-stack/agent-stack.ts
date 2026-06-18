import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import * as cognito from "aws-cdk-lib/aws-cognito";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as sfn from "aws-cdk-lib/aws-stepfunctions";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as iam from "aws-cdk-lib/aws-iam";
import * as sns from "aws-cdk-lib/aws-sns";
import { Shared } from "../shared";
import { SystemConfig } from "../shared/types";
import { AgentStack } from "./index";
import { SupervisorAgentConstruct } from "./supervisor-agent-construct";
import { AgenticRagAssetConstruct } from "./agentic-rag-asset-construct";
import * as s3_assets from "aws-cdk-lib/aws-s3-assets";
import * as path from "path";

export interface AgentStackWrapperProps extends cdk.NestedStackProps {
  readonly shared: Shared;
  readonly config: SystemConfig;
  readonly messagesTopic: sns.Topic;
  readonly ragEngines?: {
    workspacesTable: dynamodb.ITable;
    openSearchCollectionEndpoint?: string;
  };
  /** AgentTokenConstruct(/oauth/* Cognito authorizer)용 User Pool */
  readonly userPool?: cognito.IUserPool;
}

/**
 * Agent Stack Wrapper (Nested Stack)
 * 
 * Nested CDK stack for agent deployment infrastructure and supervisor agent.
 * This is implemented as a nested stack to avoid CloudFormation's 500 resource limit
 * while keeping all agent-related functionality together.
 * 
 * Architecture Pattern:
 * - Nested stack is instantiated within parent stack (not in bin/ file)
 * - Counts as only 1 resource in parent stack
 * - Can contain up to 500 resources
 * - Parent can pass resources via constructor props
 * - Parent can directly access child's public properties
 * - No circular dependency because nested stack is part of parent
 * 
 * Components:
 * - AgentStack construct: Agent deployment infrastructure (Gateway, Lambda, Step Functions)
 * - SupervisorAgentConstruct: Supervisor agent for multi-agent orchestration
 * 
 * References:
 * - CDK automatically translates parent/child references to CloudFormation parameters/outputs
 * - See: https://docs.aws.amazon.com/cdk/v2/guide/stacks.html#stack_nesting
 */
export class AgentStackWrapper extends cdk.NestedStack {
  // AgentStack resources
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

  // Supervisor Agent resources
  public readonly supervisorRuntimeArn: string;
  public readonly supervisorAgentId: string;
  public readonly supervisorAssetBucket: string;
  public readonly supervisorAssetKey: string;
  public readonly supervisorAsset: s3_assets.Asset;

  // Team resources
  public readonly agentTeamsTable: dynamodb.Table;
  public readonly agentCatalogTable: dynamodb.Table;
  public readonly agentSubscriptionsTable: dynamodb.Table;

  // Agent Token (OAuth 2.0 JWT) resources — userPool 제공 시에만 생성
  public readonly agentTokenDenylistTable?: dynamodb.Table;
  public readonly agentTokenIssuerUrl?: string;
  public readonly agentTokenTokenEndpoint?: string;
  public readonly agentTokenRevocationEndpoint?: string;
  public readonly agentTokenJwksUri?: string;
  public readonly testExternalAgentUrl?: string;

  // Team Proxy Lambda resources
  public readonly teamProxyAssetBucket: string;
  public readonly teamProxyAssetKey: string;
  public readonly teamProxyAsset: s3_assets.Asset;
  public readonly teamProxyRoleArn: string;

  // Agentic RAG Asset resources
  public readonly agenticRagAssetBucket: string;
  public readonly agenticRagAssetKey: string;
  public readonly agenticRagAsset: s3_assets.Asset;

  constructor(scope: Construct, id: string, props: AgentStackWrapperProps) {
    super(scope, id, props);

    // ========================================================================
    // Agent Deployment Infrastructure
    // ========================================================================
    const agentDeployer = new AgentStack(this, "AgentDeployer", {
      shared: props.shared,
      config: props.config,
      messagesTopic: props.messagesTopic,
      ragEngines: props.ragEngines,
      userPool: props.userPool,
    });

    // Expose AgentDeployer resources for parent stack access
    this.agentsTable = agentDeployer.agentsTable;
    this.runtimeMappingTable = agentDeployer.runtimeMappingTable;
    this.agentArtifactsBucket = agentDeployer.agentArtifactsBucket;
    this.deploymentStateMachine = agentDeployer.deploymentStateMachine;
    this.cleanupAgentResourcesFunction = agentDeployer.cleanupAgentResourcesFunction;
    this.agentRegistrationFunction = agentDeployer.agentRegistrationFunction;
    this.gatewayUrl = agentDeployer.gatewayUrl;
    this.gatewayId = agentDeployer.gatewayId;
    this.gatewayArn = agentDeployer.gatewayArn;
    this.gatewayExecutionRoleArn = agentDeployer.gatewayExecutionRoleArn || '';
    this.proxyLambdaArn = agentDeployer.proxyLambdaArn || '';
    this.usWest2BucketName = agentDeployer.usWest2BucketName;

    // ========================================================================
    // Supervisor Agent
    // ========================================================================
    // Deploy Supervisor Agent using the construct
    const supervisorAgent = new SupervisorAgentConstruct(
      this,
      "SupervisorAgent",
      {
        shared: props.shared,
        config: props.config,
        gatewayUrl: this.gatewayUrl,
        agentsTable: this.agentsTable,
        artifactsBucket: this.agentArtifactsBucket,
        deploymentStateMachine: this.deploymentStateMachine,
      }
    );

    // Expose Supervisor Agent resources for parent stack access
    this.supervisorRuntimeArn = supervisorAgent.runtimeArn;
    this.supervisorAgentId = supervisorAgent.agentId;
    this.supervisorAssetBucket = supervisorAgent.supervisorAssetBucket;
    this.supervisorAssetKey = supervisorAgent.supervisorAssetKey;
    this.supervisorAsset = supervisorAgent.supervisorAsset;

    // ========================================================================
    // Team Proxy Lambda Asset (S3)
    // ========================================================================
    // Bundle team proxy lambda code as CDK Asset for dynamic Lambda creation
    const teamProxyAsset = new s3_assets.Asset(this, "TeamProxyLambdaAsset", {
      path: path.join(__dirname, "functions/team-proxy-lambda"),
    });
    this.teamProxyAssetBucket = teamProxyAsset.s3BucketName;
    this.teamProxyAssetKey = teamProxyAsset.s3ObjectKey;
    this.teamProxyAsset = teamProxyAsset;

    // IAM Role for team proxy lambdas (shared across all team proxies)
    const teamProxyRole = new iam.Role(this, "TeamProxyLambdaRole", {
      assumedBy: new iam.ServicePrincipal("lambda.amazonaws.com"),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName(
          "service-role/AWSLambdaBasicExecutionRole"
        ),
      ],
      description: "Shared execution role for team-specific proxy Lambda functions",
    });
    teamProxyRole.addToPolicy(
      new iam.PolicyStatement({
        actions: ["bedrock-agentcore:InvokeAgentRuntime"],
        resources: ["arn:aws:bedrock-agentcore:*:*:runtime/*"],
      })
    );
    this.teamProxyRoleArn = teamProxyRole.roleArn;

    // Expose Team resources for parent stack access
    this.agentTeamsTable = agentDeployer.agentTeamsTable;
    this.agentCatalogTable = agentDeployer.agentCatalogTable;
    this.agentSubscriptionsTable = agentDeployer.agentSubscriptionsTable;

    // Expose Agent Token endpoints (userPool 제공 시)
    this.agentTokenDenylistTable = agentDeployer.agentTokenDenylistTable;
    this.agentTokenIssuerUrl = agentDeployer.agentTokenIssuerUrl;
    this.agentTokenTokenEndpoint = agentDeployer.agentTokenTokenEndpoint;
    this.agentTokenRevocationEndpoint = agentDeployer.agentTokenRevocationEndpoint;
    this.agentTokenJwksUri = agentDeployer.agentTokenJwksUri;
    this.testExternalAgentUrl = agentDeployer.testExternalAgentUrl;

    // ========================================================================
    // Agentic RAG Asset (S3)
    // ========================================================================
    const agenticRagAssetConstruct = new AgenticRagAssetConstruct(this, "AgenticRagAsset");
    this.agenticRagAssetBucket = agenticRagAssetConstruct.agenticRagAssetBucket;
    this.agenticRagAssetKey = agenticRagAssetConstruct.agenticRagAssetKey;
    this.agenticRagAsset = agenticRagAssetConstruct.agenticRagAsset;

    // ========================================================================
    // Outputs (for visibility and debugging)
    // ========================================================================
    new cdk.CfnOutput(this, "AgentsTableName", {
      value: this.agentsTable.tableName,
      description: "DynamoDB table for agent metadata",
    });

    new cdk.CfnOutput(this, "AgentArtifactsBucketName", {
      value: this.agentArtifactsBucket.bucketName,
      description: "S3 bucket for agent artifacts",
    });

    new cdk.CfnOutput(this, "DeploymentStateMachineArn", {
      value: this.deploymentStateMachine.stateMachineArn,
      description: "Step Function for agent deployment workflow",
    });

    new cdk.CfnOutput(this, "GatewayUrl", {
      value: this.gatewayUrl,
      description: "AgentCore Gateway MCP URL",
    });

    new cdk.CfnOutput(this, "SupervisorRuntimeArn", {
      value: this.supervisorRuntimeArn,
      description: "ARN of the Supervisor Agent Runtime",
    });

    new cdk.CfnOutput(this, "SupervisorAgentId", {
      value: this.supervisorAgentId,
      description: "ID of the Supervisor Agent",
    });

    if (this.agentTokenIssuerUrl) {
      new cdk.CfnOutput(this, "AgentTokenIssuer", {
        value: this.agentTokenIssuerUrl,
        description: "OAuth 2.0 issuer URL for agent subscription JWT (iss claim)",
      });
      new cdk.CfnOutput(this, "AgentTokenEndpoint", {
        value: this.agentTokenTokenEndpoint ?? "",
        description: "POST endpoint for issuing agent subscription tokens (/oauth/token)",
      });
      new cdk.CfnOutput(this, "AgentTokenRevocationEndpoint", {
        value: this.agentTokenRevocationEndpoint ?? "",
        description: "POST endpoint for revoking agent subscription tokens (/oauth/revoke)",
      });
      new cdk.CfnOutput(this, "AgentTokenJwksUri", {
        value: this.agentTokenJwksUri ?? "",
        description: "JWKS URI for agent subscription token verification (RFC 7517)",
      });
      if (this.testExternalAgentUrl) {
        new cdk.CfnOutput(this, "TestExternalAgentUrl", {
          value: this.testExternalAgentUrl,
          description: "Public Function URL of the test external agent simulator (E2E verification)",
        });
      }
    }
  }
}
