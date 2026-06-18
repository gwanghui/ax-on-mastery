import * as cdk from "aws-cdk-lib";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as s3_assets from "aws-cdk-lib/aws-s3-assets";
import * as sfn from "aws-cdk-lib/aws-stepfunctions";
import * as cr from "aws-cdk-lib/custom-resources";
import { Construct } from "constructs";
import * as path from "path";
import { Shared } from "../shared";
import { SystemConfig } from "../shared/types";
import { NagSuppressions } from "cdk-nag";

export interface SupervisorAgentConstructProps {
  readonly shared: Shared;
  readonly config: SystemConfig;
  readonly gatewayUrl: string;
  readonly agentsTable: dynamodb.ITable;
  readonly artifactsBucket: s3.IBucket;
  readonly deploymentStateMachine: sfn.IStateMachine;
}

/**
 * Supervisor Agent Construct
 * 
 * Automatically deploys the Supervisor Agent to AgentCore Runtime during CDK deployment.
 * The Supervisor Agent orchestrates multiple specialist agents via the Gateway MCP endpoint.
 * 
 * Architecture:
 * - Custom Resource Lambda deploys supervisor agent using agentcore CLI
 * - Supervisor agent code is bundled as CDK Asset
 * - Runtime ARN is returned and used by Playground Handler
 * - Automatic cleanup on stack deletion
 */
export class SupervisorAgentConstruct extends Construct {
  public readonly runtimeArn: string;
  public readonly agentId: string;
  public readonly supervisorAssetBucket: string;
  public readonly supervisorAssetKey: string;
  public readonly supervisorAsset: s3_assets.Asset;

  constructor(
    scope: Construct,
    id: string,
    props: SupervisorAgentConstructProps
  ) {
    super(scope, id);

    // Bundle supervisor agent source code as CDK Asset
    const supervisorAsset = new s3_assets.Asset(this, "SupervisorAsset", {
      path: path.join(__dirname, "supervisor-agent"),
      exclude: [
        ".bedrock_agentcore",
        ".gitignore",
        "*.pyc",
        "__pycache__",
        ".pytest_cache",
        ".venv",
      ],
    });

    // Expose supervisor asset properties for team supervisor deployment
    this.supervisorAsset = supervisorAsset;
    this.supervisorAssetBucket = supervisorAsset.s3BucketName;
    this.supervisorAssetKey = supervisorAsset.s3ObjectKey;

    // Custom Resource Lambda for deploying supervisor agent
    // onEvent handler: starts deployment workflow
    const onEventFunction = new lambda.Function(this, "OnEventFunction", {
      runtime: props.shared.pythonRuntime,
      handler: "on_event.handler",
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/deploy-supervisor-agent")
      ),
      timeout: cdk.Duration.minutes(5), // Just starts workflow
      memorySize: 512,
      architecture: props.shared.lambdaArchitecture,
      logGroup: new logs.LogGroup(this, "OnEventLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy:
          props.config.retainOnDelete === true
            ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
            : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        GATEWAY_MCP_URL: props.gatewayUrl,
        AGENTS_TABLE_NAME: props.agentsTable.tableName,
        ARTIFACTS_BUCKET_NAME: props.artifactsBucket.bucketName,
        AGENT_NAME: "supervisor_agent",
        SUPERVISOR_ASSET_BUCKET: supervisorAsset.s3BucketName,
        SUPERVISOR_ASSET_KEY: supervisorAsset.s3ObjectKey,
        DEPLOYMENT_STATE_MACHINE_ARN: props.deploymentStateMachine.stateMachineArn,
      },
    });

    // isComplete handler: checks deployment status
    const isCompleteFunction = new lambda.Function(this, "IsCompleteFunction", {
      runtime: props.shared.pythonRuntime,
      handler: "is_complete.handler",
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/deploy-supervisor-agent")
      ),
      timeout: cdk.Duration.minutes(2), // Just checks status
      memorySize: 256,
      architecture: props.shared.lambdaArchitecture,
      logGroup: new logs.LogGroup(this, "IsCompleteLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy:
          props.config.retainOnDelete === true
            ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
            : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        AGENTS_TABLE_NAME: props.agentsTable.tableName,
      },
    });

    // Grant permissions to onEvent handler
    supervisorAsset.grantRead(onEventFunction);
    props.agentsTable.grantReadWriteData(onEventFunction);
    props.artifactsBucket.grantReadWrite(onEventFunction);
    props.deploymentStateMachine.grantStartExecution(onEventFunction);

    // Grant permissions to isComplete handler
    props.agentsTable.grantReadData(isCompleteFunction);
    props.deploymentStateMachine.grantRead(isCompleteFunction);

    // Create Custom Resource Provider with both handlers
    const provider = new cr.Provider(this, "SupervisorDeployerProvider", {
      onEventHandler: onEventFunction,
      isCompleteHandler: isCompleteFunction,
      queryInterval: cdk.Duration.seconds(30), // Check every 30 seconds
      totalTimeout: cdk.Duration.minutes(10), // Max 10 minutes for deployment
      logGroup: new logs.LogGroup(this, "ProviderLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy:
          props.config.retainOnDelete === true
            ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
            : cdk.RemovalPolicy.DESTROY,
      }),
    });

    const deployment = new cdk.CustomResource(this, "SupervisorDeployment", {
      serviceToken: provider.serviceToken,
      properties: {
        AgentName: "supervisor_agent",
        GatewayUrl: props.gatewayUrl,
        AgentsTableName: props.agentsTable.tableName,
        // Trigger redeployment when supervisor code changes
        // Using asset hash ensures update only when code actually changes
        Version: supervisorAsset.assetHash,
      },
    });

    // Add CDK Nag suppressions for wildcard permissions
    NagSuppressions.addResourceSuppressions(
      onEventFunction,
      [
        {
          id: "AwsSolutions-IAM5",
          reason: "S3 asset bucket requires wildcard for CDK asset access with dynamic object keys. CDK automatically creates this bucket for asset management.",
          appliesTo: [
            {
              regex: "/^Resource::arn:aws:s3:::cdk-hnb659fds-assets-.*-.*\\/\\*$/g",
            },
          ],
        },
      ],
      true // Apply to child resources (ServiceRole/DefaultPolicy)
    );

    NagSuppressions.addResourceSuppressions(
      isCompleteFunction,
      [
        {
          id: "AwsSolutions-IAM5",
          reason: "Step Functions execution status check requires wildcard for dynamically generated execution ARNs",
          appliesTo: [
            {
              regex: "/^Resource::arn:aws:states:.*:execution:.*:\\*$/g",
            },
          ],
        },
      ],
      true // Apply to child resources (ServiceRole/DefaultPolicy)
    );

    // Extract outputs from Custom Resource
    this.runtimeArn = deployment.getAttString("RuntimeArn");
    this.agentId = deployment.getAttString("AgentId");

    // Output for reference
    new cdk.CfnOutput(this, "SupervisorRuntimeArn", {
      value: this.runtimeArn,
      description: "ARN of the Supervisor Agent Runtime",
      exportName: `${cdk.Stack.of(this).stackName}-SupervisorRuntimeArn`,
    });

    new cdk.CfnOutput(this, "SupervisorAgentId", {
      value: this.agentId,
      description: "ID of the Supervisor Agent",
      exportName: `${cdk.Stack.of(this).stackName}-SupervisorAgentId`,
    });
  }
}
