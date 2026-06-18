import * as cdk from "aws-cdk-lib";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as iam from "aws-cdk-lib/aws-iam";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as lambdaEventSources from "aws-cdk-lib/aws-lambda-event-sources";
import * as logs from "aws-cdk-lib/aws-logs";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as sns from "aws-cdk-lib/aws-sns";
import * as sqs from "aws-cdk-lib/aws-sqs";
import { Construct } from "constructs";
import * as path from "path";
import { Shared } from "../../shared";
import { SystemConfig } from "../../shared/types";
import * as packageJson from "../../../package.json";

interface BedrockAgentsInterfaceProps {
  readonly shared: Shared;
  readonly config: SystemConfig;
  readonly messagesTopic: sns.Topic;
  readonly sessionsTable: dynamodb.Table;
  readonly byUserIdIndex: string;
  readonly chatbotFilesBucket: s3.Bucket;
  readonly supervisorRuntimeArn?: string;
}

export class BedrockAgentsInterface extends Construct {
  public readonly ingestionQueue: sqs.Queue;
  public readonly requestHandler: lambda.Function;

  constructor(
    scope: Construct,
    id: string,
    props: BedrockAgentsInterfaceProps
  ) {
    super(scope, id);

    const ingestionQueue = new sqs.Queue(this, "IngestionQueue", {
      removalPolicy: cdk.RemovalPolicy.DESTROY,
      visibilityTimeout: cdk.Duration.minutes(16),
      deadLetterQueue: {
        maxReceiveCount: 3,
        queue: new sqs.Queue(this, "IngestionDLQ", {
          removalPolicy: cdk.RemovalPolicy.DESTROY,
        }),
      },
    });

    const requestHandler = new lambda.Function(this, "RequestHandler", {
      vpc: props.shared.vpc,
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/request-handler")
      ),
      handler: "index.handler",
      runtime: props.shared.pythonRuntime,
      architecture: props.shared.lambdaArchitecture,
      timeout: cdk.Duration.minutes(15),
      memorySize: 1024,
      logGroup: new logs.LogGroup(this, "BedrockAgentRequestHandlerLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy:
          props.config.retainOnDelete === true
            ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
            : cdk.RemovalPolicy.DESTROY,
      }),
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        CONFIG_PARAMETER_NAME: props.shared.configParameter.parameterName,
        SESSIONS_TABLE_NAME: props.sessionsTable.tableName,
        SESSIONS_BY_USER_ID_INDEX_NAME: props.byUserIdIndex,
        CHATBOT_FILES_BUCKET_NAME: props.chatbotFilesBucket.bucketName,
        MESSAGES_TOPIC_ARN: props.messagesTopic.topicArn,
        SUPERVISOR_RUNTIME_ARN: props.supervisorRuntimeArn || "",
        // (2025-03-15) KSH: 추가된 환경변수 - LangSmith
        // LANGSMITH_TRACING: "false",
        LANGSMITH_ENDPOINT: "https://api.smith.langchain.com",
        LANGSMITH_API_KEY_IN_SECRETS_MANAGER:
          "<Should be set in the AWS Secrets Manager>",
        // package.json의 name 속성을 사용
        LANGSMITH_PROJECT: packageJson.name,
        VERSION_ID: Date.now().toString(),
        // (2025-03-09) KSH: 추가된 환경변수 - AVP (Amazon Verified Permissions) Policy ID
        POLICY_STORE_ID_IN_SECRETS_MANAGER:
          "<Should be set in the AWS Secrets Manager>",
        OPENDART_API_KEY_IN_SECRETS_MANAGER:
          "Should be set in the AWS Secrets Manager",
      },
    });

    const agentRequestHandlerVersion = new lambda.Version(
      this,
      `AgentRequestHandlerVersion-${Date.now()}`,
      {
        lambda: requestHandler,
        removalPolicy: cdk.RemovalPolicy.DESTROY,
      }
    );
    const agentRequestHandlerAlias = new lambda.Alias(
      this,
      "AgentRequestHandlerAlias",
      {
        aliasName: "Prod",
        version: agentRequestHandlerVersion,
        ...(props.config?.lambda?.provisionedConcurrencyBedrockAgentHandlerLambda != null && props.config.lambda.provisionedConcurrencyBedrockAgentHandlerLambda >= 1 &&
          {
            provisionedConcurrentExecutions: props.config.lambda.provisionedConcurrencyBedrockAgentHandlerLambda,
          }
        )
      }
    );

    // requestHandler.addEventSource(
    //   new lambdaEventSources.SqsEventSource(ingestionQueue, {
    //     batchSize: 1,
    //     maxBatchingWindow: cdk.Duration.seconds(5),
    //     reportBatchItemFailures: true,
    //   })
    // );

    agentRequestHandlerAlias.addEventSource(
      new lambdaEventSources.SqsEventSource(ingestionQueue, {
        batchSize: 1,
        maxBatchingWindow: cdk.Duration.seconds(5),
        reportBatchItemFailures: true,
      })
    );

    props.sessionsTable.grantReadWriteData(requestHandler);
    props.chatbotFilesBucket.grantRead(requestHandler);
    props.messagesTopic.grantPublish(requestHandler);
    props.shared.apiKeysSecret.grantRead(requestHandler);
    props.shared.configParameter.grantRead(requestHandler);

    requestHandler.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "bedrock-agentcore:InvokeAgentRuntime",
          "bedrock-agentcore:ListAgentRuntimes",
        ],
        resources: [
          `arn:${cdk.Aws.PARTITION}:bedrock-agentcore:*:${cdk.Aws.ACCOUNT_ID}:runtime/*`,
        ],
      })
    );

    // CDK 출력
    new cdk.CfnOutput(this, "BedrockAgentRequestHandlerFunctionName", {
      key: "BedrockAgentRequestHandlerFunctionName",
      value: requestHandler.functionName,
      description: "Bedrock Agent Request Handler Lambda Function Name",
    });
    new cdk.CfnOutput(this, "BedrockAgentRequestHandlerFunctionArn", {
      key: "BedrockAgentRequestHandlerFunctionArn",
      value: requestHandler.functionArn,
      description: "Bedrock Agent Request Handler Lambda Function ARN",
    });
    new cdk.CfnOutput(this, "BedrockAgentRequestHandlerFunctionAliasName", {
      key: "BedrockAgentRequestHandlerFunctionAliasName",
      value: agentRequestHandlerAlias.aliasName,
      description:
        "Bedrock Agent Request Handler Lambda Function Alias Name (Prod)",
    });

    this.ingestionQueue = ingestionQueue;
    this.requestHandler = requestHandler;
  }
}
