import * as cdk from "aws-cdk-lib";
import * as appsync from "aws-cdk-lib/aws-appsync";
import * as iam from "aws-cdk-lib/aws-iam";
import {
  Code,
  Function as LambdaFunction,
  Alias,
  LayerVersion,
  LoggingFormat,
  Tracing,
  Runtime,
} from "aws-cdk-lib/aws-lambda";
import * as lambda from "aws-cdk-lib/aws-lambda";
import { SqsEventSource } from "aws-cdk-lib/aws-lambda-event-sources";
import { Construct } from "constructs";
import { Shared } from "../shared";
import { IQueue } from "aws-cdk-lib/aws-sqs";
import { ITopic } from "aws-cdk-lib/aws-sns";
import { UserPool } from "aws-cdk-lib/aws-cognito";
import { NodejsFunction } from "aws-cdk-lib/aws-lambda-nodejs";
import * as path from "path";
import { IKey } from "aws-cdk-lib/aws-kms";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as logs from "aws-cdk-lib/aws-logs";
import { SystemConfig } from "../shared/types";

interface RealtimeResolversProps {
  readonly queue: IQueue;
  readonly topic: ITopic;
  readonly topicKey: IKey;
  readonly userPool: UserPool;
  readonly shared: Shared;
  readonly api: appsync.GraphqlApi;
  readonly logRetention?: number;
  readonly retainOnDelete?: boolean;
  readonly advancedMonitoring?: boolean;
  readonly applicationTable: dynamodb.Table;
  readonly config?: SystemConfig;
}

export class RealtimeResolvers extends Construct {
  public readonly sendQueryHandler: LambdaFunction;
  public readonly outgoingMessageHandler: LambdaFunction;

  constructor(scope: Construct, id: string, props: RealtimeResolversProps) {
    super(scope, id);

    // See: https://docs.powertools.aws.dev/lambda/typescript/latest/getting-started/lambda-layers/#layer-arns
    //  * ap-northeast-2: arn:aws:lambda:ap-northeast-2:094274105915:layer:AWSLambdaPowertoolsTypeScriptV2:24
    const powertoolsLayerJS = LayerVersion.fromLayerVersionArn(
      this,
      "PowertoolsLayerJS",
      `arn:aws:lambda:${
        cdk.Stack.of(this).region
      }:094274105915:layer:AWSLambdaPowertoolsTypeScript:24`
    );

    const resolverFunction = new LambdaFunction(this, "lambda-resolver", {
      code: Code.fromAsset(
        "./lib/chatbot-api/functions/resolvers/send-query-lambda-resolver"
      ),
      handler: "index.handler",
      description: "Appsync resolver handling LLM Queries",
      runtime: Runtime.PYTHON_3_12,
      memorySize: 2048,
      tracing: props.advancedMonitoring ? Tracing.ACTIVE : Tracing.DISABLED,
      environment: {
        ...props.shared.defaultEnvironmentVariables,
        SNS_TOPIC_ARN: props.topic.topicArn,
        APPLICATIONS_TABLE_NAME: props.applicationTable.tableName,
        VERSION_ID: Date.now().toString(),
        ...(props.config?.bedrock?.enabled
          ? {
              BEDROCK_REGION: props.config.bedrock.region,
              ...(props.config.bedrock?.agent?.enabled
                ? {
                    BEDROCK_AGENT_ENABLED: "true",
                    ...(props.config.bedrock.agent.agentId
                      ? {
                          BEDROCK_AGENT_ID: props.config.bedrock.agent.agentId,
                          BEDROCK_AGENT_ALIAS_ID:
                            props.config.bedrock.agent.agentAliasId,
                        }
                      : {}),
                  }
                : {}),
            }
          : {}),
      },
      // (2025-09-23) KSH: logRetention deprecated -> logGroup
      // logRetention: props.logRetention,
      logGroup: new logs.LogGroup(this, "ResolverFunctionLogGroup", {
        retention: props.logRetention,
        removalPolicy:
          props.retainOnDelete === true
            ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
            : cdk.RemovalPolicy.DESTROY,
      }),
      loggingFormat: LoggingFormat.JSON,
      layers: [props.shared.powerToolsLayer],
      vpc: props.shared.vpc,
    });
    const sendQueryLambdaResolverVersion = new lambda.Version(
      this,
      `SendQueryLambdaResolverVersion-${Date.now()}`,
      {
        lambda: resolverFunction,
        removalPolicy: cdk.RemovalPolicy.DESTROY,
      }
    );
    const resolverFunctionAlias = new Alias(this, "ResolverFunctionAlias", {
      aliasName: "Prod",
      version: sendQueryLambdaResolverVersion,
      ...(props.config?.lambda?.provisionedConcurrencyIncomingQueryHandlerLambda != null && props.config.lambda.provisionedConcurrencyIncomingQueryHandlerLambda >= 1 &&
        {
          provisionedConcurrentExecutions: props.config.lambda.provisionedConcurrencyIncomingQueryHandlerLambda,
        }
      )
    });

    const outgoingMessageHandler = new NodejsFunction(
      this,
      "outgoing-message-handler",
      {
        entry: path.join(
          __dirname,
          "functions/outgoing-message-appsync/index.ts"
        ),
        bundling: {
          externalModules: ["aws-xray-sdk-core", "@aws-sdk"],
        },
        layers: [powertoolsLayerJS],
        handler: "index.handler",
        description: "Sends LLM Responses to Appsync",
        runtime: Runtime.NODEJS_22_X,
        memorySize: 1024,
        loggingFormat: LoggingFormat.JSON,
        tracing: props.advancedMonitoring ? Tracing.ACTIVE : Tracing.DISABLED,
        logGroup: new logs.LogGroup(this, "OutgoingMessageHandlerLogGroup", {
          retention: props.logRetention,
          removalPolicy:
            props.retainOnDelete === true
              ? cdk.RemovalPolicy.RETAIN_ON_UPDATE_OR_DELETE
              : cdk.RemovalPolicy.DESTROY,
        }),
        environment: {
          ...props.shared.defaultEnvironmentVariables,
          GRAPHQL_ENDPOINT: props.api.graphqlUrl,
          COGNITO_USER_POOL_ID: props.userPool.userPoolId,
          VERSION_ID: Date.now().toString(),
        },
        vpc: props.shared.vpc,
      }
    );

    const outgoingMessageHandlerVersion = new lambda.Version(
      this,
      `OutgoingMessageHandlerVersion-${Date.now()}`,
      {
        lambda: outgoingMessageHandler,
        removalPolicy: cdk.RemovalPolicy.DESTROY,
      }
    );
    // const outgoingMessageHandlerVersion = outgoingMessageHandler.add('$LATEST');

    const outgoingMessageHandlerAlias = new Alias(
      this,
      "OutgoingMessageHandlerAlias",
      {
        aliasName: "Prod",
        // version: outgoingMessageHandler.currentVersion,
        version: outgoingMessageHandlerVersion,
        ...(props.config?.lambda?.provisionedConcurrencyOutgoingResponseHandlerLambda != null && props.config.lambda.provisionedConcurrencyOutgoingResponseHandlerLambda >= 1 &&
          {
            provisionedConcurrentExecutions: props.config.lambda.provisionedConcurrencyOutgoingResponseHandlerLambda,
          }
        )
      }
    );
    outgoingMessageHandlerAlias.addEventSource(
      new SqsEventSource(props.queue, {
        batchSize: 1,
        maxBatchingWindow: cdk.Duration.seconds(0),
      })
    );

    // Done.
    props.topic.grantPublish(resolverFunction);
    if (props.topicKey && resolverFunction.role) {
      props.topicKey.grant(
        resolverFunction.role,
        "kms:GenerateDataKey",
        "kms:Decrypt"
      );
    }

    // Grant permissions to invoke Bedrock agent if enabled.
    if (props.config?.bedrock?.agent?.enabled && resolverFunction.role) {
      resolverFunction.addToRolePolicy(
        new iam.PolicyStatement({
          effect: iam.Effect.ALLOW,
          actions: ["bedrock:InvokeAgent", "bedrock:InvokeAgentAlias"],
          resources: ["*"],
        })
      );
    }

    // Done
    props.applicationTable.grantReadData(resolverFunction);

    const functionDataSource = props.api.addLambdaDataSource(
      "realtimeResolverFunction",
      resolverFunctionAlias
    );
    const noneDataSource = props.api.addNoneDataSource("none", {
      name: "relay-source",
    });

    props.api.createResolver("send-message-resolver", {
      typeName: "Mutation",
      fieldName: "sendQuery",
      dataSource: functionDataSource,
    });

    props.api.createResolver("publish-response-resolver", {
      typeName: "Mutation",
      fieldName: "publishResponse",
      code: appsync.Code.fromAsset(
        "./lib/chatbot-api/functions/resolvers/publish-response-resolver.js"
      ),
      runtime: appsync.FunctionRuntime.JS_1_0_0,
      dataSource: noneDataSource,
    });

    props.api.createResolver("subscription-resolver", {
      typeName: "Subscription",
      fieldName: "receiveMessages",
      code: appsync.Code.fromAsset(
        "./lib/chatbot-api/functions/resolvers/subscribe-resolver.js"
      ),
      runtime: appsync.FunctionRuntime.JS_1_0_0,
      dataSource: noneDataSource,
    });

    this.sendQueryHandler = resolverFunction;
    this.outgoingMessageHandler = outgoingMessageHandler;
  }
}
