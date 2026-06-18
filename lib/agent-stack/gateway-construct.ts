import * as cdk from "aws-cdk-lib";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as iam from "aws-cdk-lib/aws-iam";
import * as logs from "aws-cdk-lib/aws-logs";
import * as path from "path";
import { Construct } from "constructs";

export interface GatewayConstructProps {
  /**
   * ARN of the Proxy Lambda function that routes Gateway requests to AgentCore Runtimes
   */
  readonly proxyLambdaArn: string;

  /**
   * Shared resources for Lambda bundling
   */
  readonly shared: any;

  /**
   * System configuration
   */
  readonly config: any;
}

/**
 * AgentCore Gateway construct for multi-agent orchestration.
 * 
 * The Gateway provides an MCP server endpoint that the Supervisor Agent connects to
 * for tool discovery. Specialist agents are registered as Gateway targets dynamically
 * when deployed.
 * 
 * Key Features:
 * - MCP protocol for tool discovery
 * - AWS_IAM (SigV4) authentication for secure access
 * - Empty initial targets (dynamically added via Agent Registration Lambda)
 * - Gateway execution role with Lambda invoke permissions
 * 
 * Architecture:
 * Supervisor Agent → Gateway (MCP) → Proxy Lambda → AgentCore Runtimes
 */
export class GatewayConstruct extends Construct {
  /**
   * Gateway MCP endpoint URL
   * Format: https://{gateway-id}.gateway.bedrock-agentcore.{region}.amazonaws.com/mcp
   */
  public readonly gatewayUrl: string;

  /**
   * Gateway ARN for IAM permissions
   */
  public readonly gatewayArn: string;

  /**
   * Gateway ID for dynamic target registration
   */
  public readonly gatewayId: string;

  /**
   * Gateway execution role ARN
   */
  public readonly gatewayRoleArn: string;

  constructor(scope: Construct, id: string, props: GatewayConstructProps) {
    super(scope, id);

    // Create Gateway execution role
    // This role allows the Gateway to invoke the Proxy Lambda function
    const gatewayRole = new iam.Role(this, "GatewayRole", {
      assumedBy: new iam.ServicePrincipal("bedrock-agentcore.amazonaws.com"),
      description: "Execution role for AgentCore Gateway to invoke Proxy Lambda",
    });

    // Grant permission to invoke Proxy Lambda
    gatewayRole.addToPolicy(
      new iam.PolicyStatement({
        actions: ["lambda:InvokeFunction"],
        resources: [props.proxyLambdaArn],
      })
    );

    // Grant permission to invoke dynamically-created team proxy Lambdas
    gatewayRole.addToPolicy(
      new iam.PolicyStatement({
        actions: ["lambda:InvokeFunction"],
        resources: [`arn:aws:lambda:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:function:team-proxy-*`],
      })
    );

    this.gatewayRoleArn = gatewayRole.roleArn;

    // Lambda function to manage Gateway lifecycle
    // This ensures proper cleanup by deleting all targets before deleting the gateway
    const manageGatewayFunction = new lambda.Function(
      this,
      "ManageGateway",
      {
        code: props.shared.sharedCode.bundleWithLambdaAsset(
          path.join(__dirname, "./functions/manage-gateway")
        ),
        handler: "index.handler",
        runtime: props.shared.pythonRuntime,
        architecture: props.shared.lambdaArchitecture,
        timeout: cdk.Duration.minutes(15),
        memorySize: 512,
        layers: [props.shared.commonLayer], // Add commonLayer for updated boto3
        logGroup: new logs.LogGroup(this, "ManageGatewayLogGroup", {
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

    // Grant permissions to manage Gateway
    manageGatewayFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          // Gateway lifecycle management
          "bedrock-agentcore:CreateGateway",
          "bedrock-agentcore:GetGateway",
          "bedrock-agentcore:ListGateways",
          "bedrock-agentcore:DeleteGateway",
          "bedrock-agentcore:UpdateGateway",
          // GatewayTarget management
          "bedrock-agentcore:ListGatewayTargets",
          "bedrock-agentcore:DeleteGatewayTarget",
          "bedrock-agentcore:SynchronizeGatewayTargets",
          "bedrock-agentcore:CreateGatewayTarget",
          "bedrock-agentcore:UpdateGatewayTarget",
          "bedrock-agentcore:GetGatewayTarget",
          // WorkloadIdentity complete lifecycle management
          "bedrock-agentcore:CreateWorkloadIdentity",
          "bedrock-agentcore:GetWorkloadIdentity",
          "bedrock-agentcore:ListWorkloadIdentities",
          "bedrock-agentcore:UpdateWorkloadIdentity",
          "bedrock-agentcore:DeleteWorkloadIdentity",
        ],
        resources: ["*"], // Gateway ARN not known until creation
      })
    );

    // Grant permission to pass the Gateway role
    manageGatewayFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["iam:PassRole"],
        resources: [gatewayRole.roleArn],
        conditions: {
          StringEquals: {
            "iam:PassedToService": "bedrock-agentcore.amazonaws.com",
          },
        },
      })
    );

    // Custom Resource to invoke Lambda
    const gateway = new cdk.CustomResource(this, "Gateway", {
      serviceToken: manageGatewayFunction.functionArn,
      properties: {
        GatewayName: "caesar-multi-agent-gateway",
        RoleArn: gatewayRole.roleArn,
        AuthorizerType: "AWS_IAM",
        ProtocolType: "MCP",
        SearchType: "SEMANTIC",
      },
    });
    
    // CRITICAL: Ensure IAM roles are created before Custom Resource executes
    // This prevents "AccessDenied" errors due to IAM eventual consistency
    gateway.node.addDependency(gatewayRole);
    if (manageGatewayFunction.role) {
      gateway.node.addDependency(manageGatewayFunction.role);
    }

    // Extract Gateway properties from Custom Resource
    this.gatewayId = gateway.getAttString("gatewayId");
    this.gatewayArn = gateway.getAttString("gatewayArn");
    this.gatewayUrl = `https://${this.gatewayId}.gateway.bedrock-agentcore.${
      cdk.Stack.of(this).region
    }.amazonaws.com/mcp`;

    // Output Gateway URL for Supervisor Agent configuration
    new cdk.CfnOutput(this, "GatewayMcpUrl", {
      value: this.gatewayUrl,
      description: "Gateway MCP endpoint URL for Supervisor Agent",
      exportName: `${cdk.Stack.of(this).stackName}-GatewayMcpUrl`,
    });

    // Output Gateway ID for dynamic target registration
    new cdk.CfnOutput(this, "GatewayId", {
      value: this.gatewayId,
      description: "Gateway ID for dynamic target registration",
      exportName: `${cdk.Stack.of(this).stackName}-GatewayId`,
    });

    // Output Gateway ARN for IAM permissions
    new cdk.CfnOutput(this, "GatewayArn", {
      value: this.gatewayArn,
      description: "Gateway ARN for IAM permissions",
      exportName: `${cdk.Stack.of(this).stackName}-GatewayArn`,
    });

    // Output Gateway execution role ARN
    new cdk.CfnOutput(this, "GatewayRoleArn", {
      value: this.gatewayRoleArn,
      description: "Gateway execution role ARN",
      exportName: `${cdk.Stack.of(this).stackName}-GatewayRoleArn`,
    });
  }
}
