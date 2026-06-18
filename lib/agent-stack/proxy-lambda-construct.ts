import * as cdk from "aws-cdk-lib";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as iam from "aws-cdk-lib/aws-iam";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import { Construct } from "constructs";
import { NagSuppressions } from "cdk-nag";
import { SystemConfig } from "../shared/types";

export interface ProxyLambdaConstructProps {
  readonly agentsTable: dynamodb.Table;  // Changed from runtimeMappingTable
  readonly config: SystemConfig;
}

/**
 * Proxy Lambda for AgentCore Gateway.
 *
 * This Lambda function receives tool invocations from the Gateway, looks up the
 * corresponding Runtime ARN in AGENTS_TABLE using GSI (byAgentName), invokes
 * the AgentCore Runtime, and returns the response in Gateway-compatible format.
 *
 * Configuration:
 * - Runtime: Python 3.12
 * - Timeout: 300 seconds
 * - Memory: 512 MB
 * - Environment: AGENTS_TABLE_NAME
 * - IAM: Read DynamoDB (with GSI), Invoke AgentCore Runtimes
 */
export class ProxyLambdaConstruct extends Construct {
  public readonly lambdaArn: string;
  public readonly lambdaFunction: lambda.Function;

  constructor(scope: Construct, id: string, props: ProxyLambdaConstructProps) {
    super(scope, id);

    // Create Lambda function
    this.lambdaFunction = new lambda.Function(this, "ProxyLambda", {
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: "index.handler",
      code: lambda.Code.fromAsset("lib/agent-stack/functions/proxy-lambda"),
      // (2026-03-14) KSH: 수행 시간이 긴 호출 및 복잡한 에이전트 상호작용을 처리하기 위해 타임아웃을 600초로 증가시킴
      timeout: cdk.Duration.seconds(600),
      memorySize: 512,
      environment: {
        AGENTS_TABLE_NAME: props.agentsTable.tableName,  // Changed from RUNTIME_MAPPING_TABLE
        VERSION_ID: Date.now().toString(),
      },
      description: "Proxy Lambda for routing Gateway requests to AgentCore Runtimes",
    });

    // Grant permissions to read from DynamoDB (includes GSI access)
    props.agentsTable.grantReadData(this.lambdaFunction);  // Changed from runtimeMappingTable

    // Grant permissions to invoke all AgentCore Runtimes
    this.lambdaFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["bedrock-agentcore:InvokeAgentRuntime"],
        resources: ["arn:aws:bedrock-agentcore:*:*:runtime/*"],
      })
    );

    // Provisioned Concurrency: Version + Alias (same pattern as Langchain Interface Lambda)
    const proxyLambdaVersion = new lambda.Version(
      this,
      `ProxyLambdaVersion-${Date.now()}`,
      {
        lambda: this.lambdaFunction,
        removalPolicy: cdk.RemovalPolicy.DESTROY,
      }
    );

    const proxyLambdaAlias = new lambda.Alias(this, "ProxyLambdaAlias", {
      aliasName: "Prod",
      version: proxyLambdaVersion,
      ...(props.config?.lambda?.provisionedConcurrencyAgentCoreProxyLambda != null && props.config.lambda.provisionedConcurrencyAgentCoreProxyLambda >= 1 &&
        {
          provisionedConcurrentExecutions: props.config.lambda.provisionedConcurrencyAgentCoreProxyLambda,
        }
      )
    });

    this.lambdaArn = proxyLambdaAlias.functionArn;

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

    // Output Lambda ARN for reference
    new cdk.CfnOutput(this, "ProxyLambdaArn", {
      value: this.lambdaArn,
      description: "ARN of the Proxy Lambda function (Prod alias)",
    });

    new cdk.CfnOutput(this, "ProxyLambdaName", {
      value: this.lambdaFunction.functionName,
      description: "Name of the Proxy Lambda function",
    });

    new cdk.CfnOutput(this, "ProxyLambdaAliasName", {
      value: proxyLambdaAlias.aliasName,
      description: "Proxy Lambda Function Alias Name (Prod)",
    });
  }
}
