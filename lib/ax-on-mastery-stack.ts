import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import { SystemConfig, ModelInterface, Direction } from "./shared/types";
import { Authentication } from "./authentication";
import { Monitoring } from "./monitoring";
import { UserInterface } from "./user-interface";
import { Shared } from "./shared";
import { ChatBotApi } from "./chatbot-api";
import { RagEngines } from "./rag-engines";
import { Models } from "./models";
import { LangChainInterface } from "./model-interfaces/langchain";
import { IdeficsInterface } from "./model-interfaces/idefics";
import { BedrockAgentsInterface } from "./model-interfaces/bedrock-agents";
import { AgentStackWrapper } from "./agent-stack/agent-stack";
import * as subscriptions from "aws-cdk-lib/aws-sns-subscriptions";
import * as sns from "aws-cdk-lib/aws-sns";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as iam from "aws-cdk-lib/aws-iam";
import * as cr from "aws-cdk-lib/custom-resources";
import { NagSuppressions } from "cdk-nag";
import * as ssm from "aws-cdk-lib/aws-ssm";
import { ILogGroup } from "aws-cdk-lib/aws-logs";
import { SageMakerNotebook } from "./sagemaker-notebook";
import { Guardrails } from "./guardrails";
import { SecurityAddonsStack } from "./security-addons";
import { AgentCore } from "./agentcore";
import { ClaudeCodeTelemetryStack } from "./observability/claude-code-telemetry/claude-code-telemetry-stack";
import { BifrostStack } from "./ai-gateway/bifrost";

export interface AxOnMasteryStackProps extends cdk.StackProps {
  readonly config: SystemConfig;
}

export class AxOnMasteryStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: AxOnMasteryStackProps) {
    super(scope, id, {
      description: "AWS-Samsung SDS AX-on-Mastery (aws-sds-axom-2026-001)",
      ...props,
    });

    const shared = new Shared(this, "Shared", { config: props.config });
    const authentication = new Authentication(
      this,
      "Authentication",
      props.config
    );

    // (Terraform conversion) Skipped for now.
    const models = new Models(this, "Models", {
      config: props.config,
      shared,
    });

    let ragEngines: RagEngines | undefined = undefined;
    if (props.config.rag.enabled) {
      ragEngines = new RagEngines(this, "RagEngines", {
        shared,
        config: props.config,
      });
    }

    // (2025-08-14) KSH: 가드레일
    // ChatBotApi에서 가드레일 Lambda를 invoke하여 카탈로그를 노출하므로 ChatBotApi 생성 전에 초기화
    let guardrails: Guardrails | undefined = undefined;
    if (props.config.internalGuardrails?.enabled) {
      guardrails = new Guardrails(this, "Guardrails", {
        shared,
        config: props.config,
      });
    }

    const chatBotApi = new ChatBotApi(this, "ChatBotApi", {
      shared,
      config: props.config,
      ragEngines: ragEngines,
      userPool: authentication.userPool,
      modelsParameter: models.modelsParameter,
      models: models.models,
      guardrailsLambdaFunction: guardrails?.guardrailsLambdaFunction,
      guardrailsLambdaFunctionAlias: guardrails?.guardrailsLambdaFunctionAlias,
    });

    // Langchain Interface Construct
    // This is the model interface receiving messages from the websocket interface via the message topic
    // and interacting with the model via LangChain library
    const langchainModels = models.models.filter(
      (model) => model.interface === ModelInterface.LangChain
    );

    // check if any deployed model requires langchain interface or if bedrock is enabled from config
    let langchainInterface: LangChainInterface | undefined;
    // (Terrafom conversion) langchainModels.length == 0 but, bedrock is enabled.
    if (langchainModels.length > 0 || props.config.bedrock?.enabled) {
      langchainInterface = new LangChainInterface(this, "LangchainInterface", {
        shared,
        config: props.config,
        ragEngines,
        messagesTopic: chatBotApi.messagesTopic,
        sessionsTable: chatBotApi.sessionsTable,
        corporationTable: chatBotApi.corporationTable,
        byUserIdIndex: chatBotApi.byUserIdIndex,
        applicationTable: chatBotApi.applicationTable,
        chatbotFilesBucket: chatBotApi.filesBucket,
        guardrailsLambdaFunction: guardrails?.guardrailsLambdaFunction,
        guardrailsLambdaFunctionAlias: guardrails?.guardrailsLambdaFunctionAlias
      });

      // Route all incoming messages targeted to langchain to the langchain model interface queue
      chatBotApi.messagesTopic.addSubscription(
        new subscriptions.SqsSubscription(langchainInterface.ingestionQueue, {
          filterPolicyWithMessageBody: {
            direction: sns.FilterOrPolicy.filter(
              sns.SubscriptionFilter.stringFilter({
                allowlist: [Direction.In],
              })
            ),
            modelInterface: sns.FilterOrPolicy.filter(
              sns.SubscriptionFilter.stringFilter({
                allowlist: [ModelInterface.LangChain],
              })
            ),
          },
        })
      );

      // (TODO) Terraform conversion check.
      for (const model of models.models) {
        if (model.interface === ModelInterface.LangChain) {
          langchainInterface.addSageMakerEndpoint(model);
        }
      }
    }

    // Bedrock Agents Interface - must be declared before Agent Deployer Stack
    let bedrockAgentsInterface: BedrockAgentsInterface | undefined;
    if (props.config.bedrock?.enabled) {
      bedrockAgentsInterface = new BedrockAgentsInterface(
        this,
        "BedrockAgentsInterface",
        {
          shared,
          config: props.config,
          messagesTopic: chatBotApi.messagesTopic,
          sessionsTable: chatBotApi.sessionsTable,
          byUserIdIndex: chatBotApi.byUserIdIndex,
          chatbotFilesBucket: chatBotApi.filesBucket,
        },
      );

      // Route agent messages to bedrock agents interface.
      chatBotApi.messagesTopic.addSubscription(
        new subscriptions.SqsSubscription(
          bedrockAgentsInterface.ingestionQueue,
          {
            filterPolicyWithMessageBody: {
              modelInterface: sns.FilterOrPolicy.filter(
                sns.SubscriptionFilter.stringFilter({
                  allowlist: ["agent"],
                })
              ),
            },
          }
        )
      );
    }

    // Agent Deployer Stack (Nested Stack)
    // This handles automatic deployment of user-uploaded agents to AgentCore Runtime
    // and includes the Supervisor Agent for multi-agent orchestration
    let agentDeployerStack: AgentStackWrapper | undefined;
    if (props.config.agentDeployer?.enabled) {
      agentDeployerStack = new AgentStackWrapper(
        this,
        "AgentDeployerStack",
        {
          shared,
          config: props.config,
          messagesTopic: chatBotApi.messagesTopic,
          ragEngines: ragEngines ? {
            workspacesTable: ragEngines.workspacesTable,
            openSearchCollectionEndpoint: ragEngines.openSearchVector?.openSearchCollectionEndpoint,
          } : undefined,
          userPool: authentication.userPool,
        }
      );

      // Grant API resolver access to Agent resources
      const apiResolver = chatBotApi.resolvers[0]; // Main GraphQL resolver
      if (apiResolver) {
        agentDeployerStack.agentsTable.grantReadWriteData(apiResolver);
        agentDeployerStack.agentArtifactsBucket.grantReadWrite(apiResolver);
        agentDeployerStack.deploymentStateMachine.grantStartExecution(apiResolver);
        agentDeployerStack.cleanupAgentResourcesFunction.grantInvoke(apiResolver);

        // Add environment variables
        apiResolver.addEnvironment('AGENTS_TABLE_NAME', agentDeployerStack.agentsTable.tableName);
        apiResolver.addEnvironment('AGENT_ARTIFACTS_BUCKET_NAME', agentDeployerStack.agentArtifactsBucket.bucketName);
        apiResolver.addEnvironment('AGENT_ARTIFACTS_BUCKET_REGION', cdk.Aws.REGION);  // S3 bucket region for presigned URLs
        apiResolver.addEnvironment('AGENT_DEPLOYMENT_STATE_MACHINE_ARN', agentDeployerStack.deploymentStateMachine.stateMachineArn);
        apiResolver.addEnvironment('CLEANUP_AGENT_FUNCTION_NAME', agentDeployerStack.cleanupAgentResourcesFunction.functionName);

        // Team management resources
        agentDeployerStack.agentTeamsTable.grantReadWriteData(apiResolver);
        agentDeployerStack.agentCatalogTable.grantReadWriteData(apiResolver);
        agentDeployerStack.agentSubscriptionsTable.grantReadWriteData(apiResolver);
        agentDeployerStack.supervisorAsset.grantRead(apiResolver);
        agentDeployerStack.agenticRagAsset.grantRead(apiResolver);

        // Agent Token Denylist — revoke_subscription의 cascade 기록용
        if (agentDeployerStack.agentTokenDenylistTable) {
          agentDeployerStack.agentTokenDenylistTable.grantWriteData(apiResolver);
        }

        // Agent Invocation Role — 외부 시스템에 STS로 임시 발급하는 role
        const agentInvocationRole = new iam.Role(this, 'AgentInvocationRole', {
          assumedBy: new iam.ArnPrincipal(apiResolver.role!.roleArn),
          description: 'Temporary role for external systems to invoke AgentCore agents (issued via STS)',
          maxSessionDuration: cdk.Duration.hours(1),
        });
        agentInvocationRole.addToPolicy(
          new iam.PolicyStatement({
            actions: ['bedrock-agentcore:InvokeAgentRuntime'],
            resources: [`arn:${cdk.Aws.PARTITION}:bedrock-agentcore:*:${cdk.Aws.ACCOUNT_ID}:runtime/*`],
          })
        );
        apiResolver.addToRolePolicy(
          new iam.PolicyStatement({
            actions: ['sts:AssumeRole'],
            resources: [agentInvocationRole.roleArn],
          })
        );

        // Store all team config in a single SSM Parameter (avoids Lambda 4KB env var limit)
        const teamConfigParam = new ssm.StringParameter(this, 'TeamConfigParam', {
          parameterName: `/${this.stackName}/team-config`,
          stringValue: JSON.stringify({
            teamsTableName: agentDeployerStack.agentTeamsTable.tableName,
            catalogTableName: agentDeployerStack.agentCatalogTable.tableName,
            subscriptionsTableName: agentDeployerStack.agentSubscriptionsTable.tableName,
            supervisorAssetBucket: agentDeployerStack.supervisorAssetBucket,
            supervisorAssetKey: agentDeployerStack.supervisorAssetKey,
            agentcoreRegion: 'us-west-2',
            gatewayExecutionRoleArn: agentDeployerStack.gatewayExecutionRoleArn || '',
            teamProxyAssetBucket: agentDeployerStack.teamProxyAssetBucket || '',
            teamProxyAssetKey: agentDeployerStack.teamProxyAssetKey || '',
            teamProxyRoleArn: agentDeployerStack.teamProxyRoleArn || '',
            agenticRagAssetBucket: agentDeployerStack.agenticRagAssetBucket || '',
            agenticRagAssetKey: agentDeployerStack.agenticRagAssetKey || '',
            agentInvocationRoleArn: agentInvocationRole.roleArn,
            // Agent Token(OAuth 2.0) 엔드포인트 — getAgentTokenEndpoints Query 및
            // revoke_subscription cascade에서 참조
            agentTokenIssuer: agentDeployerStack.agentTokenIssuerUrl || '',
            agentTokenEndpoint: agentDeployerStack.agentTokenTokenEndpoint || '',
            agentTokenRevocationEndpoint: agentDeployerStack.agentTokenRevocationEndpoint || '',
            agentTokenJwksUri: agentDeployerStack.agentTokenJwksUri || '',
            denylistTableName: agentDeployerStack.agentTokenDenylistTable?.tableName || '',
          }),
          description: 'Agent team configuration for TeamManager',
        });
        teamConfigParam.grantRead(apiResolver);
        apiResolver.addEnvironment('TEAM_CONFIG_SSM', teamConfigParam.parameterName);

        // Grant InvokeAgentRuntime for team invocation
        apiResolver.addToRolePolicy(
          new iam.PolicyStatement({
            actions: ['bedrock-agentcore:InvokeAgentRuntime'],
            resources: [`arn:${cdk.Aws.PARTITION}:bedrock-agentcore:us-west-2:${cdk.Aws.ACCOUNT_ID}:runtime/*`],
          })
        );
        // AgentCore Memory permissions for team management
        apiResolver.addToRolePolicy(
          new iam.PolicyStatement({
            actions: [
              'bedrock-agentcore:CreateMemory',
              'bedrock-agentcore:DeleteMemory',
              'bedrock-agentcore:GetMemory',
            ],
            resources: ['*'],
          })
        );
        // AgentCore Gateway permissions for team-specific gateway management
        apiResolver.addToRolePolicy(
          new iam.PolicyStatement({
            actions: [
              // Gateway lifecycle
              'bedrock-agentcore:CreateGateway',
              'bedrock-agentcore:GetGateway',
              'bedrock-agentcore:ListGateways',
              'bedrock-agentcore:DeleteGateway',
              'bedrock-agentcore:UpdateGateway',
              // GatewayTarget management
              'bedrock-agentcore:CreateGatewayTarget',
              'bedrock-agentcore:GetGatewayTarget',
              'bedrock-agentcore:ListGatewayTargets',
              'bedrock-agentcore:DeleteGatewayTarget',
              'bedrock-agentcore:UpdateGatewayTarget',
              'bedrock-agentcore:SynchronizeGatewayTargets',
              // WorkloadIdentity lifecycle
              'bedrock-agentcore:CreateWorkloadIdentity',
              'bedrock-agentcore:GetWorkloadIdentity',
              'bedrock-agentcore:ListWorkloadIdentities',
              'bedrock-agentcore:UpdateWorkloadIdentity',
              'bedrock-agentcore:DeleteWorkloadIdentity',
            ],
            resources: ['*'],
          })
        );

        // Cognito AdminGetUser permission (이메일 조회용)
        apiResolver.addToRolePolicy(
          new iam.PolicyStatement({
            actions: [
              'cognito-idp:AdminGetUser',
              'cognito-idp:ListUsers',
              'cognito-idp:AdminListGroupsForUser',
            ],
            resources: [authentication.userPool.userPoolArn],
          })
        );

        // PassRole permission for Gateway creation (roleArn 전달 시 필요)
        apiResolver.addToRolePolicy(
          new iam.PolicyStatement({
            actions: ['iam:PassRole'],
            resources: [`arn:${cdk.Aws.PARTITION}:iam::${cdk.Aws.ACCOUNT_ID}:role/*`],
            conditions: {
              StringEquals: {
                'iam:PassedToService': [
                  'bedrock-agentcore.amazonaws.com',
                  'lambda.amazonaws.com',
                ],
              },
            },
          })
        );

        // Team Proxy Lambda dynamic management permissions
        apiResolver.addToRolePolicy(
          new iam.PolicyStatement({
            actions: [
              'lambda:CreateFunction',
              'lambda:DeleteFunction',
              'lambda:GetFunction',
              'lambda:UpdateFunctionConfiguration',
              'lambda:AddPermission',
              'lambda:RemovePermission',
            ],
            resources: [`arn:${cdk.Aws.PARTITION}:lambda:${cdk.Aws.REGION}:${cdk.Aws.ACCOUNT_ID}:function:team-proxy-*`],
          })
        );

        // Grant read access to team proxy lambda asset in S3
        if (agentDeployerStack.teamProxyAsset) {
          agentDeployerStack.teamProxyAsset.grantRead(apiResolver);
        }
      }

      // Update BedrockAgentsInterface Lambda with Supervisor ARN for multi-agent support
      if (bedrockAgentsInterface) {
        bedrockAgentsInterface.requestHandler.addEnvironment(
          "SUPERVISOR_RUNTIME_ARN",
          agentDeployerStack.supervisorRuntimeArn
        );
      }
    }

    // IDEFICS Interface Construct
    // This is the model interface receiving messages from the websocket interface via the message topic
    // and interacting with IDEFICS visual language models
    const ideficsModels = models.models.filter(
      (model) =>
        model.interface === ModelInterface.MultiModal &&
        model.name.toLocaleLowerCase().includes("idefics")
    );

    // (2025-03-14) KSH: 테라폼 전환 제외
    // check if any deployed model requires idefics interface
    let ideficsInterface;
    if (ideficsModels.length > 0) {
      ideficsInterface = new IdeficsInterface(this, "IdeficsInterface", {
        shared,
        config: props.config,
        messagesTopic: chatBotApi.messagesTopic,
        sessionsTable: chatBotApi.sessionsTable,
        byUserIdIndex: chatBotApi.byUserIdIndex,
        chatbotFilesBucket: chatBotApi.filesBucket,
      });

      // Route all incoming messages targeted to idefics to the idefics model interface queue
      chatBotApi.messagesTopic.addSubscription(
        new subscriptions.SqsSubscription(ideficsInterface.ingestionQueue, {
          filterPolicyWithMessageBody: {
            direction: sns.FilterOrPolicy.filter(
              sns.SubscriptionFilter.stringFilter({
                allowlist: [Direction.In],
              })
            ),
            modelInterface: sns.FilterOrPolicy.filter(
              sns.SubscriptionFilter.stringFilter({
                allowlist: [ModelInterface.MultiModal],
              })
            ),
          },
        })
      );

      for (const model of models.models) {
        // if model name contains idefics then add to idefics interface
        if (model.interface === ModelInterface.MultiModal) {
          ideficsInterface.addSageMakerEndpoint(model);
        }
      }
    }

    // (2025-03-14) KSH: 테라폼 전환 완료
    const userInterface = new UserInterface(this, "UserInterface", {
      shared,
      config: props.config,
      userPoolId: authentication.userPool.userPoolId,
      userPoolClient: authentication.userPoolClient,
      userPoolClientId: authentication.userPoolClient.userPoolClientId,
      api: chatBotApi,
      chatbotFilesBucket: chatBotApi.filesBucket,
      uploadBucket: ragEngines?.uploadBucket,
      processingBucket: ragEngines?.processingBucket,
      agentArtifactsBucket: agentDeployerStack?.agentArtifactsBucket,
    });

    // UserInterface 생성 후 ChatBotApi resolver에 logo 업로드 권한 부여
    if (chatBotApi.resolvers.length > 0 && userInterface.websiteBucket && userInterface.cloudFrontDistribution) {
      const apiResolver = chatBotApi.resolvers[0]; // Main GraphQL resolver

      // S3 쓰기 권한 부여 (branding/* prefix에만)
      userInterface.websiteBucket.grantPut(apiResolver, 'branding/*');

      // CloudFront 캐시 무효화 권한 부여
      apiResolver.addToRolePolicy(new iam.PolicyStatement({
        effect: iam.Effect.ALLOW,
        actions: ['cloudfront:CreateInvalidation'],
        resources: [
          `arn:aws:cloudfront::${cdk.Aws.ACCOUNT_ID}:distribution/${userInterface.cloudFrontDistribution.distributionId}`
        ]
      }));

      // SSM Parameter Store에 브랜딩 설정 저장 (환경변수 4KB 제한 우회)
      const brandingConfig = new ssm.StringParameter(this, 'BrandingConfig', {
        parameterName: '/axonmastery/branding/config',
        stringValue: JSON.stringify({
          bucketName: userInterface.websiteBucket.bucketName,
          distributionId: userInterface.cloudFrontDistribution.distributionId,
        }),
        description: 'Logo rebranding configuration (bucket name, distribution ID)',
      });
      brandingConfig.grantRead(apiResolver);
    }

    // (2025-03-14) KSH: 테라폼 전환 제외
    if (props.config.cognitoFederation?.enabled) {
      const oAuthParams = {
        scopes: [
          "email",
          "phone",
          "profile",
          "openid",
          "aws.cognito.signin.user.admin",
        ],
        customProviderName: props.config.cognitoFederation?.customProviderName,
        customProviderType: props.config.cognitoFederation?.customProviderType,
        callbackUrls: [`https://${userInterface.publishedDomain}`],
        logoutUrls: [`https://${userInterface.publishedDomain}`],
      };

      const lambdaInvokePolicyStatement = new iam.PolicyStatement({
        actions: ["lambda:InvokeFunction"],
        resources: [authentication.updateUserPoolClient.functionArn],
      });

      // Create a Custom Resource to trigger the Lambda function
      const customResource = new cr.AwsCustomResource(
        this,
        "UpdateUserPoolClientCustomResource",
        {
          onUpdate: {
            service: "Lambda",
            action: "invoke",
            parameters: {
              FunctionName: authentication.updateUserPoolClient.functionName,
              Payload: JSON.stringify({
                oAuthV: oAuthParams,
              }),
            },
            physicalResourceId: cr.PhysicalResourceId.of(
              authentication.userPoolClient.userPoolClientId
            ),
          },
          policy: cr.AwsCustomResourcePolicy.fromStatements([
            lambdaInvokePolicyStatement,
          ]),
        }
      );

      // Ensure the custom resource is created after the UserPoolClient and userInterface and federated provider setup
      customResource.node.addDependency(authentication.updateUserPoolClient);
      customResource.node.addDependency(userInterface);
      if (props.config.cognitoFederation?.customProviderType == "OIDC") {
        customResource.node.addDependency(authentication.customOidcProvider);
      }
      if (props.config.cognitoFederation?.customProviderType == "SAML") {
        customResource.node.addDependency(authentication.customSamlProvider);
      }
    }

    // (2025-03-14) KSH: 테라폼 전환 제외
    const monitoringStack = new cdk.NestedStack(this, "MonitoringStack");
    const monitoringConstruct = new Monitoring(monitoringStack, "Monitoring", {
      shared,
      prefix: props.config.prefix,
      advancedMonitoring: props.config.advancedMonitoring === true,
      appsycnApi: chatBotApi.graphqlApi,
      // (2025-10-14) KSH: Lambda 로그 그룹 변화로 인한 참조 에러 Fix.
      appsyncResolversLogGroups: chatBotApi.resolvers
        .map((r) => r.logGroup)
        .filter((logGroup) => logGroup),
      llmRequestHandlersLogGroups: [
        ideficsInterface?.requestHandler?.logGroup,
        langchainInterface?.requestHandler?.logGroup,
        bedrockAgentsInterface?.requestHandler?.logGroup,
      ].filter((logGroup): logGroup is ILogGroup => logGroup !== undefined),
      cloudFrontDistribution: userInterface.cloudFrontDistribution,
      cognito: {
        userPoolId: authentication.userPool.userPoolId,
        clientId: authentication.userPoolClient.userPoolClientId,
      },
      tables: [
        chatBotApi.sessionsTable,
        chatBotApi.applicationTable,
        ...(ragEngines
          ? [ragEngines.workspacesTable, ragEngines.documentsTable]
          : []),
      ],
      sqs: [
        chatBotApi.outBoundQueue,
        ...(ideficsInterface ? [ideficsInterface.ingestionQueue] : []),
        ...(langchainInterface ? [langchainInterface.ingestionQueue] : []),
      ],
      aurora: ragEngines?.auroraPgVector?.database,
      opensearch: ragEngines?.openSearchVector?.openSearchCollection,
      kendra: ragEngines?.kendraRetrieval?.kendraIndex,
      buckets: [chatBotApi.filesBucket],
      ragFunctionProcessing: [
        ...(ragEngines ? [ragEngines.dataImport.rssIngestorFunction] : []),
      ],
      ragImportStateMachineProcessing: [
        ...(ragEngines
          ? [
              ragEngines.dataImport.fileImportWorkflow,
              ragEngines.dataImport.websiteCrawlingWorkflow,
            ]
          : []),
      ],
      ragEngineStateMachineProcessing: [
        ...(ragEngines
          ? [
              ragEngines.auroraPgVector?.createAuroraWorkspaceWorkflow,
              ragEngines.openSearchVector?.createOpenSearchWorkspaceWorkflow,
              ragEngines.kendraRetrieval?.createKendraWorkspaceWorkflow,
              ragEngines.deleteDocumentWorkflow,
              ragEngines.deleteWorkspaceWorkflow,
            ]
          : []),
      ],
    });

    if (monitoringConstruct.compositeAlarmTopic) {
      new cdk.CfnOutput(this, "CompositeAlarmTopicOutput", {
        key: "CompositeAlarmTopicOutput",
        value: monitoringConstruct.compositeAlarmTopic.topicName,
      });
    }

    // AgentCore Stack for OpenDART Bedrock Agent
    const agentCoreStack = new cdk.NestedStack(this, "AgentCoreStack");
    new AgentCore(agentCoreStack, "AgentCore", {
      // Optional: Pass specific resource ARNs if available
      // dynamoDbTableArn: ragEngines?.corporationTable?.tableArn,
      // secretsManagerArn: shared.apiKeysSecret.secretArn,
    });

    // 2025.03.25 - add by sunghyo
    if (props.config.sagemakerNotebook?.enabled) {
      new SageMakerNotebook(this, "SageMakerNotebook", {
        instanceType: props.config.sagemakerNotebook?.instanceType,
        volumeSizeInGb: props.config.sagemakerNotebook?.volumeSizeInGb,
      });
    }

    // (2025-09-22) KSH: Security Addons including Amazon Verified Permissions.
    if (props.config.securityAddons?.enabled) {
      const securityAddonsNestedStack = new cdk.NestedStack(
        this,
        "SecurityAddonsNestedStack"
      );
      new SecurityAddonsStack(
        securityAddonsNestedStack,
        "SecurityAddonsStack",
        {
          config: props.config,
          shared: shared,
        }
      );
    }

    // (2026-03-06) KSH: Claude Code Observability with OpenTelemetry 스택 (Nested Stack)
    if (props.config.observability?.claudeCodeTelemetry?.enabled) {
      const claudeCodeTelemetryNestedStack = new cdk.NestedStack(
        this,
        "ClaudeCodeTelemetryNestedStack"
      );
      const claudeCodeTelemetryStack = new ClaudeCodeTelemetryStack(
        claudeCodeTelemetryNestedStack,
        "ClaudeCodeTelemetryStack", {
        config: props.config,
        shared: shared,
      });

      // Output telemetry endpoints in parent stack
      new cdk.CfnOutput(this, "ClaudeCodeTelemetryGrpcCollectorEndpoint", {
        key: "ClaudeCodeTelemetryGrpcCollectorEndpoint",
        value: claudeCodeTelemetryStack.grpcCollectorEndpoint,
        description: "Claude Code Telemetry gRPC Collector Endpoint (OTLP/gRPC)"
      });
      new cdk.CfnOutput(this, "ClaudeCodeTelemetryHttpCollectorEndpoint", {
        key: "ClaudeCodeTelemetryHttpCollectorEndpoint",
        value: claudeCodeTelemetryStack.httpCollectorEndpoint,
        description: "Claude Code Telemetry HTTP Collector Endpoint (OTLP/HTTP)"
      });
      new cdk.CfnOutput(this, "ClaudeCodeTelemetryGrafanaEndpoint", {
        key: "ClaudeCodeTelemetryGrafanaEndpoint",
        value: claudeCodeTelemetryStack.grafanaEndpoint,
        description: "Grafana Workspace URL for Claude Code Telemetry"
      });
      new cdk.CfnOutput(this, "ClaudeCodeTelemetryAmpRemoteWriteEndpoint", {
        key: "ClaudeCodeTelemetryAmpRemoteWriteEndpoint",
        value: claudeCodeTelemetryStack.ampRemoteWriteEndpointUrl,
        description: "Amazon Managed Prometheus (AMP) Remote Write Endpoint URL"
      });
      new cdk.CfnOutput(this, "ClaudeCodeTelemetryAmpRemoteQueryEndpoint", {
        key: "ClaudeCodeTelemetryAmpRemoteQueryEndpoint",
        value: claudeCodeTelemetryStack.ampRemoteQueryEndpointUrl,
        description: "Amazon Managed Prometheus (AMP) Remote Query Endpoint URL"
      });
    }

    // AI Gateway - Bifrost (LLM Gateway on ECS Fargate)
    if (props.config.aiGateway?.bifrost?.enabled) {
      // NAT Gateway EIP를 CDK construct tree에서 직접 획득 (Bifrost ALB 화이트리스팅용)
      const natGatewayElasticIps: string[] = [];
      for (const subnet of shared.vpc.publicSubnets) {
        const eip = subnet.node.tryFindChild('EIP') as ec2.CfnEIP;
        if (eip) {
          natGatewayElasticIps.push(eip.attrPublicIp);
        }
      }

      const bifrostNestedStack = new cdk.NestedStack(
        this,
        "BifrostNestedStack"
      );
      const bifrostStack = new BifrostStack(
        bifrostNestedStack,
        "BifrostStack",
        {
          config: props.config,
          shared: shared,
          // Pass Lambda Security Group for cross-service security group reference
          lambdaSecurityGroup: langchainInterface?.requestHandlerSecurityGroup,
          // Pass NAT Gateway Elastic IPs for IP-based whitelisting
          natGatewayElasticIps,
        }
      );

      new cdk.CfnOutput(this, "BifrostAlbEndpoint", {
        key: "BifrostAlbEndpoint",
        value: bifrostStack.albEndpoint,
        description: "Bifrost AI Gateway ALB Endpoint",
      });

      if (natGatewayElasticIps.length > 0) {
        new cdk.CfnOutput(this, "NatGatewayElasticIps", {
          key: "NatGatewayElasticIps",
          value: natGatewayElasticIps.join(","),
          description: "NAT Gateway Elastic IP addresses for Bifrost ALB whitelisting",
        });
      }
    }

    // Output Lambda Security Group ID for Bifrost Gateway ALB whitelisting
    if (langchainInterface) {
      new cdk.CfnOutput(this, "LangChainRequestHandlerSecurityGroupId", {
        key: "LangChainRequestHandlerSecurityGroupId",
        value: langchainInterface.requestHandlerSecurityGroup.securityGroupId,
        description: "Security Group ID of LangChain request handler Lambda (for Bifrost ALB ingress rules)",
      });
    }

    /**
     * CDK NAG suppression
     */
    NagSuppressions.addResourceSuppressionsByPath(
      this,
      [
        `/${this.stackName}/Custom::CDKBucketDeployment8693BB64968944B69AAFB0CC9EB8756C1024MiB/Resource`,
      ],
      [
        {
          id: "AwsSolutions-L1",
          reason: "Lambda function created implicitly by CDK.",
        },
      ]
    );
    NagSuppressions.addResourceSuppressionsByPath(
      this,
      [
        // `/${this.stackName}/Authentication/UserPool/smsRole/Resource`,
        // `/${this.stackName}/Custom::CDKBucketDeployment8693BB64968944B69AAFB0CC9EB8756C/ServiceRole/DefaultPolicy/Resource`,
        `/${this.stackName}/Custom::CDKBucketDeployment8693BB64968944B69AAFB0CC9EB8756C1024MiB/ServiceRole/DefaultPolicy/Resource`,
        `/${this.stackName}/LogRetentionaae0aa3c5b4d4f87b02d85b201efdd8a/ServiceRole/Resource`,
        `/${this.stackName}/LogRetentionaae0aa3c5b4d4f87b02d85b201efdd8a/ServiceRole/DefaultPolicy/Resource`,

        // `/${this.stackName}/Custom::CDKBucketDeployment8693BB64968944B69AAFB0CC9EB8756C/ServiceRole/Resource`,
        `/${this.stackName}/Custom::CDKBucketDeployment8693BB64968944B69AAFB0CC9EB8756C1024MiB/ServiceRole/Resource`,
        `/${this.stackName}/ChatBotApi/ChatbotApi/proxyResolverFunction/ServiceRole/DefaultPolicy/Resource`,
        `/${this.stackName}/ChatBotApi/ChatbotApi/realtimeResolverFunction/ServiceRole/DefaultPolicy/Resource`,
        `/${this.stackName}/ChatBotApi/RestApi/GraphQLApiHandler/ServiceRole/Resource`,
        `/${this.stackName}/ChatBotApi/RestApi/GraphQLApiHandler/ServiceRole/DefaultPolicy/Resource`,
        `/${this.stackName}/ChatBotApi/Realtime/Resolvers/lambda-resolver/ServiceRole/Resource`,
        `/${this.stackName}/ChatBotApi/Realtime/Resolvers/lambda-resolver/ServiceRole/DefaultPolicy/Resource`,
        `/${this.stackName}/ChatBotApi/Realtime/Resolvers/outgoing-message-handler/ServiceRole/Resource`,
        `/${this.stackName}/ChatBotApi/Realtime/Resolvers/outgoing-message-handler/ServiceRole/DefaultPolicy/Resource`,
        ...(ideficsInterface
          ? [
              `/${this.stackName}/IdeficsInterface/MultiModalInterfaceRequestHandler/ServiceRole/DefaultPolicy/Resource`,
              `/${this.stackName}/IdeficsInterface/MultiModalInterfaceRequestHandler/ServiceRole/Resource`,
            ]
          : []),
        ...(langchainInterface
          ? [
              `/${this.stackName}/LangchainInterface/RequestHandler/ServiceRole/Resource`,
              `/${this.stackName}/LangchainInterface/RequestHandler/ServiceRole/DefaultPolicy/Resource`,
            ]
          : []),
        ...(bedrockAgentsInterface
          ? [
              `/${this.stackName}/BedrockAgentsInterface/RequestHandler/ServiceRole/Resource`,
              `/${this.stackName}/BedrockAgentsInterface/RequestHandler/ServiceRole/DefaultPolicy/Resource`,
            ]
          : []),
        ...(ideficsModels.length > 0
          ? [
              `/${this.stackName}/IdeficsInterface/ChatbotFilesPrivateApi/CloudWatchRole/Resource`,
              `/${this.stackName}/IdeficsInterface/S3IntegrationRole/DefaultPolicy/Resource`,
            ]
          : []),
      ],
      [
        {
          id: "AwsSolutions-IAM4",
          reason: "IAM role implicitly created by CDK.",
        },
        {
          id: "AwsSolutions-IAM5",
          reason: "IAM role implicitly created by CDK.",
        },
      ]
    );



    // Bedrock Agents Interface suppressions.
    if (bedrockAgentsInterface) {
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/BedrockAgentsInterface/IngestionQueue/Resource`,
          `/${this.stackName}/BedrockAgentsInterface/IngestionDLQ/Resource`,
        ],
        [
          {
            id: "AwsSolutions-SQS4",
            reason: "SQS queue is used internally and does not require SSL.",
          },
        ]
      );
    }

    if (ideficsModels.length > 0) {
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        `/${this.stackName}/IdeficsInterface/ChatbotFilesPrivateApi/DeploymentStage.prod/Resource`,
        [
          {
            id: "AwsSolutions-APIG3",
            reason: "WAF not required due to configured Cognito auth.",
          },
        ]
      );
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/IdeficsInterface/ChatbotFilesPrivateApi/Default/{folder}/{key}/GET/Resource`,
        ],
        [
          { id: "AwsSolutions-APIG4", reason: "Private API within a VPC." },
          { id: "AwsSolutions-COG4", reason: "Private API within a VPC." },
        ]
      );
    }

    // RAG configuration
    if (props.config.rag.enabled) {
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/RagEngines/DataImport/FileImportBatchJob/FileImportJobRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/WebCrawlerBatchJob/WebCrawlerJobRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/FileImportBatchJob/FargateFileImportContainer/ExecutionRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/FileImportBatchJob/RagXGpuFileImportContainer/ExecutionRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/FileImportBatchJob/RagXCpuFileImportContainer/ExecutionRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/WebCrawlerBatchJob/WebCrawlerContainer/ExecutionRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/FileImportWorkflow/FileImportStateMachine/Role/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/WebsiteCrawlingWorkflow/WebsiteCrawling/Role/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/UploadHandler/ServiceRole/Resource`,
          `/${this.stackName}/RagEngines/DataImport/UploadHandler/ServiceRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/Workspaces/DeleteWorkspace/DeleteWorkspaceFunction/ServiceRole/Resource`,
          `/${this.stackName}/RagEngines/Workspaces/DeleteWorkspace/DeleteWorkspaceFunction/ServiceRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/Workspaces/DeleteWorkspace/DeleteWorkspace/Role/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/Workspaces/DeleteDocument/DeleteDocumentFunction/ServiceRole/Resource`,
          `/${this.stackName}/RagEngines/Workspaces/DeleteDocument/DeleteDocumentFunction/ServiceRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/Workspaces/DeleteDocument/DeleteDocument/Role/DefaultPolicy/Resource`,
          `/${this.stackName}/BucketNotificationsHandler050a0587b7544547bf325f094a3db834/Role/Resource`,
          `/${this.stackName}/BucketNotificationsHandler050a0587b7544547bf325f094a3db834/Role/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/RssSubscription/RssIngestor/ServiceRole/Resource`,
          `/${this.stackName}/RagEngines/DataImport/RssSubscription/RssIngestor/ServiceRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/RssSubscription/triggerRssIngestorsFunction/ServiceRole/Resource`,
          `/${this.stackName}/RagEngines/DataImport/RssSubscription/triggerRssIngestorsFunction/ServiceRole/DefaultPolicy/Resource`,
          `/${this.stackName}/RagEngines/DataImport/RssSubscription/crawlQueuedRssPostsFunction/ServiceRole/Resource`,
          `/${this.stackName}/RagEngines/DataImport/RssSubscription/crawlQueuedRssPostsFunction/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "IAM role implicitly created by CDK.",
          },
          {
            id: "AwsSolutions-IAM5",
            reason: "IAM role implicitly created by CDK.",
          },
        ]
      );

      // AWS Batch GPU Compute Environment의 Instance Profile Role에 대한 AWS 관리형 정책 억제
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/RagEngines/DataImport/FileImportBatchJob/GpuComputeEnvironment/InstanceProfileRole/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "AWS Batch GPU Compute Environment requires AWS managed policy for EC2 Container Service.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AmazonEC2ContainerServiceforEC2Role",
            ],
          },
        ]
      );

      if (ragEngines?.sageMakerRagModels?.model) {
        NagSuppressions.addStackSuppressions(this, [
          {
            id: "AwsSolutions-SF1",
            reason: "SFN implicitly created by CDK.",
          },
          {
            id: "AwsSolutions-SF2",
            reason: "SFN implicitly created by CDK.",
          },
          {
            id: "AwsSolutions-IAM4",
            reason: "IAM role implicitly created by CDK.",
          },
          {
            id: "AwsSolutions-IAM5",
            reason: "IAM role implicitly created by CDK.",
          },
        ]);
        // NagSuppressions.addResourceSuppressionsByPath(
        //   this,
        //   [
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/CodeBuildRole/DefaultPolicy/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/OnEventHandler/ServiceRole/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/IsCompleteHandler/ServiceRole/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/Provider/framework-onEvent/ServiceRole/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/Provider/framework-onEvent/ServiceRole/DefaultPolicy/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/Provider/framework-isComplete/ServiceRole/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/Provider/framework-isComplete/ServiceRole/DefaultPolicy/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/Provider/framework-onTimeout/ServiceRole/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/Provider/framework-onTimeout/ServiceRole/DefaultPolicy/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/Provider/waiter-state-machine/Role/DefaultPolicy/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/Provider/waiter-state-machine/Resource`,
        //     `/${this.stackName}/RagEngines/SageMaker/Model/Multi821B6/SageMakerExecutionRole/DefaultPolicy/Resource`,
        //   ],
        //   [
        //     {
        //       id: "AwsSolutions-SF1",
        //       reason: "SFN implicitly created by CDK.",
        //     },
        //     {
        //       id: "AwsSolutions-SF2",
        //       reason: "SFN implicitly created by CDK.",
        //     },
        //     {
        //       id: "AwsSolutions-IAM4",
        //       reason: "IAM role implicitly created by CDK.",
        //     },
        //     {
        //       id: "AwsSolutions-IAM5",
        //       reason: "IAM role implicitly created by CDK.",
        //     },
        //   ]
        // );
      }
      if (props.config.rag.engines.aurora.enabled) {
        NagSuppressions.addResourceSuppressionsByPath(
          this,
          `/${this.stackName}/RagEngines/AuroraPgVector/AuroraDatabase/Secret/Resource`,
          [
            {
              id: "AwsSolutions-SMG4",
              reason: "Secret created implicitly by CDK.",
            },
          ]
        );
        NagSuppressions.addResourceSuppressionsByPath(
          this,
          [
            `/${this.stackName}/RagEngines/AuroraPgVector/DatabaseSetupFunction/ServiceRole/Resource`,
            `/${this.stackName}/RagEngines/AuroraPgVector/DatabaseSetupProvider/framework-onEvent/ServiceRole/Resource`,
            `/${this.stackName}/RagEngines/AuroraPgVector/DatabaseSetupProvider/framework-onEvent/ServiceRole/DefaultPolicy/Resource`,
            `/${this.stackName}/RagEngines/AuroraPgVector/CreateAuroraWorkspace/CreateAuroraWorkspaceFunction/ServiceRole/Resource`,
            `/${this.stackName}/RagEngines/AuroraPgVector/CreateAuroraWorkspace/CreateAuroraWorkspaceFunction/ServiceRole/DefaultPolicy/Resource`,
            `/${this.stackName}/RagEngines/AuroraPgVector/CreateAuroraWorkspace/CreateAuroraWorkspace/Role/DefaultPolicy/Resource`,
          ],
          [
            {
              id: "AwsSolutions-IAM4",
              reason: "IAM role implicitly created by CDK.",
            },
            {
              id: "AwsSolutions-IAM5",
              reason: "IAM role implicitly created by CDK.",
            },
          ]
        );
      }
      if (props.config.rag.engines.opensearch.enabled) {
        NagSuppressions.addResourceSuppressionsByPath(
          this,
          [
            `/${this.stackName}/RagEngines/OpenSearchVector/CreateOpenSearchWorkspace/CreateOpenSearchWorkspaceFunction/ServiceRole/Resource`,
            `/${this.stackName}/RagEngines/OpenSearchVector/CreateOpenSearchWorkspace/CreateOpenSearchWorkspaceFunction/ServiceRole/DefaultPolicy/Resource`,
            `/${this.stackName}/RagEngines/OpenSearchVector/CreateOpenSearchWorkspace/CreateOpenSearchWorkspace/Role/DefaultPolicy/Resource`,
          ],
          [
            {
              id: "AwsSolutions-IAM4",
              reason: "IAM role implicitly created by CDK.",
            },
            {
              id: "AwsSolutions-IAM5",
              reason: "IAM role implicitly created by CDK.",
            },
          ]
        );
      }
      if (props.config.rag.engines.kendra.enabled) {
        NagSuppressions.addResourceSuppressionsByPath(
          this,
          [
            `/${this.stackName}/RagEngines/KendraRetrieval/CreateKendraWorkspace/CreateKendraWorkspace/Role/DefaultPolicy/Resource`,
          ],
          [
            {
              id: "AwsSolutions-IAM4",
              reason: "IAM role implicitly created by CDK.",
            },
            {
              id: "AwsSolutions-IAM5",
              reason: "IAM role implicitly created by CDK.",
            },
          ]
        );
        if (props.config.rag.engines.kendra.createIndex) {
          NagSuppressions.addResourceSuppressionsByPath(
            this,
            [
              `/${this.stackName}/RagEngines/KendraRetrieval/KendraRole/DefaultPolicy/Resource`,
            ],
            [
              {
                id: "AwsSolutions-IAM5",
                reason:
                  "Access to all log groups required for CloudWatch log group creation.",
              },
            ]
          );
        }
      }
      // 2025.03.25 - add by sunghyo
      if (props.config.rag.engines.neo4j?.enabled) {
        NagSuppressions.addResourceSuppressionsByPath(
          this,
          [
            `/${this.stackName}/RagEngines/Neo4jStack/Neo4jSecurityGroup/Resource`,
          ],
          [
            {
              id: "AwsSolutions-EC23",
              reason: "No need to encrypt.",
            },
          ]
        );
      }
      if (props.config.rag.engines.neo4j?.enabled) {
        NagSuppressions.addResourceSuppressionsByPath(
          this,
          [`/${this.stackName}/RagEngines/Neo4jStack/Neo4jInstance/Resource`],
          [
            {
              id: "AwsSolutions-EC26",
              reason: "IAM role implicitly created by XXX.",
            },
            {
              id: "AwsSolutions-EC29",
              reason: "Do not use ASG.",
            },
          ]
        );
      }
    }

    if (props.config.sagemakerNotebook?.enabled) {
      NagSuppressions.addStackSuppressions(this, [
        {
          id: "AwsSolutions-SM1",
          reason: "No need to use VPC",
        },
        {
          id: "AwsSolutions-SM2",
          reason: "No need to encrypt.",
        },
        {
          id: "AwsSolutions-SM3",
          reason: "Have to have direct internet.",
        },
      ]);
    }

    // Implicitly created resources with changing paths
    NagSuppressions.addStackSuppressions(this, [
      {
        id: "CdkNagValidationFailure",
        reason: "Intrinstic function references.",
      },
    ]);
    // Lambda functions still using Python 3.12 even though latest runtime is 3.12. Can be removed after upgrade.
    NagSuppressions.addStackSuppressions(this, [
      {
        id: "AwsSolutions-L1",
        reason: "Not yet upgraded from Python 3.11 to 3.12.",
      },
    ]);

    // AwsCustomResource 싱글턴 Lambda 억제 (privateWebsite 또는 cognitoFederation 사용 시에만 존재)
    if (props.config.privateWebsite || props.config.cognitoFederation?.enabled) {
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AWS679f53fac002430cb0da5b7982bd2287/ServiceRole/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "IAM role implicitly created by CDK for AwsCustomResource singleton Lambda.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
            ],
          },
        ]
      );
    }

    if (props.config.privateWebsite) {
      const paths = [];
      for (
        let index = 0;
        index < shared.vpc.availabilityZones.length;
        index++
      ) {
        paths.push(
          `/${this.stackName}/UserInterface/PrivateWebsite/DescribeNetworkInterfaces-${index}/CustomResourcePolicy/Resource`
        );
      }
      paths.push(
        `/${this.stackName}/UserInterface/PrivateWebsite/describeVpcEndpoints/CustomResourcePolicy/Resource`
      );
      NagSuppressions.addResourceSuppressionsByPath(this, paths, [
        {
          id: "AwsSolutions-IAM5",
          reason:
            "Custom Resource requires permissions to Describe VPC Endpoint Network Interfaces",
        },
      ]);
    }

    // ==========================================
    // AgentDeployer Stack CDK Nag Suppressions
    // ==========================================
    if (agentDeployerStack) {
      // Step Functions State Machine
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentDeploymentWorkflow/Role/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "State Machine requires wildcard permissions for Lambda invocation and X-Ray tracing.",
            appliesTo: [
              "Resource::*",
            ],
          },
        ]
      );

      // Lambda Functions - CreateAgentInfra
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CreateAgentInfra/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "AgentCore deployment requires DynamoDB index access and IAM role permissions.",
            appliesTo: [
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
              "Resource::<AgentDeployerAgentTeamsTable7E6D59C6.Arn>/index/*",
              "Resource::arn:<AWS::Partition>:iam::<AWS::AccountId>:role/agent-*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CheckAgentCoreStatus/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "AgentCore status check requires DynamoDB index access and runtime wildcard permissions.",
            appliesTo: [
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
              "Resource::arn:<AWS::Partition>:bedrock-agentcore:us-west-2:<AWS::AccountId>:runtime/*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/SaveAgentMetadata/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "DynamoDB table requires index access for query operations.",
            appliesTo: [
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/NotifyDeploymentStatus/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "SNS encryption and DynamoDB index access require wildcard permissions.",
            appliesTo: [
              "Action::kms:GenerateDataKey*",
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CleanupAgentResources/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason:
              "Cleanup operations require wildcard permissions for S3, IAM, ECR, and AgentCore resources.",
            appliesTo: [
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
              "Action::s3:Abort*",
              "Action::s3:DeleteObject*",
              "Action::s3:GetBucket*",
              "Action::s3:GetObject*",
              "Action::s3:List*",
              // {
              //   regex: "/^Resource::arn:aws:s3:::bedrock-agentcore-sources-<AWS::AccountId>-us-west-2-[a-z0-9]{4}\\/\\*$/g",
              // },
              "Resource::arn:aws:s3:::bedrock-agentcore-codebuild-sources-<AWS::AccountId>-us-west-2/*",
              "Resource::<AgentDeployerAgentArtifactsBucketA43E5824.Arn>/*",
              "Resource::arn:<AWS::Partition>:iam::<AWS::AccountId>:role/agent-*",
              "Resource::arn:<AWS::Partition>:bedrock-agentcore:us-west-2:<AWS::AccountId>:runtime/*",
              "Resource::arn:<AWS::Partition>:bedrock-agentcore:us-west-2:<AWS::AccountId>:workload-identity-directory/*",
              "Resource::arn:<AWS::Partition>:ecr:us-west-2:<AWS::AccountId>:repository/bedrock-agentcore-*",
              "Resource::*",
            ],
          },
        ]
      );

      // ProxyLambda - IAM5 Wildcard Permissions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ProxyLambda/ProxyLambda/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Proxy Lambda requires wildcard permissions for multi-region AgentCore runtime access.",
            appliesTo: [
              "Resource::arn:aws:bedrock-agentcore:*:*:runtime/*",
            ],
          },
        ]
      );

      // TeamProxyLambdaRole - IAM5 Wildcard Permissions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/TeamProxyLambdaRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Team proxy Lambda role requires wildcard for multi-region AgentCore runtime invocation.",
            appliesTo: [
              "Resource::arn:aws:bedrock-agentcore:*:*:runtime/*",
            ],
          },
        ]
      );

      // TeamProxyLambdaRole - IAM4 AWS Managed Policy
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/TeamProxyLambdaRole/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "Team proxy Lambda role uses AWSLambdaBasicExecutionRole for CloudWatch Logs access.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
            ],
          },
        ]
      );

      // GatewayRole - IAM5 team-proxy-* wildcard
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/Gateway/GatewayRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Gateway role needs to invoke dynamically-created team proxy Lambda functions (team-proxy-*). Wildcard is scoped to team-proxy- prefix only.",
          },
        ]
      );

      // AgentInvocationRole - IAM5 Wildcard (runtime/*)
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentInvocationRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Agent invocation role issues temporary credentials scoped to AgentCore runtimes. Wildcard needed because target agent is determined at runtime.",
            appliesTo: [
              "Resource::arn:<AWS::Partition>:bedrock-agentcore:*:<AWS::AccountId>:runtime/*",
            ],
          },
        ]
      );

      // ManageGateway - IAM5 Wildcard Permissions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/Gateway/ManageGateway/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Gateway management requires wildcard permissions for listing and deleting gateway targets during cleanup.",
            appliesTo: [
              "Resource::*",
            ],
          },
        ]
      );

      // AgentRegistrationLambda - IAM5 Wildcard Permissions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentRegistration/AgentRegistrationLambda/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Agent registration requires wildcard permissions for runtime mapping table access.",
            appliesTo: [
              "Resource::*",
            ],
          },
        ]
      );

      // CodeBuild Role - IAM5 wildcard permissions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentBuilderRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason:
              "CodeBuild role requires wildcard permissions for S3, ECR, CloudWatch Logs, and CDK asset bucket access.",
            appliesTo: [
              // {
              //   regex: "/^Resource::arn:<AWS::Partition>:s3:::bedrock-agentcore-sources-<AWS::AccountId>-us-west-2-[a-z0-9]{4}\\/\\*$/g",
              // },
              "Resource::arn:<AWS::Partition>:s3:::bedrock-agentcore-codebuild-sources-<AWS::AccountId>-us-west-2/*",
              "Resource::*",
              "Resource::arn:<AWS::Partition>:ecr:us-west-2:<AWS::AccountId>:repository/bedrock-agentcore-*",
              "Resource::arn:<AWS::Partition>:logs:<AWS::Region>:<AWS::AccountId>:log-group:/aws/codebuild/agent-builder*",
              "Action::s3:GetBucket*",
              "Action::s3:GetObject*",
              "Action::s3:List*",
              {
                regex:
                  "/^Resource::arn:aws:logs:.*:.*:log-group:\\/aws\\/codebuild\\/<AgentDeployerAgentBuilderContainerProject.*>:\\*$/g",
              },
              {
                regex:
                  "/^Resource::arn:aws:logs:.*:.*:log-group:\\/aws\\/codebuild\\/<AgentDeployerAgentBuilderProject.*>:\\*$/g",
              },
              {
                regex:
                  "/^Resource::arn:aws:s3:::cdk-hnb659fds-assets-.*-.*\\/\\*$/g",
              },
              {
                regex:
                  "/^Resource::arn:aws:codebuild:.*:.*:report-group\\/<AgentDeployerAgentBuilderContainerProject.*>-\\*$/g",
              },
              {
                regex:
                  "/^Resource::arn:aws:codebuild:.*:.*:report-group\\/<AgentDeployerAgentBuilderProject.*>-\\*$/g",
              },
            ],
          },
        ]
      );

      // CodeBuild Projects
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentBuilderProject/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentBuilderContainerProject/Resource`,
        ],
        [
          {
            id: "AwsSolutions-CB4",
            reason: "CodeBuild projects use AWS managed encryption for build artifacts.",
          },
        ]
      );

      // S3 Bucket
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentArtifactsBucket/Resource`,
        ],
        [
          {
            id: "AwsSolutions-S1",
            reason: "Server access logs not required for agent artifacts bucket. Logs are captured via CloudTrail.",
          },
        ]
      );

      // Lambda Functions - IAM4 AWS Managed Policies
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ValidateAgentZip/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CreateAgentInfra/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CopyToUsWest2/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/BuildAgentPackage/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/PrepareDockerfile/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/DeployToAgentCore/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CheckAgentCoreStatus/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/SaveAgentMetadata/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/NotifyDeploymentStatus/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CleanupAgentResources/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentRegistration/AgentRegistrationLambda/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ProxyLambda/ProxyLambda/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/Gateway/ManageGateway/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ConfigureS3Bucket/ServiceRole/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "Lambda functions use AWS managed policies for basic execution and VPC access.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole",
              "Policy::arn:<AWS::Partition>:iam::aws:policy/BedrockAgentCoreFullAccess",
            ],
          },
        ]
      );

      // Lambda Functions - L1 Runtime Version
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ValidateAgentZip/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CreateAgentInfra/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CopyToUsWest2/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/BuildAgentPackage/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/PrepareDockerfile/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/DeployToAgentCore/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CheckAgentCoreStatus/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/SaveAgentMetadata/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/NotifyDeploymentStatus/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CleanupAgentResources/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentRegistration/AgentRegistrationLambda/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ProxyLambda/ProxyLambda/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/Gateway/ManageGateway/Resource`,
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ConfigureS3Bucket/Resource`,
        ],
        [
          {
            id: "AwsSolutions-L1",
            reason: "Lambda functions use Python 3.13 runtime which is the latest available version.",
          },
        ]
      );

      // Lambda Functions - IAM5 Wildcard Permissions (Additional)
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ValidateAgentZip/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "S3 read operations require wildcard permissions for bucket and object access.",
            appliesTo: [
              "Action::s3:GetBucket*",
              "Action::s3:GetObject*",
              "Action::s3:List*",
              "Resource::<AgentDeployerAgentArtifactsBucketA43E5824.Arn>/*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CopyToUsWest2/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason:
              "Cross-region S3 copy requires wildcard permissions for source and destination buckets.",
            appliesTo: [
              "Action::s3:GetBucket*",
              "Action::s3:GetObject*",
              "Action::s3:List*",
              "Resource::<AgentDeployerAgentArtifactsBucketA43E5824.Arn>/*",
              // {
              //   regex: "/^Resource::arn:<AWS::Partition>:s3:::bedrock-agentcore-sources-<AWS::AccountId>-us-west-2-[a-z0-9]{4}\\/\\*$/g",
              // },
              "Resource::arn:<AWS::Partition>:s3:::bedrock-agentcore-codebuild-sources-<AWS::AccountId>-us-west-2/*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/BuildAgentPackage/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason:
              "CodeBuild invocation and S3 access require wildcard permissions.",
            appliesTo: [
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
              // {
              //   regex: "/^Resource::arn:<AWS::Partition>:s3:::bedrock-agentcore-sources-<AWS::AccountId>-us-west-2-[a-z0-9]{4}\\/\\*$/g",
              // },
              "Resource::arn:<AWS::Partition>:s3:::bedrock-agentcore-codebuild-sources-<AWS::AccountId>-us-west-2/*"
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/PrepareDockerfile/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Dockerfile preparation requires S3 read/write wildcard permissions.",
            appliesTo: [
              "Action::s3:Abort*",
              "Action::s3:DeleteObject*",
              "Action::s3:GetBucket*",
              "Action::s3:GetObject*",
              "Action::s3:List*",
              "Resource::<AgentDeployerAgentArtifactsBucketA43E5824.Arn>/*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/ConfigureS3Bucket/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "S3 bucket configuration requires wildcard permissions for cross-region CodeBuild source bucket operations.",
            appliesTo: [
              "Resource::arn:<AWS::Partition>:s3:::bedrock-agentcore-codebuild-sources-<AWS::AccountId>-us-west-2/*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/CreateAgentInfra/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Agent infrastructure creation requires wildcard permissions for ECR and OpenSearch access.",
            appliesTo: [
              "Resource::arn:<AWS::Partition>:ecr:us-west-2:<AWS::AccountId>:repository/bedrock-agentcore-*",
              "Resource::*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/DeployToAgentCore/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "AgentCore deployment requires wildcard permissions for IAM role passthrough.",
            appliesTo: [
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
              "Resource::arn:<AWS::Partition>:iam::<AWS::AccountId>:role/agent-*",
            ],
          },
        ]
      );

      // Step Functions State Machine - IAM5 Lambda Invocation
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/AgentDeploymentWorkflow/Role/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "State Machine requires wildcard permissions for Lambda version invocation.",
            appliesTo: [
              "Resource::<AgentDeployerValidateAgentZip9C5F55ED.Arn>:*",
              "Resource::<AgentDeployerCreateAgentInfra3777517E.Arn>:*",
              "Resource::<AgentDeployerCopyToUsWest26546AC49.Arn>:*",
              "Resource::<AgentDeployerBuildAgentPackage3D341C91.Arn>:*",
              "Resource::<AgentDeployerPrepareDockerfile5BECDC7D.Arn>:*",
              "Resource::<AgentDeployerDeployToAgentCore2139BCE0.Arn>:*",
              "Resource::<AgentDeployerCheckAgentCoreStatus5BA38EC9.Arn>:*",
              "Resource::<AgentDeployerSaveAgentMetadata3835B477.Arn>:*",
              "Resource::<AgentDeployerNotifyDeploymentStatus1D761B2F.Arn>:*",
              "Resource::<AgentDeployerAgentRegistrationAgentRegistrationLambda8E9D5DEF.Arn>:*",
            ],
          },
        ]
      );

      // Supervisor Agent Suppressions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/OnEventFunction/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/IsCompleteFunction/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-onEvent/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-isComplete/ServiceRole/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-onTimeout/ServiceRole/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "Custom Resource provider functions use AWS managed policies.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/OnEventFunction/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/IsCompleteFunction/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-onEvent/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-isComplete/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-onTimeout/Resource`,
        ],
        [
          {
            id: "AwsSolutions-L1",
            reason: "Custom Resource provider functions use Python 3.13 runtime.",
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/OnEventFunction/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Supervisor deployment requires S3 and DynamoDB wildcard permissions.",
            appliesTo: [
              "Action::s3:GetBucket*",
              "Action::s3:GetObject*",
              "Action::s3:List*",
              "Action::s3:Abort*",
              "Action::s3:DeleteObject*",
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
              "Resource::<AgentDeployerAgentArtifactsBucketA43E5824.Arn>/*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/IsCompleteFunction/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Supervisor status check requires DynamoDB and AgentCore wildcard permissions.",
            appliesTo: [
              "Resource::<AgentDeployerAgentsTableCFD7665D.Arn>/index/*",
              "Resource::*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-onEvent/ServiceRole/DefaultPolicy/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-isComplete/ServiceRole/DefaultPolicy/Resource`,
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/framework-onTimeout/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Custom Resource framework requires Lambda version invocation permissions.",
            appliesTo: [
              "Resource::<SupervisorAgentOnEventFunctionD4E8AC11.Arn>:*",
              "Resource::<SupervisorAgentIsCompleteFunction866F5BBB.Arn>:*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/waiter-state-machine/Role/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Custom Resource waiter state machine requires Lambda version invocation permissions.",
            appliesTo: [
              "Resource::<SupervisorAgentSupervisorDeployerProviderframeworkisCompleteD5AEE45B.Arn>:*",
              "Resource::<SupervisorAgentSupervisorDeployerProviderframeworkonTimeoutDB1FC2DB.Arn>:*",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/SupervisorAgent/SupervisorDeployerProvider/waiter-state-machine/Resource`,
        ],
        [
          {
            id: "AwsSolutions-SF1",
            reason: "Custom Resource waiter state machine is internal CDK construct with minimal logging needs.",
          },
          {
            id: "AwsSolutions-SF2",
            reason: "Custom Resource waiter state machine is internal CDK construct with minimal tracing needs.",
          },
        ]
      );

      // BucketNotificationsHandler and Custom Resource Lambda
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/BucketNotificationsHandler050a0587b7544547bf325f094a3db834/Role/Resource`,
          `/${this.stackName}/AgentDeployerStack/AWS679f53fac002430cb0da5b7982bd2287/ServiceRole/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "CDK-generated custom resource handlers use AWS managed policies.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AWS679f53fac002430cb0da5b7982bd2287/Resource`,
        ],
        [
          {
            id: "AwsSolutions-L1",
            reason: "CDK-generated custom resource handler uses latest available runtime.",
          },
        ]
      );

      // Team Cleanup Lambda Suppressions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/TeamCleanupFunction/ServiceRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Team cleanup Lambda requires DynamoDB Streams read and Lambda invoke permissions with wildcards for dynamic resource ARNs.",
            appliesTo: [
              "Resource::*",
              `Resource::<AgentDeployerCleanupAgentResourcesC0E4D129.Arn>:*`,
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/TeamCleanupFunction/ServiceRole/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "Team cleanup Lambda uses AWS managed policies for basic execution.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
            ],
          },
        ]
      );

      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/AgentDeployerStack/AgentDeployer/TeamCleanupFunction/Resource`,
        ],
        [
          {
            id: "AwsSolutions-L1",
            reason: "Team cleanup Lambda uses Python 3.13 runtime.",
          },
        ]
      );
    }

    // (2026-03-07) Nag suppressions for observability Claude Code telemetry stack.
    if (props.config.observability?.claudeCodeTelemetry?.enabled) {
      // S3 bucket SSL/TLS enforcement suppressions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/ClaudeCodeEventsAccessLogsBucket/Resource`,
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/ClaudeCodeEventsAccessLogsBucket/Policy/Resource`,
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/ClaudeCodeEventsBucket/Resource`,
        ],
        [
          {
            id: "AwsSolutions-S10",
            reason: "S3 buckets for telemetry events use server-side encryption. SSL enforcement via bucket policy is not required for internal logging buckets.",
          },
        ]
      );

      // IAM wildcard permissions suppressions for Firehose role
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/FirehoseRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Kinesis Firehose requires wildcard permissions for S3 operations (Abort*, DeleteObject*, GetBucket*, GetObject*, List*) and Lambda invocation to process streaming data and manage objects across the bucket.",
            appliesTo: [
              "Action::s3:Abort*",
              "Action::s3:DeleteObject*",
              "Action::s3:GetBucket*",
              "Action::s3:GetObject*",
              "Action::s3:List*",
              "Resource::<ClaudeCodeEventsStackClaudeCodeEventsBucketF1E48346.Arn>/*",
              "Resource::<ClaudeCodeEventsStackClaudeCodeEventsFirehoseTransformerFunctionD5417438.Arn>:*",
            ],
          },
        ]
      );

      // Lambda execution role AWS managed policy suppressions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/ClaudeCodeEventsFirehoseTransformerFunction/ServiceRole/Resource`,
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/ClaudeCodeEventsPartitionRegisterFunction/ServiceRole/Resource`,
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/BucketNotificationsHandler050a0587b7544547bf325f094a3db834/Role/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "Lambda functions use AWSLambdaBasicExecutionRole for CloudWatch Logs access. This is a standard AWS managed policy appropriate for Lambda functions.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole",
            ],
          },
        ]
      );

      // Lambda runtime version suppressions
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/ClaudeCodeEventsFirehoseTransformerFunction/Resource`,
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/ClaudeCodeEventsPartitionRegisterFunction/Resource`,
        ],
        [
          {
            id: "AwsSolutions-L1",
            reason: "Lambda functions use the latest available Node.js runtime supported by CDK.",
          },
        ]
      );

      // Kinesis Data Firehose encryption suppression
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeEventsNestedStack/ClaudeCodeEventsStack/ClaudeCodeEventsFirehoseStream`,
        ],
        [
          {
            id: "AwsSolutions-KDF1",
            reason: "Kinesis Data Firehose delivers to S3 bucket with server-side encryption enabled. Stream-level encryption is not required for this internal telemetry use case.",
          },
        ]
      );

      // ECS Security Group validation failure suppression
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeTelemetryCollectorStack/ClaudeCodeTelemetryCollectorEcsSecurityGroup/Resource`,
        ],
        [
          {
            id: "CdkNagValidationFailure",
            reason: "Security group references VPC CIDR block via intrinsic function (Fn::GetAtt), which cannot be validated at synthesis time.",
          },
          {
            id: "AwsSolutions-EC23",
            reason: "ECS security group allows traffic from VPC CIDR for internal telemetry collector communication.",
          },
        ]
      );

      // ECS Task Execution Role managed policy suppression
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeTelemetryCollectorStack/ClaudeCodeTelemetryCollectorTaskExecutionRole/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM4",
            reason: "ECS Task Execution Role requires AmazonECSTaskExecutionRolePolicy for pulling container images and writing to CloudWatch Logs.",
            appliesTo: [
              "Policy::arn:<AWS::Partition>:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy",
            ],
          },
        ]
      );

      // ECS Task Role wildcard permissions suppression
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeTelemetryCollectorStack/ClaudeCodeTelemetryCollectorTaskRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Wildcard permission is required for CloudWatch Logs to write to all log streams within the log group dynamically created by the ADOT collector.",
            appliesTo: [
              "Resource::<ClaudeCodeEventsStackClaudeCodeEventsLogGroup1101683C.Arn>:*",
            ],
          },
        ]
      );

      // ECS Task Definition environment variables suppression
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeTelemetryCollectorStack/ClaudeCodeTelemetryCollectorTaskDefinition/Resource`,
        ],
        [
          {
            id: "AwsSolutions-ECS2",
            reason: "ADOT collector configuration requires environment variables for runtime configuration (ADOT_CONFIG_CONTENT, AWS_REGION, AMP_REMOTE_WRITE_ENDPOINT, CW_LOG_GROUP_NAME). These are non-sensitive configuration values.",
          },
        ]
      );

      // NLB access logs suppression
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeTelemetryCollectorStack/ClaudeCodeTelemetryCollectorNLB/Resource`,
        ],
        [
          {
            id: "AwsSolutions-ELB2",
            reason: "NLB access logs are not enabled for this internal telemetry collector endpoint. CloudWatch metrics and ECS task logs provide sufficient observability for this use case.",
          },
        ]
      );

      // Grafana Role wildcard permissions suppression
      NagSuppressions.addResourceSuppressionsByPath(
        this,
        [
          `/${this.stackName}/ClaudeCodeTelemetryNestedStack/ClaudeCodeTelemetryStack/ClaudeCodeTelemetryDashboardNestedStack/ClaudeCodeTelemetryDashboardStack/ClaudeCodeTelemetryDashboardGrafanaRole/DefaultPolicy/Resource`,
        ],
        [
          {
            id: "AwsSolutions-IAM5",
            reason: "Grafana role requires wildcard permissions for Athena and Glue operations to query telemetry data across workgroups and data catalogs. S3 bucket wildcard access is needed for reading Athena query results and telemetry event data. athena:ListDataCatalogs and athena:ListDatabases require Resource::* as they are account-level operations that do not support resource-level permissions.",
            appliesTo: [
              "Resource::*",
              "Resource::arn:aws:athena:ap-northeast-2:541801281318:workgroup/*",
              "Resource::arn:aws:athena:ap-northeast-2:541801281318:datacatalog/*",
              "Resource::arn:aws:glue:ap-northeast-2:541801281318:table/claude_code_telemetry/*",
              "Resource::arn:aws:s3:::aws-athena-query-results-541801281318-ap-northeast-2/*",
              "Resource::<ClaudeCodeEventsStackClaudeCodeEventsBucketF1E48346.Arn>/*",
            ],
          },
        ]
      );


    }
  }
}
