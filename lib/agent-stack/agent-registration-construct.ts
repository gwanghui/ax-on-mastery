import * as cdk from "aws-cdk-lib";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as iam from "aws-cdk-lib/aws-iam";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import { Construct } from "constructs";
import { NagSuppressions } from "cdk-nag";

export interface AgentRegistrationConstructProps {
  /**
   * Gateway ID for dynamic target registration
   */
  readonly gatewayId: string;

  /**
   * Gateway ARN for IAM permissions
   */
  readonly gatewayArn: string;

  /**
   * ARN of the Proxy Lambda function
   */
  readonly proxyLambdaArn: string;

  /**
   * DynamoDB table for agents (stores targetId)
   */
  readonly agentsTable: dynamodb.Table;  // Changed from runtimeMappingTable
}

/**
 * Agent Registration Lambda construct.
 * 
 * This Lambda function is triggered after agent deployment to automatically
 * register the agent as a Gateway target and store the targetId in AGENTS_TABLE.
 * 
 * Workflow:
 * 1. Agent Deployer creates AgentCore Runtime
 * 2. Agent Deployer invokes this Lambda with agent metadata
 * 3. Lambda calls create_gateway_target API to add agent to Gateway
 * 4. Lambda updates AGENTS_TABLE with targetId
 * 5. Agent immediately available to Supervisor via Gateway MCP endpoint
 * 
 * Configuration:
 * - Runtime: Python 3.12
 * - Timeout: 60 seconds
 * - Environment: GATEWAY_ID, PROXY_LAMBDA_ARN, AGENTS_TABLE_NAME
 * - IAM: Update Gateway, Write to DynamoDB
 */
export class AgentRegistrationConstruct extends Construct {
  /**
   * Lambda function ARN for triggering from Agent Deployer
   */
  public readonly lambdaArn: string;

  /**
   * Lambda function for direct invocation
   */
  public readonly lambdaFunction: lambda.Function;

  constructor(scope: Construct, id: string, props: AgentRegistrationConstructProps) {
    super(scope, id);

    // Create Lambda function
    this.lambdaFunction = new lambda.Function(this, "AgentRegistrationLambda", {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: "index.handler",
      code: lambda.Code.fromAsset("lib/agent-stack/functions/register-agent"),
      timeout: cdk.Duration.seconds(60),
      memorySize: 256,
      environment: {
        GATEWAY_ID: props.gatewayId,
        PROXY_LAMBDA_ARN: props.proxyLambdaArn,
        AGENTS_TABLE_NAME: props.agentsTable.tableName,  // Changed from RUNTIME_MAPPING_TABLE
      },
      description: "Automatically registers agents as Gateway targets after deployment",
    });

    // Grant permissions to write to DynamoDB
    props.agentsTable.grantWriteData(this.lambdaFunction);  // Changed from runtimeMappingTable

    // Grant permissions for Gateway operations
    // Using custom policy instead of managed policy for least-privilege access
    // Note: CreateGatewayTarget internally calls SynchronizeGatewayTargets
    this.lambdaFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "bedrock-agentcore:CreateGatewayTarget",      // Create new target
          "bedrock-agentcore:DeleteGatewayTarget",      // Delete existing target for re-registration
          "bedrock-agentcore:ListGatewayTargets",       // List targets to find existing ones
          "bedrock-agentcore:UpdateGateway",            // Update gateway configuration
          "bedrock-agentcore:SynchronizeGatewayTargets", // Sync targets (called by CreateGatewayTarget)
          "bedrock-agentcore:GetGateway",               // Read gateway details
          "bedrock-agentcore:GetGatewayTarget",         // Read target details
        ],
        resources: [props.gatewayArn],
      })
    );

    // Grant permissions to emit CloudWatch metrics
    this.lambdaFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["cloudwatch:PutMetricData"],
        resources: ["*"],
        conditions: {
          StringEquals: {
            "cloudwatch:namespace": "CAESAR/AgentRegistration",
          },
        },
      })
    );

    this.lambdaArn = this.lambdaFunction.functionArn;

    // CDK-nag suppressions
    NagSuppressions.addResourceSuppressions(
      this.lambdaFunction,
      [
        {
          id: "AwsSolutions-IAM5",
          reason: "DynamoDB GSI access requires wildcard permissions for index paths",
          appliesTo: [
            `Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*`,
          ],
        },
      ],
      true // applyToChildren
    );

    // Output Lambda ARN for Agent Deployer integration
    new cdk.CfnOutput(this, "AgentRegistrationLambdaArn", {
      value: this.lambdaArn,
      description: "ARN of the Agent Registration Lambda function",
      exportName: `${cdk.Stack.of(this).stackName}-AgentRegistrationLambdaArn`,
    });

    new cdk.CfnOutput(this, "AgentRegistrationLambdaName", {
      value: this.lambdaFunction.functionName,
      description: "Name of the Agent Registration Lambda function",
    });
  }
}
