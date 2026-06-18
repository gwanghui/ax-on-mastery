# AX-on-Mastery Source Code Deep Dive

이 문서는 기존 요약 문서가 아니라, `ax-on-mastery` 구현체를 소스 코드 흐름 기준으로 재구성한 딥다이브 문서다. 범위는 CDK/인프라, AppSync/GraphQL, Lambda resolver, Python SDK, RAG Batch, LangChain adapter, AgentCore 배포/호출, Guardrails, Bifrost, React UI, 외부 SDK, Terraform, 테스트 코드까지 포함한다.

## 0. 검사 범위와 읽는 방법

### 0.1 검사한 소스 트리

주요 구현 소스는 다음 트리에 분산되어 있다.

| 영역 | 경로 | 역할 |
|---|---|---|
| CDK app entry | `bin/` | CDK 앱 시작, config 로딩, stack 생성 |
| CDK constructs | `lib/` | AWS 리소스 구성, IAM, 네트워크, Step Functions, API wiring |
| Lambda runtime | `src/lambda/` | AppSync resolver, model handler, AgentCore handler, Guardrails, shared SDK |
| Batch runtime | `src/batch-jobs/` | RAG 파일 import, 웹 크롤링, RSS 처리 |
| Frontend | `src/frontend/react-app/` | React/Cloudscape UI, Amplify GraphQL/WebSocket 호출 |
| Python/LC SDK | `packages/` | `pycaesar`, `langchain-caesar` 외부 클라이언트 |
| Terraform | `infrastructure/terraform/` | CDK 핵심 리소스의 Terraform 변환본 |
| Tests | `tests/` | CDK, RAG, guardrails, model interface, AgentCore, security 검증 |

파일 인벤토리 기준으로 `lib`, `src`, `packages`, `cli`, `bin`, `infrastructure/terraform`, `tests` 아래 약 900개 이상의 파일이 있으며, 이 중 TypeScript/TSX/Python/Terraform/GraphQL/JavaScript 구현 파일이 대부분이다. 본문은 모든 파일을 나열하는 방식이 아니라, 실제 런타임 흐름을 만드는 파일을 기준으로 각 계층을 추적한다.

### 0.2 가장 중요한 읽기 순서

1. `bin/ax-on-mastery.ts`에서 stack이 시작된다.
2. `lib/ax-on-mastery-stack.ts`가 전체 리소스를 조립한다.
3. `lib/chatbot-api/*`가 GraphQL/AppSync/SNS/SQS realtime 백본을 만든다.
4. `src/lambda/chatbot-api/functions/*`가 API resolver와 `sendQuery`를 처리한다.
5. `src/lambda/model-interfaces/*`가 LangChain/Agent/Multimodal 모델 호출을 수행한다.
6. `src/lambda/python-sdk/python/genai_core/*`가 RAG, search, embeddings, storage 공통 런타임이다.
7. `src/batch-jobs/*`가 RAG import와 crawling을 비동기로 수행한다.
8. `src/frontend/react-app/*`가 사용자의 채팅/RAG/Agent 조작을 GraphQL 계약으로 변환한다.

## 1. 전체 실행 모델

AX-on-Mastery는 "프론트엔드가 모델을 직접 호출하는 앱"이 아니다. 중심은 AppSync GraphQL, SNS message bus, SQS worker, Python SDK, Batch/Step Functions의 조합이다.

### 1.1 채팅 실행 경로

```text
React UI or pycaesar
  -> AppSync Mutation sendQuery
  -> send-query-lambda-resolver
  -> SNS MessagesTopic, message body direction=IN
  -> SNS subscription filter by modelInterface
  -> SQS ingestion queue
  -> LangChain / Bedrock Agent / Idefics handler
  -> model or AgentCore runtime
  -> genai_core.utils.websocket.send_to_client
  -> SNS MessagesTopic, message body direction=OUT
  -> outbound SQS
  -> outgoing-message-appsync Lambda
  -> AppSync Mutation publishResponse, IAM auth
  -> AppSync Subscription receiveMessages(sessionId)
  -> React/SDK token merge and final response rendering
```

핵심 포인트:

- `sendQuery`는 모델 호출 Lambda가 아니다. 요청을 검증하고 SNS에 발행한다.
- 모델 인터페이스는 SNS body filter로 선택된다. `modelInterface=langchain`, `modelInterface=agent`, `modelInterface=multimodal`이 라우팅 기준이다.
- 응답은 다시 SNS로 발행되고, outgoing handler가 AppSync `publishResponse` mutation을 호출해 subscription으로 relay한다.
- streaming token ordering은 서버에서 `sequenceNumber`를 붙이고, UI/SDK에서 정렬 및 dedup한다.

### 1.2 RAG ingest 경로

```text
React UI / AppSync resolver
  -> routes.documents.create_pending_document / add_text_document / add_website / add_rss_feed
  -> genai_core.documents.create_document
  -> DocumentsTable + WorkspacesTable 갱신
  -> S3 upload/processing bucket
  -> file import Step Functions or website crawling Step Functions
  -> AWS Batch job
  -> genai_core.chunks.parse_document
  -> genai_core.chunks.split_content
  -> genai_core.chunks.store_chunks
  -> S3 chunk archive + Aurora/OpenSearch/Kendra/Bedrock KB index
  -> document status processed/error
```

핵심 포인트:

- RAG workspace는 엔진 단위로 만들어진다. `aurora`, `opensearch`, `kendra`, `bedrock_kb`가 서로 다른 create/search/delete 경로를 가진다.
- 문서 import는 대부분 Step Functions + Batch로 비동기 처리된다.
- parsing/chunking은 registry 기반 strategy이다. workspace item의 `parsing_strategy`, `chunking_strategy`가 런타임 구현체를 선택한다.
- RAG-X는 기존 파서의 확장이 아니라 `ragx` parsing + `ragx` chunking + OpenSearch multimodal metadata search가 결합된 별도 실행 경로다.

### 1.3 Agent 배포 경로

```text
React Agent UI / AppSync agents router
  -> uploadAgent or deployAgentSource
  -> AgentArtifactsBucket agents/{user}/{agent}/source.zip
  -> EventBridge S3 Object Created suffix /source.zip
  -> Agent deployment Step Functions
  -> validate-agent-zip
  -> create-agent-infrastructure
  -> direct ZIP path or container path
  -> copy-to-us-west-2 / prepare-dockerfile / CodeBuild
  -> deploy-to-agentcore
  -> check-agentcore-status polling
  -> save-agent-metadata
  -> register-agent Gateway target
  -> notify deployment status
```

핵심 포인트:

- Agent deploy는 ap-northeast-2 bucket에서 시작하지만 AgentCore Runtime은 us-west-2 리소스와 강하게 연결되어 있다.
- deploy type에 따라 direct ZIP 배포와 container 배포가 Step Functions에서 분기된다.
- 배포 결과는 AgentsTable, CatalogTable, Gateway target, Runtime mapping에 반영된다.

### 1.4 Agent 호출 경로

```text
React ChatInputPanel selectedAgents
  -> sendQuery modelInterface="agent"
  -> SNS MessagesTopic
  -> BedrockAgentsInterface SQS
  -> bedrock-agent request handler
  -> bedrock_agents_core.handle_run
  -> AgentCore InvokeAgentRuntime
  -> SSE stream parsing
  -> THINKING_STEP / AGENT_TOOL_USE / LLM_NEW_TOKEN / FINAL_RESPONSE
  -> SNS OUT -> AppSync subscription
```

single-agent일 때는 선택한 runtime ARN으로 직접 호출하고, multi-agent일 때는 supervisor runtime ARN으로 라우팅한다.

## 2. CDK 조립 구조

### 2.1 App bootstrap

주요 파일:

- `bin/ax-on-mastery.ts`
- `lib/ax-on-mastery-stack.ts`
- `lib/shared/types.ts`

`bin/ax-on-mastery.ts`는 config를 읽어 `AxOnMasteryStack`을 생성하고 태그/CDK Nag aspect를 적용한다. 실제 설계의 중심은 `AxOnMasteryStack`이다.

`SystemConfig`는 단순 feature flag가 아니라 전체 리소스 topology를 결정한다. 주요 축은 다음과 같다.

| config 영역 | 영향 |
|---|---|
| `createCMKs`, `retainOnDelete`, `logRetention` | KMS, log group, table/bucket removal policy |
| `vpc`, `privateWebsite` | 신규 VPC/lookup, VPC endpoint 생성 범위 |
| `bedrock` | Bedrock model list, LangChain interface, Bedrock Agent interface, AgentCore 권한 |
| `rag.enabled`, `rag.engines.*` | Aurora/OpenSearch/Kendra/KB/Neo4j, Batch, Step Functions |
| `internalGuardrails` | Guardrails Docker Lambda 및 LangChain adapter guardrail 호출 |
| `agentDeployer` | Agent deploy nested stack, AgentCore Gateway, Agent token API |
| `aiGateway.bifrost` | Bifrost ECS/ALB gateway 및 LangChain gateway adapter lookup |
| `observability.claudeCodeTelemetry` | OTEL collector/AMP/Grafana telemetry nested stack |

### 2.2 `AxOnMasteryStack` composition 순서

`lib/ax-on-mastery-stack.ts`의 생성 순서는 의존성 때문에 중요하다.

1. `Shared`
   - VPC, KMS, VPC endpoints, WAF rules, config SSM, secrets, Lambda layers, shared asset bundler를 만든다.
2. `Authentication`
   - Cognito User Pool, User Pool Client, groups, optional federation custom resources를 만든다.
3. `Models`
   - 사용할 모델 목록과 SageMaker/Bedrock model interface metadata를 구성한다.
4. `RagEngines`, optional
   - RAG tables, buckets, Batch, Step Functions, Aurora/OpenSearch/Kendra/Neo4j를 만든다.
5. `Guardrails`, optional
   - ChatBotApi가 guardrails catalog Lambda를 invoke해야 하므로 ChatBotApi보다 먼저 생성된다.
6. `ChatBotApi`
   - GraphQL API, realtime SNS/SQS, DynamoDB/S3, resolver Lambda를 만든다.
7. `LangChainInterface`, conditional
   - LangChain model이 있거나 Bedrock이 enabled이면 생성된다.
   - `MessagesTopic`에서 `direction=IN` and `modelInterface=langchain` 메시지를 SQS로 받는다.
8. `BedrockAgentsInterface`, conditional
   - Bedrock enabled이면 생성된다.
   - `modelInterface=agent` 메시지를 SQS로 받는다.
9. `AgentStackWrapper`, conditional
   - Agent deployer가 enabled이면 nested Agent stack을 생성하고, API resolver에 Agent tables/bucket/SFN 권한과 env를 주입한다.
10. `IdeficsInterface`, conditional
    - multimodal Idefics 모델이 있을 때만 생성된다.
11. `UserInterface`
    - React app build/deploy, website bucket, CloudFront, `aws-exports.json`를 구성한다.
12. `Monitoring`
    - AppSync, Lambda, CloudFront, Cognito, DynamoDB, S3, SQS, Step Functions, Aurora/OpenSearch/Kendra 대시보드/알람을 구성한다.
13. `AgentCore`
    - OpenDART Bedrock Agent 관련 nested stack이다.
14. Optional stacks
    - SageMaker Notebook, SecurityAddons/AVP, Claude Code Telemetry, Bifrost.

### 2.3 shared 계층

주요 파일:

- `lib/shared/index.ts`
- `lib/shared/shared-asset-bundler.ts`
- `lib/layer/index.ts`

`Shared`는 모든 Lambda와 construct의 공통 substrate이다.

구현 흐름:

1. Powertools 공통 환경 변수 설정
   - `POWERTOOLS_SERVICE_NAME=chatbot`
   - X-Ray enable/disable은 `advancedMonitoring`에 따라 결정된다.
2. CMK 생성 여부 결정
   - `createCMKs=true`이면 data KMS와 queue KMS를 만든다.
   - false이면 AWS managed encryption 경로가 사용된다.
3. VPC 생성 또는 lookup
   - config에 `vpcId`가 없으면 public/private/isolated subnet을 가진 VPC를 생성한다.
   - FlowLog log group도 함께 생성된다.
4. VPC endpoints 생성
   - 기본: S3 gateway/interface, DynamoDB gateway, Secrets Manager, SageMaker Runtime.
   - `privateWebsite=true`이면 Cognito IDP, AppSync, Lambda, SNS, StepFunctions, SSM, KMS, Bedrock, Kendra, RDS, ECS, Batch, EC2 등 endpoint 범위가 확장된다.
5. WAF rules
   - `rateLimitPerIP` 기준으로 WAF rule list를 만들어 AppSync/CloudFront 계층에서 재사용한다.
6. SSM config parameter
   - 전체 config JSON을 SSM Parameter에 저장하고 Lambda가 읽을 수 있게 한다.
7. Secrets
   - X-Origin verification secret, API keys secret을 생성한다.
8. Layers
   - Powertools layer와 common/Python SDK layer가 resolver/model/batch 함수에 공유된다.

### 2.4 Authentication 계층

주요 파일:

- `lib/authentication/index.ts`
- `lib/authentication/lambda/*`

구현 흐름:

1. Cognito User Pool 생성
   - self sign-up disabled.
   - email sign-in, email auto verify.
   - MFA off.
2. 기본 그룹 생성
   - `admin`
   - `workspace_manager`
   - `developer`
   - `user`
3. User Pool Client 생성
   - secret 없음.
   - admin password, user password, SRP auth flow 허용.
4. Optional federation
   - OIDC/SAML provider를 만들고 custom resource Lambda가 UserPoolClient OAuth 설정을 업데이트한다.
   - OIDC secret은 CDK construct 직접 주입이 어려워 Lambda custom update path가 있다.
5. Post-auth role mapping
   - custom claim `custom:chatbot_role`을 group과 매핑하는 Lambda가 존재한다.

### 2.5 UserInterface 계층

주요 파일:

- `lib/user-interface/index.ts`
- `lib/user-interface/public-website.ts`
- `lib/user-interface/private-website.ts`
- `src/frontend/react-app/*`

구현 흐름:

1. Website bucket/log bucket 생성.
2. public/private website 모드에 따라 CloudFront/S3 접근 모델을 선택.
3. AppSync endpoint, Cognito pool/client, bucket, region 등 runtime config를 `aws-exports.json` 형태로 React app에 제공.
4. React build asset을 S3/CloudFront에 배포.
5. Chat file bucket CORS를 설정해 browser upload를 허용.
6. branding/logo upload는 ChatBotApi 생성 후 resolver Lambda에 S3 `branding/*` write와 CloudFront invalidation 권한을 추가한다.

주의 포인트:

- CDK construct가 참조하는 React app path와 실제 `src/frontend/react-app` source-of-truth가 동기화되어야 한다. repo에 `rsync-src.sh`, `configure-source-symlinks.sh`가 있는 이유도 이 계층의 path 동기화와 관련된다.

## 3. ChatBot API와 Realtime 백본

### 3.1 ChatBotApi construct

주요 파일:

- `lib/chatbot-api/index.ts`
- `lib/chatbot-api/rest-api.ts`
- `lib/chatbot-api/websocket-api.ts`
- `lib/chatbot-api/appsync-ws.ts`
- `src/lambda/chatbot-api/schema/schema.graphql`

`ChatBotApi`는 세 가지를 동시에 만든다.

| 구성 | 리소스 | 역할 |
|---|---|---|
| Data | DynamoDB, S3 | sessions, applications, corporation, files, feedback |
| GraphQL API | AppSync | Query/Mutation/Subscription endpoint |
| Realtime bus | SNS + SQS + Lambda | sendQuery, outgoing publish, subscription fanout |

### 3.2 DynamoDB/S3 모델

주요 파일:

- `lib/chatbot-api/chatbot-dynamodb-tables/index.ts`
- `lib/chatbot-api/application-dynamodb-tables/index.ts`
- `lib/chatbot-api/chatbot-s3-buckets/index.ts`

테이블:

| 테이블 | Key | GSI | 역할 |
|---|---|---|---|
| SessionsTable | `SessionId`, `UserId` | `byUserId` | LangChain/Agent 대화 history |
| CorporationTable | `corp_code` | `byCorpName`, `byStockCode` | OpenDART/기업 정보 |
| ApplicationsTable | `Id` | 없음 | application-mode chatbot 설정 |

버킷:

| 버킷 | 역할 |
|---|---|
| files bucket | 채팅 session file upload, multimodal input |
| logs bucket | bucket access logs |
| user feedback bucket | 사용자 feedback 저장 |

files bucket은 transfer acceleration, versioning, CORS, lifecycle rule이 적용된다.

### 3.3 GraphQL schema와 resolver wiring

`src/lambda/chatbot-api/schema/schema.graphql`에는 대부분의 Query/Mutation/Subscription contract가 정의되어 있다. CDK 쪽 `lib/chatbot-api/rest-api.ts`는 schema file을 parse한 뒤 다음 방식으로 resolver를 만든다.

1. schema에서 `Query` 필드명 전체를 읽는다.
2. schema에서 `Mutation` 필드명 전체를 읽는다.
3. `sendQuery`, `publishResponse`는 realtime 전용이므로 제외한다.
4. 나머지 필드는 모두 `GraphQLApiHandler` Lambda alias `Prod`에 연결한다.

즉 API runtime은 "필드마다 Lambda 하나"가 아니라, Python `AppSyncResolver` 하나가 router를 include하는 구조다.

### 3.4 Main AppSync resolver Lambda

주요 파일:

- `lib/chatbot-api/rest-api.ts`
- `src/lambda/chatbot-api/functions/api-handler/index.py`
- `src/lambda/chatbot-api/functions/api-handler/routes/*.py`

CDK 구성:

1. `GraphQLApiHandler` Python Lambda 생성.
2. timeout 10분, memory 1024, VPC private subnet, Powertools/common layer 사용.
3. RAG/Agent/Guardrails/Branding/Bedrock/Kendra/OpenSearch/Aurora 관련 env를 모두 주입.
4. Lambda version과 alias `Prod` 생성.
5. API resolver data source는 function이 아니라 alias를 사용한다.
6. 필요한 권한을 한 함수에 집중 부여한다.

핵심 env:

| Env | 사용처 |
|---|---|
| `CONFIG_PARAMETER_NAME` | 전체 SystemConfig 조회 |
| `MODELS_PARAMETER_NAME` | model metadata 조회 |
| `SESSIONS_TABLE_NAME` | session resolver/history |
| `APPLICATIONS_TABLE_NAME` | application CRUD |
| `WORKSPACES_TABLE_NAME`, `DOCUMENTS_TABLE_NAME` | RAG workspace/document |
| `FILE_IMPORT_WORKFLOW_ARN` | file/text import 시작 |
| `WEBSITE_CRAWLING_WORKFLOW_ARN` | website crawling 시작 |
| `OPEN_SEARCH_COLLECTION_ENDPOINT` | OpenSearch vector query/index |
| `DEFAULT_KENDRA_*` | Kendra workspace/document 처리 |
| `GUARDRAILS_FUNCTION_NAME`, `GUARDRAILS_FUNCTION_ALIAS` | internal guardrail catalog/apply |
| `AGENTS_TABLE_NAME`, `TEAM_CONFIG_SSM` | Agent management |

Python handler:

```text
handler(event)
  -> log fieldName/arguments/identity
  -> app.resolve(event, context)
  -> route module resolver executes
  -> ValidationError/CommonError/generic error mapping
```

`index.py`에서 include되는 router:

| Router | 역할 |
|---|---|
| `health` | health check |
| `rag` | RAG engine 목록 |
| `embeddings`, `cross_encoders` | embedding/cross encoder model 목록 및 계산 |
| `models` | chat model 목록 |
| `workspaces` | RAG workspace CRUD |
| `sessions` | chat session 조회/삭제/file URL |
| `semantic_search` | workspace 검색 API |
| `documents` | document upload/add/list/delete/RSS |
| `kendra`, `bedrock_kb` | external/default retrieval 대상 목록 |
| `user_feedback` | feedback 저장 |
| `roles` | Cognito group/role 목록 |
| `applications` | application-mode chatbot CRUD |
| `chunks` | parsing/chunking strategy catalog |
| `agents` | Agent deployer/team/catalog/subscription/token API |
| `branding` | logo upload/config |
| `guardrails` | internal guardrail catalog/apply |

### 3.5 `sendQuery` realtime resolver

주요 파일:

- `lib/chatbot-api/appsync-ws.ts`
- `src/lambda/chatbot-api/functions/resolvers/send-query-lambda-resolver/index.py`

CDK 구성:

1. Python Lambda `lambda-resolver` 생성.
2. env로 `SNS_TOPIC_ARN`, `APPLICATIONS_TABLE_NAME`, Bedrock agent 설정을 주입.
3. alias `Prod` 생성.
4. AppSync `Mutation.sendQuery`를 이 alias에 연결.

런타임 흐름:

```text
sendQuery AppSync event
  -> Cognito claims에서 user roles 획득
  -> event.arguments.data JSON parse
  -> applicationId가 있으면 ApplicationsTable 조회
  -> application roles와 user roles 검증
  -> application model/workspace/modalities/system prompts를 request에 병합
  -> applicationId가 없으면 admin/workspace_manager/user/developer 권한 검증
  -> Pydantic InputValidation
  -> SNS publish to MessagesTopic
```

application mode에서 resolver가 하는 일:

- UI request에는 model/provider/workspace 전체가 없어도 된다.
- application item의 `Model`, `Workspace`, modality flags, model kwargs, system prompts를 server-side로 주입한다.
- downstream LangChain handler는 application adapter lookup도 시도한다.

주의 포인트:

- application role list에 `workspace_namager` 오타가 있다. 바로 아래 일반 role check에는 `workspace_manager`가 있으므로 전체 권한이 완전히 깨지지는 않지만, application role append 의도와 실제 값이 어긋난다.
- `SAFE_STR_REGEX`가 한글 범위를 허용하므로 user text가 아니라 metadata/short field에 대한 validation이다. 실제 prompt text는 `MAX_STR_INPUT_LENGTH` 1,000,000 기준이다.

### 3.6 SNS/SQS routing

주요 파일:

- `lib/ax-on-mastery-stack.ts`
- `lib/chatbot-api/websocket-api.ts`
- `lib/model-interfaces/langchain/index.ts`
- `lib/model-interfaces/bedrock-agents/index.ts`
- `lib/model-interfaces/idefics/index.ts`

라우팅 규칙:

| Message body | Destination |
|---|---|
| `direction=IN`, `modelInterface=langchain` | LangChainInterface ingestion queue |
| `modelInterface=agent` | BedrockAgentsInterface ingestion queue |
| `direction=IN`, `modelInterface=multimodal` | IdeficsInterface ingestion queue |
| `direction=OUT` | outbound queue for AppSync publish |

SNS filter는 message attributes가 아니라 message body filter를 사용한다. 따라서 producer가 발행하는 JSON schema가 라우팅의 일부다.

### 3.7 Outgoing AppSync relay

주요 파일:

- `lib/chatbot-api/appsync-ws.ts`
- `src/lambda/chatbot-api/functions/outgoing-message-appsync/index.ts`
- `lib/chatbot-api/functions/resolvers/publish-response-resolver.js`
- `lib/chatbot-api/functions/resolvers/subscribe-resolver.js`

CDK 구성:

1. Node.js 22 Lambda `outgoing-message-handler` 생성.
2. outbound SQS를 event source로 연결, batch size 1.
3. env로 `GRAPHQL_ENDPOINT`, `COGNITO_USER_POOL_ID` 주입.
4. `publishResponse` resolver는 AppSync JS runtime + none data source.
5. `receiveMessages(sessionId)` subscription resolver도 none data source.

런타임 흐름:

```text
SQS record
  -> body JSON parse
  -> SNS envelope Message parse
  -> final_response이면 userGroups 기준 metadata stripping 시도
  -> GraphQL mutation publishResponse(data, sessionId, userId) 생성
  -> AppSync IAM signed call
  -> receiveMessages subscription으로 fanout
```

주의 포인트:

- `final_response` metadata 제거 코드가 `delete item.Message.metadata`를 수행하지만 `item.Message`는 JSON string이다. 실제 metadata 제거 의도는 `req.data.metadata` 또는 string 재직렬화 쪽이어야 한다. 현재 구현은 효과가 없을 가능성이 높다.
- SQS batch size는 1이지만 handler는 records를 `sequenceNumber` 기준 정렬하는 방어 로직을 갖고 있다.

## 4. API router 구현 상세

### 4.1 Workspaces router

주요 파일:

- `src/lambda/chatbot-api/functions/api-handler/routes/workspaces.py`
- `src/lambda/python-sdk/python/genai_core/workspaces.py`

GraphQL operations:

- `listWorkspaces`
- `getWorkspace`
- `deleteWorkspace`
- `createAuroraWorkspace`
- `createOpenSearchWorkspace`
- `createKendraWorkspace`
- `createBedrockKBWorkspace`
- `createWorkspaceAgenticRag`
- `deleteWorkspaceAgenticRag`

공통 흐름:

```text
GraphQL input
  -> Pydantic model validation
  -> config/model catalog lookup
  -> engine-specific validation
  -> genai_core.workspaces.create_workspace_*
  -> DynamoDB workspace item written
  -> optional Step Functions create workflow started
  -> snake_case DynamoDB item converted to GraphQL camelCase response
```

Aurora workspace:

1. embedding model provider/name/dimensions validation.
2. cross encoder optional validation.
3. languages 1-3개 제한.
4. metric은 `inner`, `cosine`, `l2` 중 하나.
5. chunking은 recursive 중심.
6. `genai_core.workspaces.create_workspace_aurora` 호출.
7. workspace item status는 `submitted`.
8. `CREATE_AURORA_WORKSPACE_WORKFLOW_ARN` Step Functions 실행.

OpenSearch workspace:

1. parsing/chunking strategy와 parameter list를 받는다.
2. vector search parameter를 받는다.
3. `advancedRag`, `hybridSearch`, `extractMetadata`, `useCustomLoaders`를 workspace item에 저장한다.
4. camelCase parameter key는 SDK에서 snake_case로 변환되어 DynamoDB item에 저장된다.
5. `CREATE_OPEN_SEARCH_WORKSPACE_WORKFLOW_ARN` 실행.

Kendra workspace:

1. Kendra index 존재 여부를 확인한다.
2. external Kendra이면 `useAllData`를 true로 강제한다.
3. workspace item을 만들고 Kendra create workflow를 시작한다.

Bedrock KB workspace:

1. Bedrock Knowledge Base id를 검증한다.
2. workspace item을 `ready` 상태로 만든다.
3. 별도 create workflow 없이 existing KB retrieval wrapper를 사용한다.

Agentic RAG workspace:

1. 기존 workspace에 agentic RAG 기능을 붙인다.
2. Agent catalog table을 scan/query하여 workspaceId 기준 catalog 정보를 enrichment한다.
3. 삭제 시 catalog/team/subscription 영향까지 고려한다.

변환 레이어:

- `_convert_workspace`는 DynamoDB snake_case 필드를 GraphQL schema가 기대하는 camelCase로 바꾼다.
- chunking/parsing strategy parameter names를 lazy load하여 response에 넣는다.
- RAG-X 관련 `ragxUseGpu`, vector/search settings, agentic fields도 여기서 맞춰진다.

### 4.2 Documents router

주요 파일:

- `src/lambda/chatbot-api/functions/api-handler/routes/documents.py`
- `src/lambda/python-sdk/python/genai_core/documents.py`

GraphQL operations:

- `createPendingDocument`
- `getFileUploadURL`
- `listDocuments`
- `deleteDocument`
- `getDocument`
- `getRSSPosts`
- `enableDocumentSubscription`
- `addTextDocument`
- `addQnADocument`
- `addWebsite`
- `addRSSFeed`
- `updateRSSFeed`
- `getPresignedImageUrl`
- `getProcessingFileUrl`

문서 등록 공통 흐름:

```text
route input validation
  -> genai_core.documents.create_document
  -> workspace existence check
  -> unique path document이면 existing doc 조회
  -> DocumentsTable put/update
  -> WorkspacesTable documents/size/vectors counter 갱신
  -> processing bucket에 content 저장
  -> engine/type별 processing branch
```

document type별 처리:

| Type | 처리 |
|---|---|
| `file` | pending doc 생성 후 user/browser S3 upload, S3 event/Step Functions 처리 |
| `text` | content를 processing bucket에 저장하고 `FILE_IMPORT_WORKFLOW_ARN` 실행 |
| `qna` | Batch 없이 `genai_core.chunks.store_chunks` 직접 호출 후 processed |
| `website` | crawler state JSON을 processing bucket에 저장하고 `WEBSITE_CRAWLING_WORKFLOW_ARN` 실행 |
| `rssfeed` | status enabled로 설정하고 RSS ingestor Lambda async invoke |
| Kendra text | content와 metadata를 Kendra S3 data source bucket에 복사 후 processed |

중요한 key convention:

- Processing content: `{workspace_id}/{document_id}/content.txt`
- Complement content: `{workspace_id}/{document_id}/content_complement.txt`
- Chunks: `{workspace_id}/{document_id}/chunks/{chunk_id}.txt`
- RAG-X structured chunks: `{workspace_id}/{document_id}/chunks/{chunk_id}.json`
- Website crawler state: `{workspace_id}/{document_id}/crawler/{crawler_job_id}/{iteration}.json`

보안 검증:

- website/RSS 입력은 IP 주소와 내부 hostname을 거부한다.
- 파일 확장자는 workspace/session input 용도별 허용 목록이 다르다.
- presigned URL 발급은 GraphQL resolver가 Cognito identity를 기준으로 통제한다.

### 4.3 Agents router

주요 파일:

- `src/lambda/chatbot-api/functions/api-handler/routes/agents.py`
- `src/lambda/chatbot-api/functions/api-handler/services/team_manager.py`
- `lib/agent-stack/*`

GraphQL operations 범위:

- Agent CRUD: `listAgents`, `getAgent`, `getAgentDeploymentStatus`, `uploadAgent`, `updateAgent`, `listAgentVersions`, `deleteAgent`
- Source IDE: `saveAgentSource`, `getAgentSource`, `deployAgentSource`
- Teams: `createAgentTeam`, `listAgentTeams`, `getAgentTeam`, `deleteAgentTeam`, `updateAgentTeamPrompt`, `updateAgentTeamMembers`, `invokeAgentTeam`
- Catalog: `registerAgentCard`, `getAgentCard`, `listAgentCards`, `searchAgents`, `updateAgentCard`, `deleteAgentCard`
- Subscriptions: `subscribeToAgent`, `approveSubscription`, `rejectSubscription`, `revokeSubscription`, `grantSubscription`, list APIs
- Access/token: `getAgentAccessInfo`, `getAgentTokenEndpoints`, `listMyActiveTokens`

`uploadAgent` 흐름:

```text
GraphQL uploadAgent
  -> Cognito user id/groups 확인
  -> agentName regex 검증: [a-zA-Z][a-zA-Z0-9_]{0,47}
  -> AgentsTable byUserIdAndAgentName 조회
  -> 신규면 agent id 생성, 기존이면 version 증가
  -> S3 key agents/{user_id}/{agent_id}/source.zip
  -> regional presigned POST 생성
  -> AgentsTable status=CREATING/metadata upsert
  -> client가 S3 upload
  -> EventBridge가 deploy SFN 시작
```

`deployAgentSource` 흐름:

```text
saved source files in S3 agent-sources/{user}/{agent}
  -> in-memory zip 생성
  -> agents/{user}/{agent}/source.zip 업로드
  -> EventBridge deploy trigger
  -> AgentsTable status 갱신
```

`deleteAgent` 흐름:

1. system agent 삭제 방지.
2. owner/admin 권한 확인.
3. team이 runtime ARN을 참조하고 있으면 삭제 차단.
4. cleanup Lambda invoke.
5. catalog entry cleanup.

TeamManager 흐름:

1. `TEAM_CONFIG_SSM`에서 teams/catalog/subscriptions/asset/role/token endpoint 설정을 읽고 캐시한다.
2. team 생성 시 team proxy Lambda를 동적으로 만들 수 있다.
3. AgentCore Gateway를 team별로 생성하고 agent별 Gateway target을 등록한다.
4. IAM propagation 때문에 AccessDenied retry가 들어 있다.
5. team invoke는 supervisor/proxy/gateway 설정을 기반으로 AgentCore runtime 호출 경로를 만든다.

### 4.4 Applications, sessions, branding, guardrails routers

Applications:

- application-mode chatbot의 model, workspace, allowed modalities, roles, system prompts, generation parameters를 저장한다.
- `sendQuery` application path는 이 설정을 server-side로 병합한다.

Sessions:

- SessionsTable의 LangChain message history 조회/삭제.
- session file upload/get signed URL 지원.
- multimodal input file은 Bedrock adapter에서 `private/{user_id}/{key}`로 읽는다.

Branding:

- custom logo upload URL 또는 직접 upload 처리.
- website bucket `branding/*` prefix와 CloudFront invalidation을 사용한다.
- bucket/distribution id는 env 4KB 제한 때문에 SSM `/axonmastery/branding/config`로 분리된다.

Guardrails router:

- Guardrails Lambda를 invoke해 internal policy/strategy catalog를 가져온다.
- 특정 policy apply를 UI/API에서 호출할 수 있다.
- LangChain adapter의 runtime guardrail 호출과 catalog 조회는 같은 Guardrails Lambda를 공유하지만 event shape가 다르다.

## 5. RAG 구현 상세

### 5.1 RAG CDK 리소스

주요 파일:

- `lib/rag-engines/index.ts`
- `lib/rag-engines/rag-dynamodb-tables/index.ts`
- `lib/rag-engines/data-import/index.ts`
- `lib/rag-engines/data-import/file-import-workflow.ts`
- `lib/rag-engines/workspaces/*`
- `lib/rag-engines/aurora-pgvector/*`
- `lib/rag-engines/opensearch-vector/*`
- `lib/rag-engines/kendra-retrieval/*`

`RagEngines` 생성 순서:

1. `RagDynamoDBTables`
   - WorkspacesTable: PK `workspace_id`, SK `object_type`, GSI `byObjectType`.
   - DocumentsTable: PK `workspace_id`, SK `document_id`, GSIs `byCompoundKey`, `byStatus`.
2. `SageMakerRagModels`
   - embedding/cross encoder model endpoint.
3. Optional engine constructs
   - Aurora PGVector.
   - OpenSearch Serverless vector collection.
   - Optional OpenSearch serverful.
   - Kendra retrieval.
   - Neo4j GraphRAG.
4. `DataImport`
   - upload/processing buckets.
   - ingestion queue/DLQ.
   - FileImportBatchJob, FileImportWorkflow.
   - WebCrawlerBatchJob, WebsiteCrawlingWorkflow.
   - RSS subscription/ingestor.
   - upload handler Lambda.
5. `Workspaces`
   - workspace create/delete workflows and document delete workflow.

### 5.2 Workspace lifecycle

주요 파일:

- `src/lambda/python-sdk/python/genai_core/workspaces.py`

공통 데이터:

| Field | 의미 |
|---|---|
| `workspace_id` | UUID |
| `object_type` | 항상 `workspace` |
| `engine` | `aurora`, `opensearch`, `kendra`, `bedrock_kb` |
| `status` | `submitted`, `ready`, `error`, etc. |
| `embeddings_model_provider/name/dimensions` | vector embedding 모델 |
| `cross_encoder_model_provider/name` | optional rerank 모델 |
| `languages` | language-aware search |
| `chunking_strategy`, `parsing_strategy` | import runtime strategy |
| `hybrid_search` | vector + keyword search |
| `advanced_rag` | query expansion/parallel retrieval |
| `extract_metadata` | chunk metadata extraction/search |
| `documents`, `vectors`, `size_in_bytes` | counters |

Aurora/OpenSearch create는 embedding model을 조회하고 `generate_embeddings(["test"], Task.STORE)`로 실제 호출 가능성을 검증한 뒤 DynamoDB item을 쓴다. 그 다음 engine-specific create Step Functions를 시작한다.

Bedrock KB workspace는 외부 managed KB를 참조하므로 별도 index create 없이 `ready` item을 만든다.

Delete workspace는 status가 ready/error여야 하며, delete workflow를 시작한다.

### 5.3 Document lifecycle

주요 파일:

- `src/lambda/python-sdk/python/genai_core/documents.py`

`create_document`의 핵심 책임:

1. workspace 존재 확인.
2. `file`, `website`, `rssfeed`는 path unique document로 취급.
3. 기존 unique path document가 있으면 같은 `document_id`를 재사용하고 status/vectors/size를 초기화.
4. 신규 문서면 UUID 생성 후 DocumentsTable put.
5. WorkspacesTable의 `size_in_bytes`, `documents`, `vectors` counters를 update.
6. content/complement를 processing bucket에 저장.
7. engine과 document type에 따라 downstream processing 실행.

status 전이:

```text
submitted
  -> processing
  -> processed

submitted
  -> processing
  -> error

rssfeed:
submitted -> enabled
```

delete 조건:

- `processed`, `error`, `enabled` 상태만 삭제 가능.
- 삭제는 직접 삭제가 아니라 `DELETE_DOCUMENT_WORKFLOW_ARN` Step Functions로 위임한다.

### 5.4 File import Step Functions와 Batch

주요 파일:

- `lib/rag-engines/data-import/file-import-workflow.ts`
- `src/batch-jobs/file-import-batch-job/file_import_job_main.py`

State machine 개념 흐름:

```text
Set document status processing
  -> Choice parsing_strategy == ragx and ragx_use_gpu
      -> GPU RAG-X Batch job, USE_GPU=true, MINERU_DEVICE_MODE=cuda
      -> CPU RAG-X Batch job
      -> default Fargate Batch job
  -> Set document status processed
  -> failure path sets error
```

Batch job runtime:

```text
main()
  -> check_gpu_availability()
  -> load workspace
  -> load document
  -> parse_result = genai_core.chunks.parse_document(workspace, bucket, key)
  -> content_to_save = str(parse_result)
  -> save content to processing bucket if needed
  -> genai_core.chunks.save_intermediate_documents(...)
  -> chunks = genai_core.chunks.split_content(workspace, document, parse_result)
  -> genai_core.chunks.store_chunks(...)
  -> if error: set document status error and exit 1
  -> if skip_ingestion_pipeline: set processed directly
  -> save processing time safely
```

Batch job은 파서/청커 구현을 직접 알지 않는다. workspace item이 strategy를 결정하고 `genai_core.chunks`가 registry를 통해 dispatch한다.

### 5.5 Parsing strategy

주요 파일:

- `src/lambda/python-sdk/python/genai_core/chunks.py`
- `src/lambda/python-sdk/python/genai_core/parsing/parsing_strategies/registry.py`
- `src/lambda/python-sdk/python/genai_core/parsing/parsing_strategies/base.py`
- `src/lambda/python-sdk/python/genai_core/parsing/parsing_strategies/default_parsing_strategy.py`
- `src/lambda/python-sdk/python/genai_core/parsing/parsing_strategies/custom_pdf_parsing_strategy.py`
- `src/lambda/python-sdk/python/genai_core/parsing/parsing_strategies/ragx_parsing_strategy.py`

Dispatcher:

```text
parse_document(workspace, bucket, key)
  -> strategy_name = workspace.parsing_strategy or "default"
  -> backward compatibility: use_custom_loaders && default => custom_pdf
  -> ParsingStrategyRegistry.get_strategy(strategy_name)
  -> strategy_cls.parse_document(bucket, key, workspace=workspace)
```

전략:

| Strategy | 역할 |
|---|---|
| `default` | 일반 문서 loader |
| `custom_pdf` | custom PDF loader, 기존 `use_custom_loaders` 호환 |
| `ragx` | MinerU/Docling/RAG-X 기반 multimodal parse, raw content list와 중간 산출물 저장 |

RAG-X parser는 단순 text string이 아니라 `RagXParseResult` 계열 결과를 반환할 수 있다. Batch job은 `str(parse_result)`를 content archive로 저장하고, chunker는 원본 구조를 활용한다.

### 5.6 Chunking strategy

주요 파일:

- `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies/registry.py`
- `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies/base.py`
- `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies/recursive_chunking_strategy.py`
- `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies/semantic_chunking_strategy.py`
- `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies/hierarchical_chunking_strategy.py`
- `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies/ragx_chunking_strategy.py`

Dispatcher:

```text
split_content(workspace, document, content)
  -> strategy_name = workspace.chunking_strategy
  -> strategy_cls = ChunkingStrategyRegistry.get_strategy(strategy_name)
  -> params = strategy_cls.get_parameters_spec() names from workspace
  -> params.workspace = workspace
  -> params.document = document
  -> strategy_cls.split_text(content=content, **params)
  -> optional augment_chunk if use_custom_loaders && AUGMENT_CHUNKS
```

전략:

| Strategy | 구현 특징 |
|---|---|
| `recursive` | LangChain RecursiveCharacterTextSplitter, chunk size/overlap |
| `semantic` | Semantic chunker + Bedrock Titan embeddings, long chunk split 방어 |
| `hierarchical` | parent/child chunk 생성, OpenSearch parent-child metadata 저장 |
| `ragx` | raw content list 기반 text/image/table chunk 생성, multimodal summary, image upload, structured chunk 저장 |

### 5.7 Chunk storage

주요 파일:

- `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies/base.py`
- `src/lambda/python-sdk/python/genai_core/aurora/chunks.py`
- `src/lambda/python-sdk/python/genai_core/opensearch/chunks.py`

기본 `ChunkingStrategy.store_chunks` 흐름:

```text
StoreContext.from_workspace_and_document
  -> embedding model lookup
  -> parsing_strategy == ragx이면 embed_summary true
  -> extract_metadata이면 ChunkMetadataExtractor 실행
  -> chunk embeddings 생성
  -> complement embeddings 생성(optional)
  -> chunk ids 생성
  -> chunks를 processing S3에 저장
  -> engine == aurora이면 add_chunks_aurora
  -> engine == opensearch이면 add_chunks_open_search
  -> document/workspace vector counters 갱신
```

OpenSearch 저장은 string chunk와 structured `Chunk` object를 모두 지원한다. structured chunk는 다음 정보를 포함할 수 있다.

- `content`
- `metadata`
- `content_type`: text/image/table
- `content_embeddings`
- `content_complement_embeddings`
- `summary_embeddings`
- `parent_chunk_id`
- page/section/item index metadata
- multimodal raw/reference data

Aurora 저장은 pgvector 테이블에 content/content_complement/metadata/embedding을 저장한다. hierarchical/RAG-X 고급 구조는 OpenSearch 경로가 중심이다.

### 5.8 Semantic search

주요 파일:

- `src/lambda/python-sdk/python/genai_core/semantic_search.py`
- `src/lambda/python-sdk/python/genai_core/opensearch/query.py`
- `src/lambda/python-sdk/python/genai_core/aurora/query.py`
- `src/lambda/python-sdk/python/genai_core/kendra/*`
- `src/lambda/python-sdk/python/genai_core/bedrock_kb/*`

공통 dispatcher:

```text
semantic_search(workspace_id, query, limit, full_response, use_semantic_search)
  -> load workspace
  -> require workspace.status == ready
  -> engine dispatch
      aurora -> query_workspace_aurora
      opensearch -> query_workspace_open_search
      kendra -> query_workspace_kendra
      bedrock_kb -> query_workspace_bedrock_kb
```

OpenSearch query flow:

1. query embedding 생성.
2. `parsing_strategy == ragx`이면 text chunks와 image/table chunks를 content type별로 분리 vector search.
3. 일반 workspace는 통합 vector search.
4. `hybrid_search=true`이면 keyword query도 실행.
5. vector/keyword 결과를 chunk_id 기준 병합.
6. hybrid는 RRF로 score 합산.
7. cross encoder가 있으면 passages rerank.
8. full response이면 vector/keyword raw items도 반환.
9. short response이면 threshold/limit/보충 로직으로 결과 구성.

Aurora query flow:

1. query embedding 생성.
2. Comprehend로 query language를 감지.
3. metric에 따라 pgvector operator 선택:
   - cosine: `<=>`
   - l2: `<->`
   - inner: `<#>`
4. hybrid search이면 Postgres full-text query 실행.
5. chunk_id 기준 dedup.
6. optional cross encoder rerank.

### 5.9 Embeddings

주요 파일:

- `src/lambda/python-sdk/python/genai_core/embeddings.py`

구현 포인트:

- provider별로 OpenAI, Bedrock, SageMaker embedding 호출을 추상화한다.
- 모델 token limit을 고려해 긴 input을 chunking한다.
- batch 단위로 호출한 뒤 원래 input item 기준으로 average embedding을 재구성한다.
- Amazon Bedrock Titan 계열은 normalize option이 있다.
- Cohere embed 모델은 `Task.STORE`/`Task.RETRIEVE`에 따라 input type이 달라진다.

## 6. Model Interface 구현

### 6.1 LangChainInterface CDK

주요 파일:

- `lib/model-interfaces/langchain/index.ts`
- `src/lambda/model-interfaces/langchain/functions/request-handler/index.py`

CDK 구성:

1. ingestion SQS + DLQ 생성.
2. Python request handler Lambda 생성.
3. timeout 15분, memory 2048, VPC, SG, Powertools/common layers.
4. alias `Prod`와 optional provisioned concurrency 생성.
5. SQS event source batch size 1.
6. env로 sessions/corporation/application table, files bucket, RAG env, API keys secret, config parameter, messages topic, guardrails, Bifrost lookup 값을 주입.
7. RAG stores, Bedrock, SageMaker, OpenSearch, Aurora, Kendra, KB, S3, SNS 권한 부여.

### 6.2 LangChain request handler

주요 파일:

- `src/lambda/model-interfaces/langchain/functions/request-handler/index.py`

런타임 흐름:

```text
Lambda handler
  -> load API keys secret into env
  -> Powertools BatchProcessor over SQS records
  -> SNS envelope parse
  -> detail.action dispatch
      RUN -> handle_run
      HEARTBEAT -> handle_heartbeat
  -> on failure send FINAL_RESPONSE-like user friendly error
```

`handle_run` 흐름:

1. userId, userGroups, data 추출.
2. provider/modelName/mode/text/workspace/session/files/modelKwargs 추출.
3. workspaceId가 있으면 workspace item을 읽고 `advanced_rag` 여부 확인.
4. applicationId/applicationName이 있으면 `application.{applicationName}` adapter lookup을 먼저 시도.
5. adapter가 없으면 `{provider}.{model_id}` adapter lookup.
6. adapter에 streaming callback을 바인딩한다.
7. provider가 `gateway`이면 model id를 `gateway.{provider}.{model}` 형식으로 전달한다.
8. adapter instance 생성.
9. `adapter.run(...)`.
10. 최종 response를 `send_to_client`로 SNS OUT 발행.

streaming token:

- `on_llm_new_token`이 global `sequence_number`를 증가시키며 `LLM_NEW_TOKEN` message를 발행한다.
- token value가 list block이면 text만 이어붙인다.
- adapter가 guardrail 때문에 streaming을 disable하면 token callback은 무시된다.

### 6.3 ModelAdapter base

주요 파일:

- `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py`

생성자 흐름:

```text
ModelAdapter.__init__
  -> session_id/user_id/mode/model_kwargs 저장
  -> Bedrock guardrail 여부에 따라 disable_streaming 계산
  -> LLMStartHandler 생성
  -> callback method binding
  -> DynamoDBChatMessageHistory 생성
  -> provider-specific get_llm()
```

Guardrails:

| 종류 | 구현 |
|---|---|
| Bedrock native guardrails | `bedrock.apply_guardrail` 직접 호출 |
| Internal guardrails | Guardrails Lambda alias invoke, fail-open |

Internal guardrails는 Lambda invoke 실패 시 원 흐름을 계속 진행한다. validation failed면 final response content를 차단/대체하고, validated output이 원문과 다르면 masking된 text를 반환한다.

### 6.4 RAG chain 생성

`create_retrieval_chain_with_options` 흐름:

```text
WorkspaceRetriever 생성
  -> create_history_aware_retriever(llm_without_streaming)
  -> advanced_rag?
      yes:
        QueryExpander 실행
        expanded queries + chat_history 포맷
        ThreadPoolExecutor로 병렬 retrieve
        flatten_and_dedup_docs
        SearchResultCollector에 저장
      no:
        history_aware_retriever 단일 경로
  -> workspace.parsing_strategy == ragx?
      yes: format_docs_for_ragx_context custom QA chain
      no: create_stuff_documents_chain
  -> create_retrieval_chain
```

advanced RAG는 notebook 실습 코드 수준이 아니라 production handler에 들어간 실제 구현이다. 확장 질의 개수, query expansion model, parallel worker, retry, progress status token이 포함되어 있다.

RAG-X formatting:

- text chunk는 primary context로 묶는다.
- image/table chunk는 AI-generated summary/reference material로 분리한다.
- table raw body는 길이 제한 후 포함한다.
- image base64는 metadata에 존재할 수 있으나 prompt에는 요약 중심으로 들어간다.

### 6.5 `run_with_chain_v2`와 최종 response

주요 흐름:

1. workspace가 있으면 RAG chain 생성.
2. workspace가 없으면 general conversation prompt + llm chain.
3. Bedrock Converse/gateway 계열은 v2 chain path를 사용한다.
4. image/document/video input은 adapter별 `add_files_to_message_history`가 처리한다.
5. RAG 응답이면 retriever/collector에서 documents metadata를 모아 response metadata에 포함한다.
6. admin/workspace_manager에게는 더 많은 metadata가 노출된다.
7. token usage metadata를 수집한다.
8. Bedrock/internal output guardrails를 적용한다.
9. DynamoDB chat history를 갱신한다.

### 6.6 Bedrock adapter

주요 파일:

- `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/bedrock/base.py`

구현 포인트:

- Bedrock Converse API의 content block 구조에 맞춰 image/document/video를 message history에 임시 HumanMessage로 넣는다.
- 파일은 `CHATBOT_FILES_BUCKET_NAME/private/{user_id}/{key}`에서 읽는다.
- image format은 jpeg/png만 허용.
- document format은 pdf/csv/doc/docx/xls/xlsx/html/txt/md.
- video는 mp4.
- Claude 4.x 계열은 temperature와 top_p를 동시에 줄 수 없어 단일 sampling param으로 조정한다.
- `ChatBedrockConverse`를 반환하며 callbacks에 `LLMStartHandler`를 연결한다.

### 6.7 Gateway/Bifrost adapter

주요 파일:

- `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/adapter.py`
- `lib/ai-gateway/bifrost/index.ts`

Gateway adapter 흐름:

1. model id는 `gateway.{provider}.{model_name}` 형식이어야 한다.
2. provider는 `bedrock`, `openai` handler를 지원한다.
3. Gateway URL/API key lookup 순서:
   - env `BIFROST_GATEWAY_URL`, `BIFROST_API_KEY`
   - SSM `/axonmastery/bifrost/gateway-url`
   - Secrets Manager `API_KEYS_SECRETS_ARN` 안의 `BIFROST_API_KEY`
4. `GatewayClient`와 provider handler를 만들고 `GatewayLLM`으로 LangChain LLM 인터페이스를 구현한다.
5. Gateway adapter는 Bedrock native guardrail을 적용하지 않는다. guardrail은 Bifrost gateway나 internal guardrail 경로에서 다룬다.

Bifrost CDK 흐름:

1. default config JSON secret 생성.
2. ECS cluster, Fargate task/service, ALB, target group/listener 생성.
3. Lambda SG/NAT EIP/allowed CIDR를 ALB SG inbound에 반영.
4. task role에 Bedrock access를 부여한다.
5. gateway URL을 SSM `/axonmastery/bifrost/gateway-url`에 저장한다.

### 6.8 BedrockAgentsInterface

주요 파일:

- `lib/model-interfaces/bedrock-agents/index.ts`
- `src/lambda/model-interfaces/bedrock-agent/functions/request-handler/index.py`
- `src/lambda/model-interfaces/bedrock-agent/functions/request-handler/bedrock_agents_core.py`

CDK 구성:

1. ingestion SQS + DLQ.
2. Python request handler Lambda.
3. sessions table, files bucket, messages topic env.
4. optional supervisor runtime ARN은 AgentStack 생성 후 env로 추가된다.
5. AgentCore invoke/list 권한 부여.

Runtime:

```text
SQS record
  -> detail.action RUN/HEARTBEAT
  -> handle_run
  -> immediate THINKING_STEP "received"
  -> agentRuntimeArns 추출
  -> 단일 agent이면 해당 ARN
  -> 다중 agent이면 supervisorRuntimeArn 또는 env SUPERVISOR_RUNTIME_ARN
  -> ARN regex 검증
  -> recent conversation history 로드
  -> AgentCore InvokeAgentRuntime payload 구성
  -> SSE stream parse
  -> token/thinking/tool/final events send_to_client
  -> session history 저장
```

성능 최적화:

- module import 시점에 `bedrock-agentcore` client를 pre-initialize한다.
- Provisioned Concurrency init phase에서 heavy client 생성 비용을 당겨오기 위한 구조다.

### 6.9 IdeficsInterface

주요 파일:

- `lib/model-interfaces/idefics/index.ts`
- `src/lambda/model-interfaces/idefics/*`

Idefics는 multimodal model interface가 별도로 필요한 경우에만 생성된다. SQS ingestion, request handler Lambda, private API Gateway file serving path를 포함한다. `ModelInterface.MultiModal`과 모델명에 `idefics`가 포함되는 조건으로 stack에 연결된다.

## 7. Agent Platform 구현

### 7.1 AgentStack 리소스

주요 파일:

- `lib/agent-stack/agent-stack.ts`
- `lib/agent-stack/index.ts`
- `lib/agent-stack/gateway-construct.ts`
- `lib/agent-stack/proxy-lambda-construct.ts`
- `lib/agent-stack/agent-registration-construct.ts`
- `lib/agent-stack/agent-token-construct.ts`

핵심 리소스:

| 리소스 | 역할 |
|---|---|
| AgentsTable | agent metadata, status, owner, runtime ARN |
| RuntimeMappingTable | gateway/proxy runtime mapping |
| AgentArtifactsBucket | user uploaded source.zip, same-region deploy trigger |
| us-west-2 source bucket | AgentCore build/deploy source |
| us-west-2 ECR repository | container deploy image |
| Agent deployment state machine | validation/build/deploy/register orchestration |
| Proxy Lambda | Gateway target으로 호출되어 실제 runtime/external agent 호출 |
| AgentCore Gateway | MCP Gateway, semantic tool search |
| Registration Lambda | deployed agent를 Gateway target으로 등록 |
| AgentTeamsTable | team definition, TTL/GSI |
| AgentCatalogTable | marketplace/catalog entry |
| AgentSubscriptionsTable | catalog subscription/access request |
| AgentToken API | OAuth-like token issue/revoke/JWKS |

AgentsTable GSIs:

- `byUserId`
- `byAgentName`
- `byUserIdAndAgentName`

Catalog GSIs:

- owner 기준.
- status 기준.
- deployment type 기준.

### 7.2 Deployment state machine

주요 파일:

- `lib/agent-stack/index.ts`
- `src/lambda/agent-deployer/functions/*`

State machine 상세 흐름:

| Step | Lambda/State | 역할 |
|---|---|---|
| 1 | `ValidateAgentZipTask` | ZIP size, Python files, syntax, requirements, entrypoint 구조 검증 |
| 2 | `CreateInfrastructure` | IAM role/ECR/OpenSearch access policy 등 agent별 infra 준비 |
| 3 | `CheckDeploymentType` | `deploymentType == container`이면 container path, 아니면 direct path |
| 4a | `PrepareDockerfileTask` | container deploy용 Dockerfile/.dockerignore 생성 |
| 4b | `CopyToUsWest2Task` | direct deploy source를 us-west-2 bucket으로 복사 |
| 5 | `BuildAgentPackageTask` | CodeBuild direct/container project 시작 또는 상태 조회 |
| 6 | `IsBuildComplete` | `SUCCEEDED`면 deploy, `IN_PROGRESS`면 wait 후 재확인, 실패면 NotifyFailure |
| 7 | `DeployToAgentCoreTask` | AgentCore Runtime create/update |
| 8 | `CheckDeploymentStatus` | runtime status polling |
| 9 | `IsDeploymentComplete` | `READY`/`ACTIVE`면 metadata 저장, failed statuses면 NotifyFailure |
| 10 | `SaveMetadata` | AgentsTable와 CatalogTable metadata 저장 |
| 11 | `RegisterAgent` | Gateway target 등록 |
| 12 | `NotifySuccess` | status/notification publish |

모든 주요 단계에는 catch가 붙어 `NotifyFailure`로 이동한다.

EventBridge trigger:

- source: S3 Object Created
- bucket: AgentArtifactsBucket
- key suffix: `/source.zip`
- target: deployment state machine
- input: `$.detail`

### 7.3 Agent deploy Lambda 역할

주요 파일:

- `src/lambda/agent-deployer/functions/validate-agent-zip/index.py`
- `src/lambda/agent-deployer/functions/create-agent-infrastructure/index.py`
- `src/lambda/agent-deployer/functions/copy-to-us-west-2/index.py`
- `src/lambda/agent-deployer/functions/prepare-dockerfile/index.py`
- `src/lambda/agent-deployer/functions/build-agent-package/index.py`
- `src/lambda/agent-deployer/functions/deploy-to-agentcore/index.py`
- `src/lambda/agent-deployer/functions/check-agentcore-status/index.py`
- `src/lambda/agent-deployer/functions/save-agent-metadata/index.py`
- `src/lambda/agent-deployer/functions/register-agent/index.py`
- `src/lambda/agent-deployer/functions/notify-deployment-status/index.py`
- `src/lambda/agent-deployer/functions/cleanup-agent-resources/index.py`

구현 책임:

| Function | 세부 책임 |
|---|---|
| validate-agent-zip | S3 download, zip size, Python file scan, requirements check, AST syntax validation, entrypoint detection |
| create-agent-infrastructure | safe ECR/repo/role name 생성, IAM role 생성, OpenSearch access policy 업데이트 |
| copy-to-us-west-2 | cross-region S3 copy |
| prepare-dockerfile | module path 계산, entrypoint/requirements 확인, Dockerfile/dockerignore 생성 |
| build-agent-package | CodeBuild start/status |
| deploy-to-agentcore | AgentCore Runtime create/update, retry, AgentsTable status update |
| check-agentcore-status | runtime status 조회 |
| save-agent-metadata | runtime metadata 저장, catalog 등록 |
| register-agent | AgentCore Gateway target 등록, metric emit |
| notify-deployment-status | AgentsTable status update, SNS notification |
| cleanup-agent-resources | gateway target/runtime mapping/IAM/S3/AgentCore/ECR/DDB cleanup |

### 7.4 Proxy Lambda

주요 파일:

- `src/lambda/agent-deployer/functions/proxy-lambda/index.py`

Proxy Lambda는 Gateway target 뒤에서 실제 AgentCore runtime이나 external agent를 호출하는 안전장치다.

처리 흐름:

1. payload size 검사.
2. chain depth 검사.
3. prompt PII scan.
4. tool별 rate limit.
5. circuit breaker 검사.
6. tool name으로 agent/runtime/external endpoint resolve.
7. AgentCore payload 구성.
8. InvokeAgentRuntime 또는 external endpoint 호출.
9. SSE stream parse.
10. response truncation.
11. success/failure 기록.

### 7.5 Agent token subsystem

주요 파일:

- `lib/agent-stack/agent-token-construct.ts`
- `src/lambda/agent-deployer/functions/token-issuer/index.py`
- `src/lambda/agent-deployer/functions/token-revoke/index.py`
- `src/lambda/agent-deployer/functions/token-jwks/index.py`

구성:

- KMS asymmetric key: `ECC_NIST_P256`
- JWT signing algorithm: ES256
- Denylist table: `jti` TTL
- API Gateway endpoints:
  - `/oauth/token`
  - `/oauth/revoke`
  - `/.well-known/jwks.json`
- Cognito authorizer:
  - token/revoke는 Cognito 인증.
  - JWKS는 public.

Token issue flow:

```text
POST /oauth/token
  -> Cognito user id 추출
  -> form body parse
  -> active subscription 조회
  -> KMS Sign ES256
  -> JWT build
  -> issued jti 기록
  -> access token 반환
```

Revoke flow:

```text
POST /oauth/revoke
  -> JWT decode
  -> user context 검증
  -> jti denylist 기록
```

JWKS flow:

```text
GET /.well-known/jwks.json
  -> KMS public key load
  -> JWK 변환
  -> key set 반환
```

### 7.6 Source path 동기화 주의

CDK 일부 construct는 `lib/agent-stack/functions/...` 경로를 asset source로 참조하고, 실제 runtime 구현 inventory는 `src/lambda/agent-deployer/functions/...`에 존재한다. repo의 symlink/rsync 스크립트가 이 간극을 메우는 구조로 보인다. 운영/리팩터링 시 다음을 확인해야 한다.

- CDK asset build 시 `lib/agent-stack/functions/*`가 최신 `src/lambda/agent-deployer/functions/*`와 동기화되는가.
- CI/CD에서 `configure-source-symlinks.sh` 또는 `rsync-src.sh`가 실행되는가.
- Lambda code path가 오래된 복사본을 배포하지 않는가.

## 8. Guardrails, Security, Observability, Bifrost

### 8.1 Internal Guardrails

주요 파일:

- `lib/guardrails/index.ts`
- `src/lambda/guardrails/functions/index.py`
- `src/lambda/python-sdk/python/genai_core/guardrails/*`

CDK 흐름:

1. `lib/guardrails/.build` 임시 디렉토리 생성.
2. shared layer의 `genai_core`와 guardrails functions를 build dir로 복사.
3. Docker image asset 생성.
4. DockerImageFunction Lambda 생성.
5. alias `prod` 생성.
6. optional provisioned concurrency 적용.
7. Bedrock invoke/apply guardrail, config/secret read, ECR pull 권한 부여.

Runtime 흐름:

```text
module import
  -> _initialize_builtin_guardrail()
  -> guardrail_policies.yaml load
  -> PolicyChainBuilder build
  -> GuardrailStrategyRegistry.get_strategy("builtin")
  -> cached guardrail instance

lambda_handler(event)
  -> if event.op: catalog/apply operation dispatch
  -> else: load API keys secret into env
  -> validate text/context/source/metadata
  -> async_validate
  -> return ValidationOutput-derived body
```

지원 op:

- `list_internal_guardrail_policies`
- `list_internal_guardrail_strategies`
- `apply_internal_guardrail_policy`

설계 포인트:

- Provisioned Concurrency init phase에서 policy chain preload를 노린다.
- catalog 조회는 secret loading 비용 없이 조기 return한다.
- LangChain adapter에서 호출할 때는 fail-open으로 설계되어 있다.

### 8.2 Security Addons / AVP

주요 파일:

- `lib/security-addons/index.ts`
- `lib/security-addons/avp/index.ts`

SecurityAddons는 Verified Permissions stack wrapper다. AVP PolicyStore에는 OpenDARTAgent 관련 schema와 admin read policy가 들어간다. 현재는 `securityAddons.enabled`일 때만 nested stack으로 생성된다.

### 8.3 Monitoring

주요 파일:

- `lib/monitoring/index.ts`
- `lib/observability/claude-code-telemetry/*`

Monitoring은 다음 리소스를 받아 dashboard/alarm/log widgets를 구성한다.

- AppSync API and resolver log groups
- LLM request handler log groups
- CloudFront distribution
- Cognito UserPool/client
- DynamoDB tables
- SQS/DLQ
- S3 buckets
- Aurora/OpenSearch/Kendra
- RAG processing Lambdas
- RAG import/workspace Step Functions

`advancedMonitoring=true`이면 X-Ray tracing과 더 많은 metrics/log widgets가 활성화된다.

Claude Code Telemetry stack은 OTEL collector, AMP/Grafana endpoint, ECS/Fargate/NLB 계층을 만든다. core product runtime과는 분리된 observability subsystem이다.

### 8.4 Bifrost AI Gateway

주요 파일:

- `lib/ai-gateway/bifrost/index.ts`
- `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/*`

Bifrost는 LangChain provider adapter가 직접 호출할 수 있는 gateway layer다.

구성:

1. config secret `bifrost/config`.
2. ECS cluster/Fargate service.
3. ALB + target group + listener.
4. ALB SG inbound:
   - VPC internal CIDR
   - configured CIDRs
   - Lambda SG
   - NAT EIPs
5. task role Bedrock access.
6. endpoint를 SSM `/axonmastery/bifrost/gateway-url`에 저장.

LangChain `GatewayAdapter`는 이 SSM parameter를 런타임 lookup할 수 있다.

## 9. Frontend 구현

### 9.1 React app 구조

주요 경로:

- `src/frontend/react-app/src/App.tsx`
- `src/frontend/react-app/src/common/*`
- `src/frontend/react-app/src/components/chatbot/*`
- `src/frontend/react-app/src/pages/*`
- `src/frontend/react-app/src/graphql/*`
- `src/frontend/react-app/src/API.ts`

주요 계층:

| 계층 | 역할 |
|---|---|
| `common/api-client` | GraphQL operation client wrapper |
| `components/chatbot` | chat UI, input panel, config, file dialog, token merge |
| `pages/rag` | workspace/document/search/admin flows |
| `pages/agents` | agent upload/detail/team/catalog/token flows |
| `graphql` | Amplify generated queries/mutations/subscriptions |
| `API.ts` | Amplify codegen type |

### 9.2 ApiClient

주요 파일:

- `src/frontend/react-app/src/common/api-client/api-client.ts`

`ApiClient`는 lazy client registry다.

제공 client:

- health
- ragEngines
- embeddings
- crossEncoders
- models
- agents
- workspaces
- sessions
- semanticSearch
- documents
- kendra
- userFeedback
- bedrockKB
- roles
- applications
- chunks
- agentTeams
- agentCatalog
- agentToken

프론트엔드는 raw Amplify call을 직접 흩뿌리지 않고 domain client를 통해 GraphQL operation을 호출한다. 단, realtime chat의 `sendQuery`/`receiveMessages`는 `ChatInputPanel`에서 직접 `generateClient().graphql`로 호출한다.

### 9.3 Chat subscription lifecycle

주요 파일:

- `src/frontend/react-app/src/components/chatbot/chat.tsx`
- `src/frontend/react-app/src/components/chatbot/chat-input-panel.tsx`
- `src/frontend/react-app/src/components/chatbot/utils.ts`

`ChatInputPanel` subscription 흐름:

```text
component mount or session id change
  -> client.graphql(receiveMessages, sessionId, authMode=userPool).subscribe
  -> readyState CONNECTING -> OPEN
  -> subscription ready 후 heartbeat sendQuery 발행
  -> incoming message
      HEARTBEAT -> ignore
      LLM_NEW_TOKEN -> updateMessageHistoryRef token merge
      THINKING_STEP -> thinkingSteps append
      AGENT_TOOL_USE -> toolUseSteps append
      FINAL_RESPONSE/ERROR -> running false
  -> unmount/session change 시 unsubscribe
```

subscription을 먼저 열고 heartbeat/sendQuery를 보내는 이유는 token이 subscription open 전에 발행되는 race를 줄이기 위해서다. `pycaesar` SDK도 같은 전략을 쓴다.

### 9.4 Chat send flow

일반 model flow:

```text
handleSendMessage
  -> selected model/provider parse
  -> selected workspace id 추출
  -> request = {
       action: Run,
       modelInterface: selectedModelMetadata.interface,
       data: {
         mode,
         text,
         images/documents/videos,
         modelName/provider,
         sessionId,
         workspaceId,
         useSemanticSearch,
         applyGuardrailsIfConfigured,
         expandContextIfSupported,
         expandContextMaxChars,
         contextDocumentLimit,
         modelKwargs
       }
     }
  -> local history에 Human + empty AI placeholder append
  -> sendQuery mutation
```

application flow:

```text
applicationId exists
  -> request.modelInterface = "langchain"
  -> data에는 mode/text/files/sessionId만 포함
  -> top-level applicationId 포함
  -> send-query resolver가 model/workspace/system prompts를 server-side로 병합
```

agent flow:

```text
selectedAgents.length > 0
  -> modelInterface = "agent"
  -> data.agentRuntimeArns = selected agent ARNs
  -> optional selected model/provider/modelKwargs/specialist model
  -> workspaceId/sessionId/text 포함
  -> sendQuery
```

### 9.5 Message merge logic

주요 파일:

- `src/frontend/react-app/src/components/chatbot/utils.ts`

`updateMessageHistoryRef` 핵심:

1. sessionId가 다르면 무시.
2. 마지막 메시지가 AI placeholder이면 그 메시지를 업데이트한다.
3. token은 `sequenceNumber`로 정렬한다.
4. 같은 sequenceNumber는 dedup한다.
5. last runId 기준으로 token을 필터링한다.
6. `FINAL_RESPONSE`가 오면 `isFinalized=true`.
7. finalized 이후 들어온 `LLM_NEW_TOKEN`은 무시한다.
8. `THINKING_STEP`은 최대 50개까지만 유지한다.
9. `AGENT_TOOL_USE`는 tool/status/resultStatus/timestamp로 기록한다.

이 로직 덕분에 SQS/SNS/AppSync 경로에서 token 순서가 흔들려도 UI 표시 순서가 안정화된다.

### 9.6 RAG UI flows

RAG 페이지는 API router와 거의 1:1로 연결된다.

주요 흐름:

- workspace list/detail/create/delete
- Aurora/OpenSearch/Kendra/Bedrock KB create forms
- parsing strategy/chunking strategy parameter selector
- vector search parameter form
- document upload/pending/upload URL
- add text/QnA/website/RSS
- document list/delete/status
- semantic search test
- Agentic RAG enable/disable panel

UI는 `chunks` client를 통해 parsing/chunking strategy catalog를 받아 동적으로 form control을 만들 수 있다. 따라서 strategy 구현을 추가하면 GraphQL catalog와 UI selector가 연결되는 구조다.

### 9.7 Agent UI flows

Agent 페이지는 Agent router와 연결된다.

주요 흐름:

- agent management table.
- upload modal.
- agent detail/status/version list.
- source IDE save/deploy.
- team create/detail/member/prompt update.
- catalog register/search/list/update.
- subscription approve/reject/revoke/grant.
- access info/token endpoints/tokens.

Agent chat selection은 일반 model selection과 병행되며, selectedAgents가 있으면 `modelInterface="agent"`로 강제된다.

## 10. External SDK와 패키지

### 10.1 pycaesar

주요 파일:

- `packages/pycaesar/src/pycaesar/client.py`
- `packages/pycaesar/src/pycaesar/chat.py`
- `packages/pycaesar/src/pycaesar/websocket.py`
- `packages/pycaesar/src/pycaesar/graphql.py`
- `packages/pycaesar/src/pycaesar/auth.py`
- `packages/pycaesar/src/pycaesar/rag.py`
- `packages/pycaesar/src/pycaesar/models.py`

`CaesarClient`는 세 가지 config path를 지원한다.

1. UI의 `aws-exports.json`.
2. 직접 endpoint/user pool 입력.
3. CloudFormation stack lookup.

Chat flow:

```text
client.chat(...)
  -> ChatRequest 생성
  -> session_id 없으면 UUID 생성
  -> AppSyncWebSocket 생성
  -> subscribe(sessionId, on_subscribed=send_query)
  -> start_ack 이후 sendQuery mutation
  -> llm_new_token은 sequenceNumber map에 저장
  -> final_response 수신
  -> ordered token fallback + final content 반환
```

`chat_stream`은 같은 흐름을 사용하되 token iterator를 반환하고, final metadata는 stream 종료 후 `stream.metadata`로 접근한다.

WebSocket protocol:

1. AppSync realtime endpoint에 `graphql-ws` subprotocol로 연결.
2. query param `header`, `payload`는 base64 JSON.
3. `connection_init`.
4. `connection_ack` 대기.
5. `start` subscription message 전송.
6. `start_ack` 대기.
7. `on_subscribed` callback으로 mutation 전송.
8. `data` message의 `receiveMessages.data` JSON string parse.
9. `final_response` 또는 `error`면 iterator 종료.

### 10.2 langchain-caesar

주요 파일:

- `packages/langchain-caesar/src/langchain_caesar/chat_model.py`
- `packages/langchain-caesar/src/langchain_caesar/retriever.py`

`CaesarChatModel`:

- LangChain `BaseChatModel` 구현체.
- `_generate`는 `CaesarClient.chat` 호출.
- `_stream`은 `CaesarClient.chat_stream` token을 `ChatGenerationChunk`로 변환.
- system/human/ai message를 문자열 prompt로 조립한다.

`CaesarRetriever`:

- AX-on-Mastery semantic search API를 호출해 LangChain `Document` list로 변환한다.

이 패키지는 AX-on-Mastery 자체를 LangChain 앱의 backend provider로 재사용하기 위한 adapter다.

## 11. Terraform 구현

주요 경로:

- `infrastructure/terraform/main.tf`
- `infrastructure/terraform/modules/*`

Terraform은 CDK의 핵심 경로를 module로 재구성한다.

주요 module:

- shared
- authentication
- models
- rag_engines
- chatbot-api
- langchain_interface
- user_interface

현재 CDK 전체 기능과 완전 parity라고 보기 어렵다. Agent Deployer, Bifrost, Guardrails, Claude telemetry 같은 최신/확장 기능은 CDK 쪽이 더 풍부하다. Terraform 문서는 운영 선택지라기보다 CDK core subset 변환본으로 읽어야 한다.

## 12. 테스트 구조

주요 경로:

- `tests/cdk-app.test.ts`
- `tests/rag/*`
- `tests/batch-jobs/*`
- `tests/chatbot-api/*`
- `tests/model-interfaces/*`
- `tests/guardrails/*`
- `tests/agentcore/*`
- `tests/security/*`

테스트 관점:

| 테스트 영역 | 검증 의미 |
|---|---|
| CDK | stack synth/resource assertion |
| RAG | workspaces/documents/search/chunking behavior |
| Batch | file import/crawler/RAG-X 처리 함수 |
| Chatbot API | resolver validation/router behavior |
| Model interfaces | LangChain/Bedrock/gateway adapter behavior |
| Guardrails | policy/strategy validation |
| AgentCore | agent deploy/invoke helper behavior |
| Security | IAM/security validation |

교육용 repo 특성상 notebook/lab 과제 코드가 production runtime에도 일부 남아 있다. 예를 들어 OpenSearch query의 cross-encoder rerank에는 "심화 과제 실행 증적" 로그가 포함되어 있다. 테스트를 볼 때 workshop proof 로그와 운영 로직을 구분해야 한다.

## 13. 핵심 데이터 계약

### 13.1 SNS chat message

IN message shape:

```json
{
  "action": "run",
  "modelInterface": "langchain",
  "direction": "IN",
  "timestamp": "1710000000",
  "userId": "cognito-sub",
  "userGroups": ["user"],
  "systemPrompts": {
    "systemPrompt": "...",
    "systemPromptRag": "...",
    "condenseSystemPrompt": "..."
  },
  "data": {
    "mode": "chain",
    "text": "...",
    "modelName": "...",
    "provider": "bedrock",
    "sessionId": "...",
    "workspaceId": "...",
    "images": [],
    "documents": [],
    "videos": [],
    "modelKwargs": {
      "streaming": true,
      "maxTokens": 2000,
      "temperature": 0.7,
      "topP": 0.9
    }
  }
}
```

OUT token:

```json
{
  "type": "text",
  "action": "llm_new_token",
  "userId": "...",
  "timestamp": "...",
  "data": {
    "sessionId": "...",
    "token": {
      "runId": "...",
      "sequenceNumber": 1,
      "value": "..."
    }
  }
}
```

OUT final:

```json
{
  "type": "text",
  "action": "final_response",
  "userId": "...",
  "userGroups": ["user"],
  "timestamp": "...",
  "data": {
    "sessionId": "...",
    "type": "text",
    "content": "...",
    "metadata": {
      "documents": [],
      "usage": {}
    }
  }
}
```

### 13.2 RAG workspace item

대표 필드:

```json
{
  "workspace_id": "...",
  "object_type": "workspace",
  "format_version": 1,
  "name": "...",
  "engine": "opensearch",
  "status": "ready",
  "chunking_strategy": "recursive",
  "parsing_strategy": "default",
  "embeddings_model_provider": "bedrock",
  "embeddings_model_name": "...",
  "embeddings_model_dimensions": 1024,
  "cross_encoder_model_provider": null,
  "cross_encoder_model_name": null,
  "languages": ["ko"],
  "metric": "l2",
  "advanced_rag": false,
  "hybrid_search": true,
  "extract_metadata": false,
  "documents": 0,
  "vectors": 0,
  "size_in_bytes": 0
}
```

### 13.3 RAG document item

대표 필드:

```json
{
  "workspace_id": "...",
  "document_id": "...",
  "document_type": "file",
  "document_sub_type": null,
  "compound_sort_key": "file/path.pdf",
  "status": "processed",
  "title": "path.pdf",
  "path": "path.pdf",
  "size_in_bytes": 1000,
  "vectors": 25,
  "sub_documents": 0,
  "errors": [],
  "created_at": "...",
  "updated_at": "..."
}
```

### 13.4 Agent item

대표 필드:

```json
{
  "agentId": "...",
  "agentName": "...",
  "userId": "...",
  "status": "READY",
  "version": 1,
  "deploymentType": "direct",
  "sourceS3Bucket": "...",
  "sourceS3Key": "agents/{user}/{agent}/source.zip",
  "agentRuntimeArn": "arn:aws:bedrock-agentcore:us-west-2:...:runtime/...",
  "createdAt": "...",
  "updatedAt": "..."
}
```

## 14. 아키텍처적으로 중요한 구현 판단 포인트

### 14.1 Message bus와 backpressure

SNS/SQS를 둔 이유:

- AppSync resolver timeout과 모델 호출 latency를 분리한다.
- LangChain/Agent/Idefics worker를 interface별로 독립 scaling할 수 있다.
- DLQ와 partial batch failure 처리가 가능하다.
- streaming token과 final response를 같은 realtime backplane으로 보낼 수 있다.

주의점:

- token streaming은 message count가 많다. SQS/SNS/AppSync 비용과 throttling을 고려해야 한다.
- `sequence_number`가 Lambda execution environment global 변수라 warm container 내에서는 증가하지만, concurrent container 간 global ordering은 보장하지 않는다. UI는 session message 내 token sequence 기준으로 정렬하지만, runId/session 단위 ordering 설계는 계속 확인해야 한다.

### 14.2 AppSync resolver concentration

장점:

- GraphQL schema 필드 추가 시 CDK resolver wiring이 자동화되어 있다.
- Python router 구조로 API 개발 속도가 빠르다.
- env/permission 부여가 한 곳에 집중되어 feature 간 공유가 쉽다.

리스크:

- GraphQLApiHandler가 많은 권한을 갖는다.
- env var가 매우 많아 4KB 제한을 회피하기 위해 SSM으로 빼는 패턴이 이미 등장했다.
- cold start와 import time이 커질 수 있다.

### 14.3 RAG strategy registry

장점:

- UI catalog, API validation, Batch runtime이 같은 strategy metadata를 공유할 수 있다.
- parsing/chunking 추가 시 registry에 class를 추가하면 전체 경로가 확장된다.

리스크:

- workspace item에 저장된 parameter name과 strategy `get_parameters_spec()`가 어긋나면 runtime KeyError가 난다.
- custom loader backward compatibility가 `default -> custom_pdf`로 숨겨져 있어 신규 전략과 혼동될 수 있다.
- RAG-X 결과 타입은 string이 아니므로 downstream이 `str()`과 structured object를 모두 처리해야 한다.

### 14.4 RAG-X 설계 포인트

RAG-X는 다음 세 계층이 동시에 맞아야 한다.

1. CDK/Batch
   - CPU/GPU job 분기.
   - env `USE_GPU`, `MINERU_DEVICE_MODE`.
2. Parser/Chunker
   - `RagXParseResult`.
   - intermediate artifacts save.
   - image/table summary generation.
3. Search/Prompt
   - OpenSearch content_type 분리 검색.
   - WorkspaceRetriever metadata 변환.
   - RAG-X context formatter.

하나만 켜면 완성되는 기능이 아니라 workspace 설정, Batch image, OpenSearch mapping, prompt formatter가 결합된 기능이다.

### 14.5 AgentCore cross-region 설계

AgentCore Runtime/ECR/source bucket은 us-west-2 경로가 강하다. 반면 메인 stack은 ap-northeast-2 같은 region일 수 있다. 그래서 다음 리소스가 필요하다.

- same-region AgentArtifactsBucket
- us-west-2 source bucket custom resource
- us-west-2 ECR repository custom resource
- copy-to-us-west-2 Lambda
- IAM role/resource ARN region 분리

운영 시 region/partition/account ID가 IAM policy와 bucket naming에 미치는 영향을 봐야 한다.

### 14.6 Guardrails 위치

Guardrail은 세 위치에서 개입할 수 있다.

1. Bedrock native guardrail
   - Bedrock ApplyGuardrail 또는 Converse guardrail config.
2. Internal guardrail Lambda
   - input/output validation, policy chain.
3. Bifrost gateway policy
   - Gateway adapter는 Bedrock native guardrail을 adapter layer에서 꺼두고 gateway 설정을 우선한다.

중복 적용을 피하려면 config 기준을 명확히 해야 한다. 코드에도 "Bedrock guardrails와 internal guardrails 혼용 권장하지 않음"이라는 의도가 보인다.

### 14.7 Metadata exposure

RAG response metadata에는 documents, chunks, scores, source path 등이 들어갈 수 있다. 현재 outgoing handler에는 final response metadata를 non-admin에게 제거하려는 코드가 있으나 string object 처리 문제로 효과가 없을 가능성이 있다. 보안 요구가 있으면 이 부분은 우선 수정 대상이다.

### 14.8 Source synchronization

repo는 `src/lambda`에 runtime source가 있고 `lib/**/functions`를 CDK asset path로 쓰는 영역이 있다. symlink/rsync 기반 개발 환경에서는 다음이 중요하다.

- local source와 CDK asset source가 같은 파일을 바라보는가.
- build 전에 sync가 실행되는가.
- 테스트가 `src`를 보는지 `lib` asset copy를 보는지 명확한가.

## 15. 구현 플로우별 빠른 참조

### 15.1 Chat 일반 질문

1. UI: `src/frontend/react-app/src/components/chatbot/chat-input-panel.tsx`
2. Mutation: `sendQuery`
3. Resolver: `src/lambda/chatbot-api/functions/resolvers/send-query-lambda-resolver/index.py`
4. Bus: `lib/chatbot-api/websocket-api.ts`
5. Worker CDK: `lib/model-interfaces/langchain/index.ts`
6. Worker runtime: `src/lambda/model-interfaces/langchain/functions/request-handler/index.py`
7. Adapter: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/*`
8. Response publish: `genai_core.utils.websocket.send_to_client`
9. Outgoing relay: `src/lambda/chatbot-api/functions/outgoing-message-appsync/index.ts`
10. UI merge: `src/frontend/react-app/src/components/chatbot/utils.ts`

### 15.2 Chat with RAG

1. Same as general chat through LangChain handler.
2. `handle_run` loads workspace and checks `advanced_rag`.
3. `ModelAdapter.create_retrieval_chain_with_options`.
4. `WorkspaceRetriever._get_relevant_documents`.
5. `genai_core.semantic_search.semantic_search`.
6. Engine query: OpenSearch/Aurora/Kendra/Bedrock KB.
7. Documents converted to LangChain `Document`.
8. QA chain formats context.
9. final response metadata includes source documents.

### 15.3 RAG text document ingest

1. UI document form.
2. GraphQL `addTextDocument`.
3. `routes/documents.py`.
4. `genai_core.documents.create_document(document_type="text")`.
5. content stored to processing bucket.
6. `FILE_IMPORT_WORKFLOW_ARN` execution.
7. Batch `file_import_job_main.py`.
8. parser/chunker/store.
9. document status processed/error.

### 15.4 RAG file upload ingest

1. UI asks `createPendingDocument`.
2. DocumentsTable item submitted.
3. UI asks upload URL and uploads file to S3.
4. S3/SQS/Step Functions import pipeline starts.
5. Batch job reads original file.
6. parse/chunk/store.
7. status processed/error.

### 15.5 Website/RSS ingest

Website:

1. `addWebsite`.
2. internal hostname/IP validation.
3. crawler state JSON written.
4. website crawling Step Functions starts.
5. crawler creates sub-documents/pages.
6. each page content is chunked/stored.

RSS:

1. `addRSSFeed`.
2. document status enabled.
3. RSS ingestor invoked.
4. posts become `rsspost/{document_id}/{post_id}` compound sort key items.

### 15.6 Agent source deploy

1. UI source save/deploy or upload modal.
2. `routes/agents.py` creates/upload source zip.
3. S3 Object Created event.
4. Step Functions validation/build/deploy.
5. AgentCore Runtime ready.
6. metadata saved.
7. Gateway target registered.
8. Catalog entry updated.

### 15.7 Multi-agent chat

1. UI selectedAgents length > 1.
2. `sendQuery` data includes `agentRuntimeArns`.
3. SNS routes to BedrockAgentsInterface.
4. `bedrock_agents_core.handle_run` selects supervisor runtime ARN.
5. payload includes conversation history, session/user/model/workspace/application/agentRuntimeArns.
6. AgentCore stream parsed into thinking/tool/token/final events.
7. session history saved.

### 15.8 External SDK chat

1. `CaesarClient.chat`.
2. `AppSyncWebSocket.subscribe`.
3. Wait `start_ack`.
4. call `sendQuery`.
5. collect `llm_new_token`.
6. on `final_response`, return `ChatResponse`.

## 16. 우선 개선하거나 점검할 지점

1. `send-query-lambda-resolver`의 `workspace_namager` 오타.
2. outgoing handler의 final response metadata stripping 로직.
3. `sequence_number`가 process-global인 점과 concurrent Lambda 환경에서 token ordering 계약.
4. `GraphQLApiHandler`의 broad IAM 권한과 router 증가에 따른 blast radius.
5. SSM/env 4KB 제한 회피 패턴의 일관성.
6. `lib/**/functions`와 `src/lambda/**` asset source 동기화.
7. RAG strategy parameter name mismatch에 대한 배포 전 validation.
8. RAG-X CPU/GPU Batch image dependency drift.
9. Terraform과 CDK feature parity 문서화.
10. Guardrails fail-open 정책이 보안 요구와 맞는지 확인.

## 17. 최종 요약

AX-on-Mastery의 실제 소프트웨어 아키텍처는 다음 네 개의 런타임 백본으로 이해하는 것이 가장 정확하다.

1. GraphQL/AppSync API backbone
   - UI/SDK의 모든 제어 요청과 조회 요청을 받는다.
2. SNS/SQS realtime model backbone
   - 채팅 요청과 streaming 응답을 비동기로 라우팅한다.
3. RAG SDK/Batch backbone
   - workspace/document/search를 DynamoDB, S3, Batch, Step Functions, vector store로 실행한다.
4. AgentCore deployment/invocation backbone
   - user agent source를 배포하고 Gateway/Runtime/Token/Marketplace까지 관리한다.

이 네 흐름 위에 Guardrails, Bifrost, Monitoring, React UI, pycaesar SDK가 얹혀 있다. 따라서 구현을 수정하거나 확장할 때는 화면이나 GraphQL field 단위가 아니라, 위 backbone 중 어느 이벤트 경로와 상태 저장소를 건드리는지를 먼저 판단해야 한다.
