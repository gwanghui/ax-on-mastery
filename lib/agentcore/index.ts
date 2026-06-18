import * as cdk from "aws-cdk-lib";
import * as iam from "aws-cdk-lib/aws-iam";
import { Construct } from "constructs";
import { NagSuppressions } from "cdk-nag";

export interface AgentCoreProps {
  /**
   * AWS Bedrock region for AgentCore
   * Default: us-west-2
   */
  awsBedrockRegion?: string;

  /**
   * Optional DynamoDB table ARN for corporation data
   * If not provided, uses "*" for resource
   */
  dynamoDbTableArn?: string;

  /**
   * Optional Secrets Manager secret ARN for OpenDART API key
   * If not provided, uses "*" for resource
   */
  secretsManagerArn?: string;
}

/**
 * AgentCore construct for OpenDART Bedrock Agent
 * Creates IAM role for bedrock-agentcore.amazonaws.com with necessary permissions
 */
export class AgentCore extends Construct {
  public readonly role: iam.Role;

  constructor(scope: Construct, id: string, props?: AgentCoreProps) {
    super(scope, id);

    const account = cdk.Stack.of(this).account;
    const awsBedrockRegion = props?.awsBedrockRegion ?? "us-west-2";

    // Create IAM Role for Bedrock AgentCore Runtime
    this.role = new iam.Role(this, "OpenDARTBedrockAgentCoreRuntimeRole", {
      roleName: "OpenDARTBedrockAgentCoreRuntimeRole",
      description: "Runtime role for OpenDART Bedrock AgentCore",
      assumedBy: new iam.ServicePrincipal("bedrock-agentcore.amazonaws.com", {
        conditions: {
          StringEquals: {
            "aws:SourceAccount": account,
          },
          ArnLike: {
            "aws:SourceArn": `arn:aws:bedrock-agentcore:${awsBedrockRegion}:${account}:*`,
          },
        },
      }),
    });

    // 1. CloudWatch Logs - Describe and Create Log Groups/Streams
    this.role.addToPolicy(
      new iam.PolicyStatement({
        effect: iam.Effect.ALLOW,
        actions: ["logs:DescribeLogStreams", "logs:CreateLogGroup"],
        resources: ["*"],
      })
    );

    this.role.addToPolicy(
      new iam.PolicyStatement({
        effect: iam.Effect.ALLOW,
        actions: ["logs:DescribeLogGroups"],
        resources: ["*"],
      })
    );

    this.role.addToPolicy(
      new iam.PolicyStatement({
        effect: iam.Effect.ALLOW,
        actions: ["logs:CreateLogStream", "logs:PutLogEvents"],
        resources: ["*"],
      })
    );

    // 2. X-Ray Tracing
    this.role.addToPolicy(
      new iam.PolicyStatement({
        effect: iam.Effect.ALLOW,
        actions: [
          "xray:PutTraceSegments",
          "xray:PutTelemetryRecords",
          "xray:GetSamplingRules",
          "xray:GetSamplingTargets",
        ],
        resources: ["*"],
      })
    );

    // 3. CloudWatch Metrics
    this.role.addToPolicy(
      new iam.PolicyStatement({
        effect: iam.Effect.ALLOW,
        actions: ["cloudwatch:PutMetricData"],
        resources: ["*"],
        conditions: {
          StringEquals: {
            "cloudwatch:namespace": "bedrock-agentcore",
          },
        },
      })
    );

    // 4. CloudWatch Logs Delivery
    this.role.addToPolicy(
      new iam.PolicyStatement({
        effect: iam.Effect.ALLOW,
        actions: [
          "logs:CreateLogGroup",
          "logs:PutDeliverySource",
          "logs:PutDeliveryDestination",
          "logs:CreateDelivery",
          "logs:GetDeliverySource",
          "logs:DeleteDeliverySource",
          "logs:DeleteDeliveryDestination",
        ],
        resources: ["*"],
      })
    );

    // 5. Bedrock AgentCore Identity - GetResourceApiKey
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "BedrockAgentCoreIdentityGetResourceApiKey",
        effect: iam.Effect.ALLOW,
        actions: ["bedrock-agentcore:GetResourceApiKey"],
        resources: ["*"],
      })
    );

    // 6. Bedrock AgentCore Identity - Secrets Manager for Credentials
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "BedrockAgentCoreIdentityGetCredentialProviderClientSecret",
        effect: iam.Effect.ALLOW,
        actions: ["secretsmanager:GetSecretValue"],
        resources: ["*"],
      })
    );

    // 7. Bedrock AgentCore Identity - GetResourceOauth2Token
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "BedrockAgentCoreIdentityGetResourceOauth2Token",
        effect: iam.Effect.ALLOW,
        actions: ["bedrock-agentcore:GetResourceOauth2Token"],
        resources: ["*"],
      })
    );

    // 8. Bedrock Model Invocation
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "BedrockModelInvocation",
        effect: iam.Effect.ALLOW,
        actions: [
          "bedrock:InvokeModel",
          "bedrock:InvokeModelWithResponseStream",
          "bedrock:ApplyGuardrail",
        ],
        resources: ["*"],
      })
    );

    // 9. AWS Marketplace Subscribe
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "MarketplaceSubscribeOnFirstCall",
        effect: iam.Effect.ALLOW,
        actions: ["aws-marketplace:ViewSubscriptions", "aws-marketplace:Subscribe"],
        resources: ["*"],
        conditions: {
          StringEquals: {
            "aws:CalledViaLast": "bedrock.amazonaws.com",
          },
        },
      })
    );

    // 10. Bedrock AgentCore Code Interpreter
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "BedrockAgentCoreCodeInterpreter",
        effect: iam.Effect.ALLOW,
        actions: [
          "bedrock-agentcore:StartCodeInterpreterSession",
          "bedrock-agentcore:InvokeCodeInterpreter",
          "bedrock-agentcore:StopCodeInterpreterSession",
          "bedrock-agentcore:GetCodeInterpreter",
          "bedrock-agentcore:GetCodeInterpreterSession",
          "bedrock-agentcore:ListCodeInterpreterSessions",
        ],
        resources: ["*"],
      })
    );

    // 11. Bedrock AgentCore Identity - Workload Identity
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "BedrockAgentCoreIdentity",
        effect: iam.Effect.ALLOW,
        actions: [
          "bedrock-agentcore:CreateWorkloadIdentity",
          "bedrock-agentcore:GetWorkloadAccessTokenForUserId",
        ],
        resources: ["*"],
      })
    );

    // 12. AWS JWT Federation
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "AwsJwtFederation",
        effect: iam.Effect.ALLOW,
        actions: ["sts:GetWebIdentityToken"],
        resources: ["*"],
      })
    );

    // 13. DynamoDB Query Policy (Original requirement)
    const dynamoDbResources = props?.dynamoDbTableArn
      ? [props.dynamoDbTableArn, `${props.dynamoDbTableArn}/index/byCorpName`]
      : ["*"];

    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "DynamoDBQueryPolicy",
        effect: iam.Effect.ALLOW,
        actions: ["dynamodb:Query", "dynamodb:GetItem"],
        resources: dynamoDbResources,
      })
    );

    // 14. KMS Policy (for DynamoDB encryption)
    this.role.addToPolicy(
      new iam.PolicyStatement({
        sid: "KMSPolicy",
        effect: iam.Effect.ALLOW,
        actions: ["kms:*"],
        resources: ["*"],
      })
    );

    // CDK Nag Suppressions
    NagSuppressions.addResourceSuppressions(
      this.role,
      [
        {
          id: "AwsSolutions-IAM5",
          reason:
            "Wildcard permissions are required for Bedrock AgentCore runtime: " +
            "CloudWatch Logs for dynamic log groups, X-Ray tracing, CloudWatch metrics, " +
            "Bedrock foundation models and inference profiles, AgentCore identity resources, " +
            "Code Interpreter sessions, Marketplace subscriptions, and KMS keys for encryption",
        },
      ],
      true
    );

    // Output the Role ARN
    new cdk.CfnOutput(this, "AgentCoreRoleArn", {
      value: this.role.roleArn,
      description: "ARN of the OpenDART Bedrock AgentCore Runtime Role",
      exportName: "OpenDARTBedrockAgentCoreRuntimeRoleArn",
    });

    new cdk.CfnOutput(this, "AgentCoreRoleName", {
      value: this.role.roleName,
      description: "Name of the OpenDART Bedrock AgentCore Runtime Role",
      exportName: "OpenDARTBedrockAgentCoreRuntimeRoleName",
    });
  }
}
