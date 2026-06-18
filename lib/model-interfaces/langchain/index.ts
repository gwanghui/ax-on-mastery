import * as cdk from "aws-cdk-lib";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as iam from "aws-cdk-lib/aws-iam";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as lambdaEventSources from "aws-cdk-lib/aws-lambda-event-sources";
import * as logs from "aws-cdk-lib/aws-logs";
import { CfnEndpoint } from "aws-cdk-lib/aws-sagemaker";
import * as sns from "aws-cdk-lib/aws-sns";
import * as sqs from "aws-cdk-lib/aws-sqs";
import { Construct } from "constructs";
import * as path from "path";
import { RagEngines } from "../../rag-engines";
import { Shared } from "../../shared";
import { SystemConfig } from "../../shared/types";
import { AURORA_DB_USERS } from "../../rag-engines/aurora-pgvector";
import * as packageJson from "../../../package.json";

interface LangChainInterfaceProps {
  readonly shared: Shared;
  readonly config: SystemConfig;
  readonly ragEngines?: RagEngines;
  readonly messagesTopic: sns.Topic;
  readonly sessionsTable: dynamodb.Table;
  readonly corporationTable: dynamodb.Table;
  readonly byUserIdIndex: string;
  readonly applicationTable: dynamodb.Table;
  readonly chatbotFilesBucket: s3.Bucket;
  readonly guardrailsLambdaFunction?: lambda.Function;
  readonly guardrailsLambdaFunctionAlias?: lambda.Alias;
}

export class LangChainInterface extends Construct {
  public readonly ingestionQueue: sqs.Queue;
  public readonly requestHandler: lambda.Function;
  public readonly requestHandlerSecurityGroup: ec2.SecurityGroup;

  constructor(scope: Construct, id: string, props: LangChainInterfaceProps) {
    super(scope, id);

    // Create dedicated security group for Lambda request handler
    // This allows external services (like Bifrost Gateway) to whitelist this security group
    const requestHandlerSecurityGroup = new ec2.SecurityGroup(
      this,
      "RequestHandlerSecurityGroup",
      {
        vpc: props.shared.vpc,
        description: "Security group for LangChain request handler Lambda",
        allowAllOutbound: true,
      }
    );

    this.requestHandlerSecurityGroup = requestHandlerSecurityGroup;

    const requestHandler = new lambda.Function(this, "RequestHandler", {
      vpc: props.shared.vpc,
      securityGroups: [requestHandlerSecurityGroup],
      code: props.shared.sharedCode.bundleWithLambdaAsset(
        path.join(__dirname, "./functions/request-handler")
      ),
      handler: "index.handler",
      description: "Langchain request handler",
      runtime: props.shared.pythonRuntime,
      architecture: props.shared.lambdaArchitecture,
      tracing: props.config.advancedMonitoring
        ? lambda.Tracing.ACTIVE
        : lambda.Tracing.DISABLED,
      timeout: cdk.Duration.minutes(15),
      // (2025-03-09) KSH (실험): 메모리 크기 = 2048MB
      memorySize: 2048,
      logGroup: new logs.LogGroup(this, "LangChainRequestHandlerLogGroup", {
        retention: props.config.logRetention ?? logs.RetentionDays.ONE_WEEK,
        removalPolicy:
          props.config.retainOnDelete === true
            ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
            : cdk.RemovalPolicy.DESTROY,
      }),
      loggingFormat: lambda.LoggingFormat.JSON,
      layers: [props.shared.powerToolsLayer, props.shared.commonLayer],
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        CHATBOT_FILES_BUCKET_NAME: props.chatbotFilesBucket.bucketName,
        CONFIG_PARAMETER_NAME: props.shared.configParameter.parameterName,
        SESSIONS_TABLE_NAME: props.sessionsTable.tableName,
        CORPORATION_TABLE_NAME: props.corporationTable.tableName,
        SESSIONS_BY_USER_ID_INDEX_NAME: props.byUserIdIndex,
        APPLICATIONS_TABLE_NAME: props.applicationTable.tableName,
        API_KEYS_SECRETS_ARN: props.shared.apiKeysSecret.secretArn,
        MESSAGES_TOPIC_ARN: props.messagesTopic.topicArn,
        WORKSPACES_TABLE_NAME:
          props.ragEngines?.workspacesTable.tableName ?? "",
        WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME:
          props.ragEngines?.workspacesByObjectTypeIndexName ?? "",
        AURORA_DB_USER: AURORA_DB_USERS.READ_ONLY,
        AURORA_DB_HOST:
          props.ragEngines?.auroraPgVector?.database?.clusterEndpoint
            ?.hostname ?? "",
        AURORA_DB_PORT:
          props.ragEngines?.auroraPgVector?.database?.clusterEndpoint?.port +
          "",
        SAGEMAKER_RAG_MODELS_ENDPOINT:
          props.ragEngines?.sageMakerRagModels?.model?.endpoint
            ?.attrEndpointName ?? "",
        OPEN_SEARCH_COLLECTION_ENDPOINT:
          props.ragEngines?.openSearchVector?.openSearchCollectionEndpoint ??
          "",
        DEFAULT_KENDRA_INDEX_ID:
          props.ragEngines?.kendraRetrieval?.kendraIndex?.attrId ?? "",
        DEFAULT_KENDRA_INDEX_NAME:
          props.ragEngines?.kendraRetrieval?.kendraIndex?.name ?? "",
        DEFAULT_KENDRA_S3_DATA_SOURCE_ID:
          props.ragEngines?.kendraRetrieval?.kendraS3DataSource?.attrId ?? "",
        DEFAULT_KENDRA_S3_DATA_SOURCE_BUCKET_NAME:
          props.ragEngines?.kendraRetrieval?.kendraS3DataSourceBucket
            ?.bucketName ?? "",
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
        // BIFROST_GATEWAY_URL: Loaded at runtime from SSM Parameter (no env var needed)
      },
    });

    props.chatbotFilesBucket.grantReadWrite(requestHandler);

    // Grant SSM parameter read permission for Bifrost Gateway endpoint (runtime lookup)
    requestHandler.addToRolePolicy(
      new iam.PolicyStatement({
        effect: iam.Effect.ALLOW,
        actions: ["ssm:GetParameter"],
        resources: [
          `arn:aws:ssm:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:parameter/axonmastery/bifrost/*`,
        ],
      })
    );

    const langchainRequestHandlerVersion = new lambda.Version(
      this,
      `LangchainRequestHandlerVersion-${Date.now()}`,
      {
        lambda: requestHandler,
        removalPolicy: cdk.RemovalPolicy.DESTROY,
      }
    );
    const requestHandlerAlias = new lambda.Alias(this, "RequestHandlerAlias", {
      aliasName: "Prod",
      // version: requestHandler.currentVersion,
      version: langchainRequestHandlerVersion,
      ...(props.config?.lambda?.provisionedConcurrencyLangchainRequestHandlerLambda != null && props.config.lambda.provisionedConcurrencyLangchainRequestHandlerLambda >= 1 &&
        {
          provisionedConcurrentExecutions: props.config.lambda.provisionedConcurrencyLangchainRequestHandlerLambda,
        }
      )
    });

    // CDK 출력 - Lambda 함수 이름, ARN 및 Alias
    new cdk.CfnOutput(this, "LangchainRequestHandlerFunctionName", {
      key: "LangchainRequestHandlerFunctionName",
      value: requestHandler.functionName,
      description: "Langchain Request Handler Lambda Function Name",
    });
    new cdk.CfnOutput(this, "LangchainRequestHandlerFunctionArn", {
      key: "LangchainRequestHandlerFunctionArn",
      value: requestHandler.functionArn,
      description: "Langchain Request Handler Lambda Function ARN",
    });
    new cdk.CfnOutput(this, "LangchainRequestHandlerFunctionAliasName", {
      key: "LangchainRequestHandlerFunctionAliasName",
      value: requestHandlerAlias.aliasName,
      description: "Langchain Request Handler Lambda Function Alias Name",
    });

    if (props.config.bedrock?.enabled) {
      requestHandler.addToRolePolicy(
        new iam.PolicyStatement({
          actions: [
            "bedrock:InvokeModel",
            "bedrock:ApplyGuardrail",
            "bedrock:InvokeModelWithResponseStream",
          ],
          resources: ["*"],
        })
      );

      if (props.config.bedrock?.roleArn) {
        requestHandler.addToRolePolicy(
          new iam.PolicyStatement({
            actions: ["sts:AssumeRole"],
            resources: [props.config.bedrock.roleArn],
          })
        );
      }
    }

    if (props.config.bedrock?.guardrails?.enabled) {
      requestHandler.addEnvironment(
        "BEDROCK_GUARDRAILS_ID",
        props.config.bedrock.guardrails.identifier
      );
      requestHandler.addEnvironment(
        "BEDROCK_GUARDRAILS_VERSION",
        props.config.bedrock.guardrails.version
      );
    }

    // (2025-09-10) KSH: Internal 가드레일 설정 추가
    if (props.config.internalGuardrails?.enabled) {
      if (props.guardrailsLambdaFunctionAlias) {
        requestHandler.addEnvironment(
          "INTERNAL_GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME",
          props.guardrailsLambdaFunctionAlias.aliasName
        );
      }

      if (props.guardrailsLambdaFunction) {
        requestHandler.addEnvironment(
          "INTERNAL_GUARDRAILS_LAMBDA_FUNCTION_NAME",
          props.guardrailsLambdaFunction.functionName
        );
        requestHandler.addEnvironment(
          "INTERNAL_GUARDRAILS_LAMBDA_FUNCTION_ARN",
          props.guardrailsLambdaFunction.functionArn
        );
        requestHandler.addToRolePolicy(
          new iam.PolicyStatement({
            actions: ["lambda:InvokeFunction"],
            resources: [
              `${props.guardrailsLambdaFunction.functionArn}:${props.guardrailsLambdaFunctionAlias?.aliasName ?? "*"}`,
            ],
          })
        );
      }
    }

    if (props.ragEngines?.auroraPgVector) {
      props.ragEngines.auroraPgVector.database.grantConnect(
        requestHandler,
        AURORA_DB_USERS.READ_ONLY
      );
      props.ragEngines?.auroraPgVector.database.connections.allowDefaultPortFrom(
        requestHandler
      );
    }

    if (props.ragEngines?.openSearchVector) {
      requestHandler.addToRolePolicy(
        new iam.PolicyStatement({
          actions: ["aoss:APIAccessAll"],
          resources: [
            props.ragEngines?.openSearchVector.openSearchCollection.attrArn,
          ],
        })
      );

      props.ragEngines.openSearchVector.addToAccessPolicy(
        "request-handler-langchain",
        [requestHandler.role?.roleArn],
        ["aoss:ReadDocument", "aoss:WriteDocument"]
      );
    }

    if (props.ragEngines) {
      props.ragEngines.workspacesTable.grantReadWriteData(requestHandler);
      props.ragEngines.documentsTable.grantReadWriteData(requestHandler);
    }

    if (props.ragEngines?.sageMakerRagModels?.model) {
      requestHandler.addToRolePolicy(
        new iam.PolicyStatement({
          actions: ["sagemaker:InvokeEndpoint"],
          resources: [props.ragEngines.sageMakerRagModels.model.endpoint.ref],
        })
      );
    }

    if (props.ragEngines?.kendraRetrieval) {
      props.ragEngines?.kendraRetrieval?.kendraS3DataSourceBucket?.grantRead(
        requestHandler
      );

      if (props.ragEngines.kendraRetrieval.kendraIndex) {
        requestHandler.addToRolePolicy(
          new iam.PolicyStatement({
            actions: ["kendra:Retrieve", "kendra:Query"],
            resources: [props.ragEngines.kendraRetrieval.kendraIndex.attrArn],
          })
        );
      }

      for (const item of props.config.rag.engines.kendra.external || []) {
        if (item.roleArn) {
          requestHandler.addToRolePolicy(
            new iam.PolicyStatement({
              actions: ["sts:AssumeRole"],
              resources: [item.roleArn],
            })
          );
        } else {
          requestHandler.addToRolePolicy(
            new iam.PolicyStatement({
              actions: ["kendra:Retrieve", "kendra:Query"],
              resources: [
                `arn:${cdk.Aws.PARTITION}:kendra:${
                  item.region ?? cdk.Aws.REGION
                }:${cdk.Aws.ACCOUNT_ID}:index/${item.kendraId}`,
              ],
            })
          );
        }
      }
    }

    if (props.config.rag.engines.knowledgeBase?.enabled) {
      for (const item of props.config.rag.engines.knowledgeBase.external ||
        []) {
        if (item.roleArn) {
          requestHandler.addToRolePolicy(
            new iam.PolicyStatement({
              actions: ["sts:AssumeRole"],
              resources: [item.roleArn],
            })
          );
        } else {
          requestHandler.addToRolePolicy(
            new iam.PolicyStatement({
              actions: ["bedrock:Retrieve"],
              resources: [
                `arn:${cdk.Aws.PARTITION}:bedrock:${
                  item.region ?? cdk.Aws.REGION
                }:${cdk.Aws.ACCOUNT_ID}:knowledge-base/${item.knowledgeBaseId}`,
              ],
            })
          );
        }
      }
    }

    props.sessionsTable.grantReadWriteData(requestHandler);
    props.corporationTable.grantReadWriteData(requestHandler);
    props.applicationTable.grantReadWriteData(requestHandler);
    props.messagesTopic.grantPublish(requestHandler);
    if (props.shared.kmsKey && requestHandler.role) {
      props.shared.kmsKey.grantEncrypt(requestHandler.role);
    }
    props.shared.apiKeysSecret.grantRead(requestHandler);
    props.shared.configParameter.grantRead(requestHandler);

    // Add Amazon Bedrock permissions to the IAM role for the Lambda function
    requestHandler.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["bedrock:*", "bedrock:InvokeModelWithResponseStream"],
        resources: ["*"],
      })
    );

    requestHandler.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "comprehend:DetectDominantLanguage",
          "comprehend:DetectSentiment",
        ],
        resources: ["*"],
      })
    );

    // (2025-03-25) KSH: 재무 정보 조회를 위한 DynamoDB 테이블 추가 권한
    // 아래 Terraform 전환 시 추가 전환할 것
    requestHandler.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["dynamodb:*"],
        resources: ["*"],
      })
    );
    // Amazon Verified Permissions 추가 권한
    requestHandler.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["verifiedpermissions:*"],
        resources: ["*"],
      })
    );

    const deadLetterQueue = new sqs.Queue(this, "DLQ", {
      encryption: props.shared.kmsKey ? sqs.QueueEncryption.KMS : undefined,
      encryptionMasterKey: props.shared.kmsKey,
      enforceSSL: true,
    });

    const queue = new sqs.Queue(this, "LangChainIngestionQueue", {
      encryption: props.shared.queueKmsKey
        ? sqs.QueueEncryption.KMS
        : undefined,
      encryptionMasterKey: props.shared.queueKmsKey,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
      // https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html#events-sqs-queueconfig
      visibilityTimeout: cdk.Duration.minutes(15 * 6),
      deadLetterQueue: {
        queue: deadLetterQueue,
        maxReceiveCount: 3,
      },
      enforceSSL: true,
    });

    queue.addToResourcePolicy(
      new iam.PolicyStatement({
        actions: ["sqs:SendMessage"],
        resources: [queue.queueArn],
        principals: [
          new iam.ServicePrincipal("events.amazonaws.com"),
          new iam.ServicePrincipal("sqs.amazonaws.com"),
        ],
      })
    );

    // (2025-03-09) KSH (실험): 배치 크기 = 1, 배치 윈도우 = 0
    requestHandlerAlias.addEventSource(
      new lambdaEventSources.SqsEventSource(queue, {
        batchSize: 1,
        maxBatchingWindow: cdk.Duration.seconds(0),
      })
    );

    this.ingestionQueue = queue;
    this.requestHandler = requestHandler;
  }

  public addSageMakerEndpoint({
    endpoint,
    name,
  }: {
    endpoint: CfnEndpoint;
    name: string;
  }) {
    this.requestHandler.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["sagemaker:InvokeEndpoint"],
        resources: [endpoint.ref],
      })
    );
    const cleanName = name.replace(/[\s./\-_]/g, "").toUpperCase();
    this.requestHandler.addEnvironment(
      `SAGEMAKER_ENDPOINT_${cleanName}`,
      endpoint.attrEndpointName
    );
  }
  // (2025-03-09) KSH: Done for Terraform conversion.
}
