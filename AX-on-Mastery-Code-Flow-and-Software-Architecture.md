# AX-on-Mastery 코드 흐름 및 소프트웨어 아키텍처

작성일: 2026-06-13

이 문서는 `ax-on-mastery` 저장소의 코드와 모듈을 기준으로 시스템 흐름, 소프트웨어 아키텍처, 구현 확장 지점을 정리한 문서다. 기존의 강의/노트북/PDF 기반 정리 문서와 달리, 이 문서는 실제 런타임 코드와 CDK 인프라 구성의 책임 경계를 중심으로 작성했다.

더 상세한 소스 코드 단위 구현 플로우는 `AX-on-Mastery-Source-Code-Deep-Dive.md`에 별도 정리했다.

## 1. 읽은 범위

저장소는 TypeScript CDK, Python Lambda/Batch SDK, React 프런트엔드, 교육용 노트북/문서가 함께 들어 있는 모노레포 구조다. 코드 기준으로는 다음 영역을 중심으로 읽었다.

| 영역 | 대표 경로 | 역할 |
| --- | --- | --- |
| CDK 앱 진입점 | `bin/ax-on-mastery.ts` | 설정 로드, 메인 스택 생성, 태그/CDK Nag 적용 |
| 메인 스택 | `lib/ax-on-mastery-stack.ts` | 전체 construct 조립, 조건부 모듈 생성, SNS/SQS 라우팅 |
| 공통 인프라 | `lib/shared` | VPC, KMS, SSM config, Secrets, Lambda layer, WAF 공통 규칙 |
| 인증 | `lib/authentication` | Cognito User Pool, 그룹, federation, post-auth group mapping |
| API/실시간 | `lib/chatbot-api`, `src/lambda/chatbot-api` | AppSync GraphQL, Lambda resolver, SNS/SQS 기반 realtime response |
| 모델 인터페이스 | `lib/model-interfaces`, `src/lambda/model-interfaces` | LangChain, Bedrock Agent, Idefics/MultiModal 요청 처리 |
| RAG 엔진 | `lib/rag-engines`, `src/lambda/python-sdk/python/genai_core` | workspace/document lifecycle, parser/chunker, embedding/index/search |
| Batch ingestion | `src/batch-jobs` | 파일/웹 크롤링 Batch 작업 |
| Agent 플랫폼 | `lib/agent-stack`, `lib/agentcore` | AgentCore 배포, Gateway, Supervisor, 팀/카탈로그/구독/토큰 |
| Guardrails/Security | `lib/guardrails`, `src/lambda/guardrails`, `lib/security-addons` | 내부 가드레일, Bedrock guardrail 연계, AVP policy store |
| AI Gateway | `lib/ai-gateway/bifrost` | Bifrost 기반 LLM Gateway, ECS Fargate/ALB/Secrets/SSM |
| UI | `src/frontend/react-app`, `lib/user-interface` | React/Amplify UI, CloudFront/S3 배포, GraphQL client |
| 관측성 | `lib/monitoring`, `lib/observability` | CloudWatch dashboard/alarm, Claude Code telemetry |
| Terraform 전환 자산 | `infrastructure/terraform` | CDK construct 일부를 Terraform/Terragrunt 모듈로 재구성 |
| 외부 클라이언트 패키지 | `packages/pycaesar`, `packages/langchain-caesar` | AX-on-Mastery GraphQL/WebSocket API를 외부 Python/LangChain에서 사용 |

## 2. 한 줄 아키텍처 요약

AX-on-Mastery는 CDK가 배포하는 서버리스/관리형 GenAI 플랫폼이다. Cognito 인증을 받은 React UI가 AppSync GraphQL API를 호출하고, 채팅 요청은 SNS/SQS를 통해 모델 인터페이스 Lambda로 비동기 전달된다. RAG 데이터는 S3, Step Functions, Batch, Python SDK를 통해 파싱/청킹/임베딩/인덱싱되며, Agent 기능은 Bedrock AgentCore, Gateway, CodeBuild, S3/ECR, DynamoDB를 조합해 별도 배포 파이프라인으로 동작한다.

## 3. 저장소 구조

```text
.
├── bin/                         # CDK app entrypoint
├── lib/                         # CDK constructs
│   ├── shared/                  # VPC/KMS/Secrets/Layer/config
│   ├── authentication/          # Cognito
│   ├── chatbot-api/             # AppSync, resolvers, realtime SNS/SQS
│   ├── model-interfaces/        # LangChain, Bedrock Agent, Idefics infra
│   ├── rag-engines/             # RAG storage, ingestion, workspaces
│   ├── agent-stack/             # AgentCore deployer, gateway, supervisor
│   ├── guardrails/              # internal guardrails Lambda container
│   ├── security-addons/         # AVP
│   ├── user-interface/          # website deployment construct
│   ├── monitoring/              # CloudWatch dashboard/alarm
│   └── observability/           # Claude Code telemetry stacks
├── src/
│   ├── lambda/                  # Lambda runtime source
│   ├── batch-jobs/              # AWS Batch runtime source
│   └── frontend/react-app/      # React frontend source
├── book/                        # 교육 노트북/슬라이드
├── docs/                        # 문서 사이트
├── tests/                       # CDK/Lambda/RAG/agent tests
└── packages/                    # auxiliary packages
```

## 4. 전체 논리 아키텍처

```mermaid
flowchart LR
  User[User Browser] --> UI[React UI / Amplify]
  UI --> Cognito[Cognito User Pool]
  UI --> AppSync[AppSync GraphQL API]

  AppSync --> ApiResolver[API Handler Lambda]
  AppSync --> SendQuery[sendQuery Lambda Resolver]
  AppSync --> RealtimeResolver[Realtime Resolvers]

  SendQuery --> SNS[(Messages SNS Topic)]
  SNS -->|direction=IN, LangChain| LangQueue[(LangChain SQS)]
  SNS -->|direction=IN, Bedrock Agent| AgentQueue[(Bedrock Agent SQS)]
  SNS -->|direction=IN, MultiModal| MultiModalQueue[(Idefics SQS)]

  LangQueue --> LangHandler[LangChain Request Handler]
  AgentQueue --> BedrockAgentHandler[Bedrock Agent Handler]
  MultiModalQueue --> MultiModalHandler[Idefics Handler]

  LangHandler --> ModelProviders[Bedrock / OpenAI / SageMaker / Bifrost]
  LangHandler --> PySDK[genai_core Python SDK]
  PySDK --> RAGStores[(Aurora / OpenSearch / Kendra / Bedrock KB)]

  LangHandler --> SNS
  BedrockAgentHandler --> SNS
  MultiModalHandler --> SNS
  SNS -->|direction=OUT| OutQueue[(Outgoing SQS)]
  OutQueue --> OutgoingHandler[Outgoing AppSync Lambda]
  OutgoingHandler --> AppSync
  AppSync -->|subscription receiveMessages| UI

  ApiResolver --> WorkspaceDocs[Workspace/Document APIs]
  WorkspaceDocs --> StepFunctions[Step Functions]
  StepFunctions --> Batch[AWS Batch]
  Batch --> PySDK

  ApiResolver --> AgentAdmin[Agent Admin APIs]
  AgentAdmin --> AgentDeployer[Agent Deployment Workflow]
  AgentDeployer --> AgentCore[Bedrock AgentCore Runtime/Gateway]
```

## 5. CDK 배포 구성 흐름

### 5.1 진입점

`bin/ax-on-mastery.ts`는 `getConfig()`로 시스템 설정을 로드하고 `AxOnMasteryStack`을 생성한다. 이후 config의 tag를 CDK tag로 붙이고, `AwsSolutionsChecks`와 custom aspect를 적용한다.

핵심 흐름:

1. `getConfig()`로 `SystemConfig` 로드
2. `new AxOnMasteryStack(app, "AxOnMasteryStack", { config })`
3. 전역 태그 적용
4. CDK Nag 적용 및 일부 자동 생성 리소스 suppression

### 5.2 메인 스택 조립 순서

`lib/ax-on-mastery-stack.ts`는 시스템 전체를 조립하는 composition root다.

대략적인 생성 순서:

1. `Shared`
2. `Authentication`
3. `Models`
4. `RagEngines`, 조건: `config.rag.enabled`
5. `Guardrails`, 조건: `config.internalGuardrails.enabled`
6. `ChatBotApi`
7. `LangChainInterface`, 조건: LangChain 모델 또는 Bedrock 활성화
8. `BedrockAgentsInterface`, 조건: Bedrock Agent 활성화
9. `AgentStackWrapper`, 조건: `config.agentDeployer.enabled`
10. `IdeficsInterface`, 조건: MultiModal/Idefics 모델 존재
11. `UserInterface`
12. Cognito federation custom resource
13. `Monitoring`
14. `AgentCore`
15. `SageMakerNotebook`, 조건부
16. `SecurityAddonsStack`, 조건부
17. `ClaudeCodeTelemetryStack`, 조건부
18. `BifrostStack`, 조건부

이 구조에서 중요한 점은 `ChatBotApi.messagesTopic`가 모델 인터페이스별 ingestion queue를 연결하는 중앙 이벤트 버스 역할을 한다는 것이다.

### 5.3 구성 플래그 중심의 아키텍처

`lib/shared/types.ts`의 `SystemConfig`가 배포 가능한 기능을 제어한다.

중요 플래그:

| 설정 | 의미 |
| --- | --- |
| `rag.enabled` | RAG 인프라 전체 활성화 |
| `rag.engines.aurora/opensearch/kendra/knowledgeBase/neo4j` | RAG 저장소 선택 |
| `llms.sagemaker` | SageMaker endpoint 모델 배포 |
| `bedrock.enabled` | Bedrock 모델/agent 경로 활성화 |
| `internalGuardrails.enabled` | 내부 guardrails container Lambda 활성화 |
| `agentDeployer.enabled` | AgentCore deployer/gateway/supervisor 활성화 |
| `aiGateway.bifrost.enabled` | Bifrost LLM gateway on ECS 활성화 |
| `privateWebsite` | public CloudFront UI 대신 VPC 내부 접근형 UI |
| `observability.claudeCodeTelemetry.enabled` | OpenTelemetry/AMP/Grafana telemetry 스택 활성화 |
| `lambda.provisionedConcurrency*` | latency 민감 Lambda alias provisioned concurrency |

## 6. 런타임 핵심 흐름

### 6.1 일반 채팅/RAG 채팅 흐름

```mermaid
sequenceDiagram
  participant UI as React UI
  participant AppSync as AppSync
  participant SendQuery as sendQuery Lambda
  participant SNS as Messages SNS
  participant SQS as LangChain SQS
  participant Handler as LangChain Handler
  participant RAG as genai_core / RAG Store
  participant LLM as Model Provider
  participant Out as Outgoing Handler

  UI->>AppSync: mutation sendQuery(data)
  AppSync->>SendQuery: direct Lambda resolver
  SendQuery->>SNS: publish direction=IN, modelInterface
  SNS->>SQS: filter subscription
  SQS->>Handler: Lambda event source
  Handler->>RAG: semantic_search if workspaceId exists
  Handler->>LLM: invoke selected adapter/model
  Handler->>SNS: token/final response direction=OUT
  SNS->>Out: outgoing SQS
  Out->>AppSync: mutation publishResponse
  AppSync-->>UI: subscription receiveMessages
```

구현 위치:

| 단계 | 파일 |
| --- | --- |
| GraphQL schema | `src/lambda/chatbot-api/schema/schema.graphql` |
| `sendQuery` resolver | `src/lambda/chatbot-api/functions/resolvers/send-query-lambda-resolver/index.py` |
| SNS/SQS realtime backend | `lib/chatbot-api/websocket-api.ts` |
| LangChain interface infra | `lib/model-interfaces/langchain/index.ts` |
| LangChain request handler | `src/lambda/model-interfaces/langchain/functions/request-handler/index.py` |
| Adapter 공통 실행 | `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py` |
| Outgoing AppSync publish | `src/lambda/chatbot-api/functions/outgoing-message-appsync/index.ts` |

### 6.2 `sendQuery` resolver 책임

`send-query-lambda-resolver/index.py`는 AppSync의 특수 resolver다. 일반 CRUD GraphQL resolver와 달리 채팅 요청만 SNS로 publish한다.

주요 책임:

1. AppSync identity에서 `userId`, Cognito groups 추출
2. `data` payload를 Pydantic 기반으로 검증
3. `applicationId`가 있으면 Application 설정을 로드하고 role/model/workspace/input modality를 검증
4. 일반 요청이면 기본 role을 검증
5. `direction=IN`, `modelInterface`, `provider`, `modelName`, `workspaceId`, `sessionId` 등을 담아 SNS publish

아키텍처적으로 이 resolver는 "요청 수락과 라우팅"까지만 담당하고, 모델 호출은 절대 동기 처리하지 않는다.

### 6.3 LangChain Handler 책임

`src/lambda/model-interfaces/langchain/functions/request-handler/index.py`는 SQS record를 받아 adapter를 선택한다.

핵심 흐름:

1. Secrets Manager에서 API key를 환경 변수로 주입
2. SQS body의 SNS message를 파싱
3. `action=RUN`이면 `handle_run`
4. `provider.modelName` 또는 `application.{applicationName}`으로 adapter lookup
5. adapter instance 생성
6. `model.run(...)` 호출
7. token streaming callback 또는 final response를 `send_to_client()`로 SNS OUT publish

Adapter registry는 import side effect로 등록된다.

```python
import adapters  # adapter registration side effect
adapter = registry.get_adapter(f"{provider}.{model_id}")
```

### 6.4 ModelAdapter 실행 분기

`adapters/base/base.py`의 `ModelAdapter.run()`이 모델 실행의 공통 템플릿이다.

분기:

| 조건 | 흐름 |
| --- | --- |
| `mode=CHAIN`, workspace 없음 | 일반 conversation chain |
| `mode=CHAIN`, workspace 있음 | RAG chain |
| `mode=IMAGE_GENERATION` | media generation chain |
| `mode=VIDEO_GENERATION` | media generation chain |
| Bedrock guardrail 활성 | input/output guardrail 적용 |
| internal guardrail 활성 | Guardrails Lambda invoke |

RAG chain은 다음 구성요소를 조합한다.

1. `WorkspaceRetriever`
2. history-aware retriever
3. query expansion, 조건: `advanced_rag`
4. RAG-X document formatter, 조건: `parsing_strategy=ragx`
5. QA chain
6. `RunnableWithMessageHistory`

### 6.5 RAG 검색 흐름

```mermaid
flowchart TD
  Handler[ModelAdapter RAG Chain] --> Retriever[WorkspaceRetriever]
  Retriever --> SemanticSearch[genai_core.semantic_search]
  SemanticSearch --> Workspace[(Workspaces table)]
  Workspace --> Engine{workspace.engine}
  Engine -->|aurora| Aurora[Aurora pgvector query]
  Engine -->|opensearch| OpenSearch[OpenSearch KNN/keyword/RRF]
  Engine -->|kendra| Kendra[Kendra retrieve/query]
  Engine -->|bedrock_kb| BedrockKB[Bedrock Knowledge Base retrieve]
  Aurora --> Docs[LangChain Documents]
  OpenSearch --> Docs
  Kendra --> Docs
  BedrockKB --> Docs
  Docs --> LLM[LLM QA Chain]
```

구현 위치:

| 모듈 | 역할 |
| --- | --- |
| `genai_core.semantic_search` | workspace engine에 따른 query dispatcher |
| `genai_core.langchain.workspace_retriever` | 검색 결과를 LangChain `Document`로 변환 |
| `genai_core.opensearch.query` | vector/keyword/hybrid/RRF/cross-encoder rerank |
| `genai_core.aurora.query` | pgvector SQL 검색 |
| `genai_core.kendra.query` | Kendra retrieve/query |
| `genai_core.bedrock_kb.query` | Bedrock KB retrieve |
| `genai_core.cross_encoder` | optional reranking |
| `genai_core.langchain.query_transformation` | advanced RAG query expansion |

OpenSearch 검색은 다음 기능을 포함한다.

1. semantic vector search
2. keyword search
3. hybrid search with RRF
4. RAG-X의 text/multimodal split search
5. hierarchical chunking의 child-to-parent lookup
6. metadata/content complement search
7. optional cross-encoder reranking

### 6.6 문서 업로드/인덱싱 흐름

```mermaid
sequenceDiagram
  participant UI as UI
  participant API as AppSync API Handler
  participant SDK as genai_core.documents
  participant DDB as DynamoDB
  participant S3 as S3 Upload/Processing
  participant SFN as Step Functions
  participant Batch as AWS Batch
  participant Store as Vector Store

  UI->>API: createPendingDocument/getUploadFileURL or addText/addWebsite
  API->>SDK: create_document(...)
  SDK->>DDB: document metadata submitted
  SDK->>S3: content/intermediate object
  SDK->>SFN: start file import / crawling workflow
  SFN->>Batch: submit parsing/indexing job
  Batch->>SDK: parse_document -> split_content -> store_chunks
  SDK->>Store: Aurora/OpenSearch/Kendra/KB specific indexing
  SDK->>DDB: document/workspace vectors/status updated
```

파일 import의 실제 Batch entrypoint는 `src/batch-jobs/file-import-batch-job/file_import_job_main.py`다.

Batch 작업 흐름:

1. 환경 변수에서 workspace/document/input/output bucket/key 로드
2. GPU availability 로그
3. workspace/document 조회
4. `genai_core.chunks.parse_document()`
5. `save_intermediate_documents()`
6. `split_content()`
7. `store_chunks()`
8. 처리 시간 저장
9. 성공/실패 상태 반영

### 6.7 Workspace lifecycle 흐름

Workspace 생성은 GraphQL API에서 `genai_core.workspaces`로 넘어가고, 엔진별 Step Functions를 시작한다.

| GraphQL mutation | Python SDK | State machine |
| --- | --- | --- |
| `createAuroraWorkspace` | `create_workspace_aurora` | `CREATE_AURORA_WORKSPACE_WORKFLOW_ARN` |
| `createOpenSearchWorkspace` | `create_workspace_open_search` | `CREATE_OPEN_SEARCH_WORKSPACE_WORKFLOW_ARN` |
| `createKendraWorkspace` | `create_workspace_kendra` | `CREATE_KENDRA_WORKSPACE_WORKFLOW_ARN` |
| `createBedrockKBWorkspace` | `create_workspace_bedrock_kb` | 없음, 외부/관리형 KB metadata 등록 |
| `deleteWorkspace` | `delete_workspace` | `DELETE_WORKSPACE_WORKFLOW_ARN` |

Workspace item은 `workspaces` DynamoDB table에 저장되고, `engine`, `status`, `chunking_strategy`, `parsing_strategy`, embedding/cross-encoder 설정, vector search parameter, advanced RAG flag를 가진다.

### 6.8 Parser/Chunker 확장 구조

`genai_core.chunks`는 parser/chunker를 직접 구현하지 않고 registry로 위임한다.

| 확장점 | Registry |
| --- | --- |
| Parsing | `genai_core.parsing.parsing_strategies.registry.ParsingStrategyRegistry` |
| Chunking | `genai_core.chunking.chunking_strategies.registry.ChunkingStrategyRegistry` |

Registry는 패키지 디렉터리의 strategy class를 동적으로 import하고, `get_strategy_name()`으로 등록한다.

현재 주요 parsing strategy:

| 전략 | 파일 | 역할 |
| --- | --- | --- |
| `default` | `default_parsing_strategy.py` | 기본 문서 파싱 |
| `custom_pdf` | `custom_pdf_parsing_strategy.py` | custom PDF loader |
| `ragx` | `ragx_parsing_strategy.py` | RAG-X multimodal/document layout parsing |

현재 주요 chunking strategy:

| 전략 | 파일 | 역할 |
| --- | --- | --- |
| `recursive` | `recursive_chunking_strategy.py` | 일반 recursive text splitting |
| `semantic` | `semantic_chunking_strategy.py` | semantic breakpoint 기반 chunking |
| `hierarchical` | `hierarchical_chunking_strategy.py` | parent-child chunking |
| `ragx` | `ragx_chunking_strategy.py` | RAG-X structured/multimodal chunking |

### 6.9 Agent 배포 흐름

Agent 플랫폼은 `lib/agent-stack`에 집중되어 있다. CDK 레벨에서는 `AgentStackWrapper`가 nested stack으로 감싸고, 내부에 `AgentStack`, `SupervisorAgentConstruct`, team proxy asset, Agentic RAG asset을 포함한다.

```mermaid
flowchart TD
  UI[Agent IDE / Upload UI] --> AppSync[GraphQL Agent APIs]
  AppSync --> AgentRoutes[routes/agents.py]
  AgentRoutes --> S3[(Agent Artifacts Bucket)]
  S3 --> EventBridge[Object Created Rule]
  EventBridge --> SFN[AgentDeploymentWorkflow]
  SFN --> Validate[ValidateAgentZip]
  Validate --> Infra[CreateAgentInfra]
  Infra --> Branch{deploymentType}
  Branch -->|zip| Copy[CopyToUsWest2]
  Branch -->|container| Dockerfile[PrepareDockerfile]
  Dockerfile --> Copy
  Copy --> CodeBuild[BuildAgentPackage / BuildContainer]
  CodeBuild --> Deploy[DeployToAgentCore]
  Deploy --> Check[CheckAgentCoreStatus]
  Check --> Save[SaveAgentMetadata]
  Save --> Register[RegisterAgent Gateway Target]
  Register --> Notify[Notify Success/Failure]
```

주요 리소스:

| 리소스 | 역할 |
| --- | --- |
| `AgentsTable` | agent metadata, runtime ARN, targetId |
| `AgentArtifactsBucket` | source.zip/artifacts upload |
| us-west-2 S3 bucket | AgentCore runtime source 위치 |
| us-west-2 ECR repository | container deployment 이미지 |
| CodeBuild projects | direct code build, container build |
| `AgentDeploymentWorkflow` | Agent deployment orchestration |
| `GatewayConstruct` | Bedrock AgentCore Gateway MCP endpoint |
| `ProxyLambdaConstruct` | Gateway target invocation proxy |
| `AgentRegistrationConstruct` | deployed runtime을 gateway target으로 등록 |
| `SupervisorAgentConstruct` | multi-agent supervisor runtime 자동 배포 |

AgentCore가 us-west-2 리전을 요구하기 때문에, 이 모듈은 메인 스택 리전과 us-west-2 사이의 S3/ECR/AgentCore cross-region 조작을 custom resource/Lambda로 처리한다.

### 6.10 Agent 호출 흐름

Agent 호출은 두 경로가 있다.

| 경로 | 설명 |
| --- | --- |
| Bedrock Agent model interface | 채팅 `sendQuery`가 `modelInterface=BedrockAgent`로 들어오면 Bedrock Agent SQS/Lambda에서 처리 |
| Agent team/admin API | `routes/agents.py`에서 team, catalog, subscription, token 관련 API 처리 |

`src/lambda/model-interfaces/bedrock-agent/functions/request-handler/bedrock_agents_core.py`의 흐름:

1. 요청 수신 즉시 `THINKING_STEP` 전송
2. single-agent면 요청 runtime ARN 사용
3. multi-agent면 supervisor runtime ARN으로 라우팅
4. DynamoDB session history 로드
5. AgentCore `invoke_agent_runtime` 호출
6. event-stream이면 token/tool/thinking event를 AppSync subscription으로 전송
7. final response 저장 및 session history 반영

### 6.11 Agent token/subscription 흐름

`AgentTokenConstruct`는 agent subscription을 외부 agent 연동에 사용할 수 있는 OAuth 유사 엔드포인트로 노출한다.

구성:

| 구성요소 | 역할 |
| --- | --- |
| KMS asymmetric key | ES256 JWT signing |
| `AgentTokenDenylistTable` | revoked jti TTL 저장 |
| `token-issuer` Lambda | subscription 확인 후 JWT 발급 |
| `token-revoke` Lambda | token revoke |
| `token-jwks` Lambda | 공개 JWKS 제공 |
| API Gateway | `/oauth/token`, `/oauth/revoke`, `/.well-known/jwks.json` |

`/oauth/token`과 `/oauth/revoke`는 Cognito authorizer를 사용하고, JWKS는 공개 endpoint로 둔다.

### 6.12 Guardrails 흐름

Guardrails는 두 계층이 있다.

| 계층 | 구현 |
| --- | --- |
| Bedrock Guardrails | `ModelAdapter.apply_bedrock_guardrails()`에서 Bedrock Runtime `apply_guardrail` 호출 |
| Internal Guardrails | `lib/guardrails` container Lambda + `src/lambda/guardrails/functions/index.py` |

Internal Guardrails는 Lambda init 시점에 YAML 기반 policy chain을 preload한다.

흐름:

1. `guardrail_policies.yaml` 로드
2. `PolicyChainBuilder`로 policy chain 구성
3. `GuardrailStrategyRegistry`에서 `builtin` strategy 선택
4. 입력/출력 검증 시 Lambda invoke
5. 검증 실패면 block response, 마스킹이면 validated output으로 교체
6. 카탈로그 조회는 `op` dispatch로 policies/strategies list를 반환

### 6.13 Security Addons / AVP

`lib/security-addons/avp/index.ts`는 Amazon Verified Permissions policy store를 만든다.

현재 schema는 `OpenDARTAgent` namespace에 `User`, `Role`, `Corporate`, `ReadCorporateData` action을 정의하고, admin role에 static permit policy를 부여한다.

LangChain handler에는 AVP 접근 권한이 광범위하게 부여되어 있고, OpenDART agent adapter에서 `is_authorized()`가 AVP decision을 조회하는 구조다.

### 6.14 AI Gateway / Bifrost 흐름

`lib/ai-gateway/bifrost/index.ts`는 선택적으로 배포되는 LLM Gateway 계층이다. LangChain runtime의 `GatewayAdapter`는 `BIFROST_GATEWAY_URL` 또는 SSM Parameter `/axonmastery/bifrost/gateway-url`에서 endpoint를 읽고, `BIFROST_API_KEY`는 Secrets Manager의 API key secret에서 조회한다.

```mermaid
flowchart LR
  LangHandler[LangChain Handler] --> GatewayAdapter[GatewayAdapter]
  GatewayAdapter --> ALB[Bifrost ALB]
  ALB --> ECS[Bifrost ECS Fargate Service]
  ECS --> ConfigSecret[(bifrost/config Secret)]
  ECS --> Bedrock[Amazon Bedrock]
  BifrostParam[(SSM /axonmastery/bifrost/gateway-url)] --> GatewayAdapter
```

CDK 리소스:

| 리소스 | 역할 |
| --- | --- |
| `BifrostConfigSecret` | Bifrost `config.json` 저장. provider/key 설정은 배포 후 secret 업데이트로 변경 |
| ECS Cluster/Fargate Service | Bifrost container 실행 |
| ALB/TargetGroup | VPC 내부, Lambda security group, NAT EIP, allowlist CIDR 기반 접근 |
| `BifrostEndpointParam` | Gateway URL을 SSM Parameter Store에 기록 |
| Task Role | Bifrost가 Bedrock proxy를 수행할 수 있도록 Bedrock 권한 보유 |

아키텍처적으로 Bifrost는 모델 provider별 인증/라우팅/정책을 LangChain Lambda 안에 흩뿌리지 않고 별도 gateway boundary로 모으는 선택지다.

### 6.15 UI 흐름

React UI 소스는 `src/frontend/react-app`에 있다.

주요 구조:

| 경로 | 역할 |
| --- | --- |
| `src/common/api-client` | GraphQL query/mutation wrapper |
| `src/graphql` | generated GraphQL operations |
| `src/components/chatbot` | chat input, streaming subscription, multi-chat |
| `src/pages/rag` | workspace/document/search UI |
| `src/pages/admin/agents` | agent upload/catalog/team/subscription UI |
| `src/pages/admin/agent-ide` | agent source editor/deploy UI |
| `src/pages/admin/manage-application` | application configuration UI |

채팅 컴포넌트는 `sendQuery` mutation과 `receiveMessages` subscription을 직접 사용한다. 일반 CRUD 화면은 `common/api-client/*`의 작은 client wrapper를 사용한다.

CDK 배포 construct는 `lib/user-interface/index.ts`에 있으며 S3 website bucket, CloudFront 또는 private website, `aws-exports.json` 생성, React build/deploy를 담당한다.

## 7. 모듈별 책임 지도

| 모듈 | 책임 | 주요 의존성 |
| --- | --- | --- |
| `bin/ax-on-mastery.ts` | CDK app bootstrap | config, stack, tags, nag |
| `lib/shared` | 모든 construct의 공통 기반 | VPC, KMS, Secrets, SSM, Layer |
| `lib/authentication` | 사용자 인증/그룹/federation | Cognito, custom resource Lambda |
| `lib/chatbot-api` | GraphQL API와 realtime backbone | AppSync, Lambda, SNS, SQS, WAF |
| `src/lambda/chatbot-api/functions/api-handler` | GraphQL business resolver | AppSyncResolver, genai_core |
| `src/lambda/chatbot-api/functions/resolvers` | special resolver/send/publish/subscribe | SNS, AppSync mutation |
| `lib/models` | SageMaker 모델 endpoint 정의 | generative-ai-cdk constructs |
| `lib/model-interfaces/langchain` | LangChain Lambda/SQS/권한 | DynamoDB, S3, Bedrock, RAG engines |
| `src/lambda/model-interfaces/langchain` | provider/model adapter runtime | LangChain, genai_core, model providers |
| `lib/model-interfaces/bedrock-agents` | Bedrock Agent request handler infra | SQS, Lambda, AgentCore |
| `lib/model-interfaces/idefics` | multimodal handler 및 private file API | SQS, Lambda, API Gateway, S3 |
| `lib/rag-engines` | RAG tables/storage/import/workspace workflows | DynamoDB, S3, Batch, SFN, Aurora, OpenSearch, Kendra |
| `src/lambda/python-sdk/python/genai_core` | 도메인 SDK | boto3, LangChain, vector stores |
| `src/batch-jobs` | heavy ingestion runtime | Batch, genai_core |
| `lib/agent-stack` | AgentCore platform | S3, ECR, CodeBuild, SFN, Gateway, DynamoDB |
| `lib/guardrails` | internal guardrails Lambda image | ECR asset, Lambda, Bedrock |
| `lib/security-addons` | AVP policy store | Verified Permissions |
| `lib/ai-gateway/bifrost` | Bifrost LLM gateway | ECS Fargate, ALB, Secrets, SSM |
| `lib/user-interface` | frontend deployment | S3, CloudFront, bucket deployment |
| `src/frontend/react-app` | frontend app | Amplify, AppSync generated API |
| `lib/monitoring` | CloudWatch dashboard/alarm | cdk-monitoring-constructs |
| `lib/observability` | Claude Code telemetry | ECS/NLB/AMP/Grafana/S3/Glue |
| `infrastructure/terraform` | Terraform/Terragrunt deployment modules | shared/auth/chatbot-api/rag/model-interface/user-interface |
| `packages/pycaesar` | Python client SDK | Cognito, AppSync GraphQL, AppSync WebSocket |
| `packages/langchain-caesar` | LangChain integration package | `pycaesar`, `BaseChatModel`, `BaseRetriever` |

## 8. 주요 데이터 모델과 상태 저장소

### 8.1 DynamoDB

| 테이블 | 생성 위치 | 역할 |
| --- | --- | --- |
| `SessionsTable` | `lib/chatbot-api/chatbot-dynamodb-tables` | chat history, metadata |
| `CorporationCodesTable` | `lib/chatbot-api/chatbot-dynamodb-tables` | corporation code lookup |
| `ApplicationsTable` | `lib/chatbot-api/application-dynamodb-tables` | application-level prompt/model/workspace policy |
| `Workspaces` | `lib/rag-engines/rag-dynamodb-tables` | RAG workspace metadata |
| `Documents` | `lib/rag-engines/rag-dynamodb-tables` | document metadata/status/vector counts |
| `AgentsTable` | `lib/agent-stack/index.ts` | agent runtime metadata |
| `RuntimeMappingTable` | `lib/agent-stack/runtime-mapping-table-construct.ts` | gateway/runtime mapping |
| `AgentTeamsTable` | `lib/agent-stack/index.ts` | team supervisor/member configuration |
| `AgentCatalogTable` | `lib/agent-stack/index.ts` | external/internal agent card catalog |
| `AgentSubscriptionsTable` | `lib/agent-stack/index.ts` | subscription approval and token linkage |
| `AgentTokenDenylistTable` | `lib/agent-stack/agent-token-construct.ts` | revoked JWT jti TTL |

### 8.2 S3

| Bucket | 역할 |
| --- | --- |
| Website bucket | React static website deployment |
| Chatbot files bucket | user upload/session file storage |
| User feedback bucket | feedback export/storage |
| RAG upload bucket | raw document upload |
| RAG processing bucket | parsed/intermediate content |
| Kendra data bucket | Kendra ingestion source |
| Agent artifacts bucket | uploaded agent source/artifacts |
| us-west-2 AgentCore source bucket | AgentCore runtime deployment source |
| telemetry/events buckets | Claude Code observability event storage |

### 8.3 Messaging

| 리소스 | 역할 |
| --- | --- |
| `MessagesTopic` | inbound/outbound chat event hub |
| `LangChainIngestionQueue` | LangChain model requests |
| `BedrockAgents IngestionQueue` | Bedrock Agent requests |
| `IdeficsIngestionQueue` | multimodal requests |
| `OutgoingMessagesQueue` | AppSync publish response fan-in |
| `DataImport IngestionQueue` | S3 object event 기반 RAG ingestion |

### 8.4 Step Functions / Batch

| Workflow | 역할 |
| --- | --- |
| `CreateAuroraWorkspace` | Aurora vector table/index setup |
| `CreateOpenSearchWorkspace` | OpenSearch index setup |
| `CreateKendraWorkspace` | Kendra workspace/data source setup |
| `DeleteWorkspace` | workspace data cleanup |
| `DeleteDocument` | document vectors/files cleanup |
| `FileImportStateMachine` | file parsing/chunking/indexing Batch orchestration |
| `WebsiteCrawling` | web crawling Batch orchestration |
| `AgentDeploymentWorkflow` | agent validate/build/deploy/register orchestration |

### 8.5 ECS/ALB 기반 서비스

| 서비스 | 생성 위치 | 역할 |
| --- | --- | --- |
| Bifrost ECS Fargate | `lib/ai-gateway/bifrost` | LLM Gateway runtime |
| Bifrost ALB | `lib/ai-gateway/bifrost` | Gateway HTTP endpoint |
| Claude Code Telemetry Collector ECS | `lib/observability/claude-code-telemetry/collector` | OTLP telemetry collector |
| Claude Code Telemetry NLB | `lib/observability/claude-code-telemetry/collector` | gRPC/HTTP collector endpoint |

## 9. 구현 확장 방안

### 9.1 새 GraphQL 기능 추가

권장 순서:

1. `src/lambda/chatbot-api/schema/schema.graphql`에 Query/Mutation/Input/Type 추가
2. `src/lambda/chatbot-api/functions/api-handler/routes/*.py`에 resolver 추가
3. 필요하면 `genai_core` SDK 함수 추가
4. CDK `lib/chatbot-api/rest-api.ts`에 Lambda 환경 변수/권한 추가
5. frontend `src/frontend/react-app/src/graphql` codegen 반영
6. `src/frontend/react-app/src/common/api-client`에 wrapper 추가
7. 페이지/컴포넌트에서 client 호출
8. Lambda unit test와 CDK snapshot/integ test 추가

### 9.2 새 모델 provider 추가

권장 순서:

1. `SystemConfig`에 provider config 추가
2. `genai_core.models`에 catalog/listing 추가
3. `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/{provider}` 추가
4. adapter registry import 경로 확인
5. `lib/model-interfaces/langchain/index.ts`에 필요한 env/secret/permission 추가
6. UI model list/filtering이 새 provider를 다룰 수 있는지 확인

Gateway/Bifrost를 거치면 Lambda adapter 변경 없이 `gateway.{provider}.{model}` 형태로 확장할 수 있지만, provider-specific request/response mapping은 gateway provider handler에 추가해야 한다. Bifrost 자체 provider 설정은 `bifrost/config` Secrets Manager secret의 config JSON을 갱신하는 방식으로 운영한다.

### 9.3 새 RAG 엔진 추가

필수 변경 지점:

1. `SystemConfig.rag.engines` type/config 확장
2. `lib/rag-engines`에 construct 추가
3. workspace 생성 mutation/input/resolver 추가
4. `genai_core.workspaces`에 create/delete lifecycle 추가
5. `genai_core.semantic_search.semantic_search()` dispatcher 추가
6. engine-specific `query.py`, `chunks.py`, `create.py`, `delete.py` 구현
7. Batch job role/env/permission 추가
8. UI create workspace form 및 settings page 추가

### 9.4 새 parser/chunker 추가

Parser:

1. `genai_core/parsing/parsing_strategies/{name}_parsing_strategy.py` 추가
2. `ParsingStrategy` subclass 구현
3. `get_strategy_name`, `get_parameters_spec`, `parse_document` 구현
4. 필요하면 `save_intermediate_documents` 구현

Chunker:

1. `genai_core/chunking/chunking_strategies/{name}_chunking_strategy.py` 추가
2. `ChunkingStrategy` subclass 구현
3. `split_text`, 필요하면 `store_chunks` override
4. UI selector는 `listChunkingStrategies`를 통해 동적으로 노출

### 9.5 새 Agent 기능 추가

Agent deployer 기능 확장은 다음 경계 중 하나를 선택해야 한다.

| 변경 목표 | 수정 위치 |
| --- | --- |
| agent source validation | `lib/agent-stack/functions/validate-agent-zip` |
| agent build 방식 | `buildspecs/direct-code-build.yml`, `buildspecs/container-build.yml`, `build-agent-package` |
| AgentCore deploy payload | `deploy-to-agentcore` |
| Gateway target 등록 방식 | `register-agent`, `gateway-construct.ts` |
| 팀 supervisor 동작 | `supervisor-agent` |
| external agent token | `agent-token-construct.ts`, token Lambda |
| UI IDE | `src/frontend/react-app/src/pages/admin/agent-ide` |

주의할 점은 agent deployer Lambda 소스가 `src/lambda/agent-deployer/functions`에 존재한다는 것이다. CDK construct는 `lib/agent-stack/functions/*` 경로를 참조하므로, 빌드/동기화 스크립트가 이 소스를 CDK asset 경로로 복사하는지 확인해야 한다. 이 관계가 깨지면 Agent deployer asset bundling이 실패한다.

### 9.6 외부 클라이언트 패키지 확장

`packages/pycaesar`는 AX-on-Mastery를 외부 Python 코드에서 사용하는 client SDK다. Cognito 인증, CloudFormation output 기반 endpoint discovery, GraphQL HTTP 호출, AppSync WebSocket subscription, chat/RAG API wrapper를 제공한다.

`packages/langchain-caesar`는 `pycaesar`를 LangChain 표준 인터페이스로 감싸는 패키지다.

| 패키지 | 핵심 클래스 | 역할 |
| --- | --- | --- |
| `pycaesar` | `CaesarClient` | 채팅, streaming, workspace/document/search/model/session API |
| `pycaesar` | `CognitoAuth`, `GraphQLClient`, `AppSyncWebSocket` | 인증, GraphQL, subscription low-level client |
| `langchain-caesar` | `CaesarChatModel` | LangChain `BaseChatModel` 구현 |
| `langchain-caesar` | `CaesarRetriever` | LangChain `BaseRetriever` 구현 |

이 패키지를 확장할 때는 서버 GraphQL schema 변경 후 generated operation과 Pydantic 모델을 함께 맞춰야 한다.

### 9.7 Terraform 모듈 확장

`infrastructure/terraform`은 CDK와 같은 논리 구성요소를 Terraform/Terragrunt 모듈로 재구성하는 전환 자산이다.

루트 `main.tf` 기준 구성:

1. `shared`
2. `authentication`
3. `models`
4. `rag_engines`
5. `chatbot-api`
6. `langchain_interface`
7. `user_interface`

Terraform 모듈은 CDK construct와 동일한 개념을 다루지만, 현재 전체 기능 parity가 항상 보장된다고 볼 수는 없다. 새 기능을 CDK에 추가한 경우 Terraform 모듈에도 동일한 변수, output, IAM, event source, Lambda packaging 변경이 필요한지 별도로 판단해야 한다.

## 10. 아키텍처적으로 고민해야 할 포인트

### 10.1 비동기 경계와 사용자 경험

채팅은 AppSync mutation을 동기 응답으로 기다리지 않고 SNS/SQS를 통해 모델 처리로 넘긴다. 이 구조는 긴 LLM/RAG/Agent 호출에 적합하지만, 다음을 계속 관리해야 한다.

| 이슈 | 고려 사항 |
| --- | --- |
| 순서 보장 | token sequence number 정렬, multi-record batch size |
| 중복 처리 | SQS retry 시 idempotent final response 여부 |
| 실패 표시 | DLQ, partial failure, AppSync error message |
| payload 제한 | SNS 256KB, AppSync/WebSocket 1MB, multimodal metadata pruning |
| UX latency | thinking step, heartbeat, provisioned concurrency |

### 10.2 CDK composition root의 복잡도

`lib/ax-on-mastery-stack.ts`가 모든 모듈 wiring을 담당한다. 기능 플래그가 많아질수록 다음 문제가 생긴다.

1. 조건부 construct 간 의존성 증가
2. IAM grant가 메인 스택 후반부에 흩어짐
3. nested stack output/reference 복잡도 증가
4. CDK Nag suppression path 유지 비용 증가

장기적으로는 "feature module이 필요한 grant/env를 스스로 노출하고 parent는 wiring만 수행"하는 방향이 좋다.

### 10.3 RAG ingestion과 retrieval의 계약

인덱싱 시 저장하는 chunk schema와 검색 시 기대하는 schema가 강하게 연결되어 있다.

중요 계약:

| 필드 | 사용처 |
| --- | --- |
| `chunk_id` | dedup, RRF, parent lookup |
| `workspace_id`, `document_id` | filtering, cleanup, metadata |
| `content` | LLM context |
| `content_complement` | metadata-enhanced search |
| `metadata.content_type` | RAG-X text/image/table split search |
| `parent_chunk_id` | hierarchical search |
| page/section metadata | RAG-X context expansion/source display |

새 parser/chunker/store를 만들 때는 이 계약을 깨지 않도록 해야 한다.

### 10.4 권한과 네트워크 경계

현재 일부 Lambda에는 `bedrock:*`, `dynamodb:*`, `verifiedpermissions:*`처럼 넓은 권한이 있다. 워크샵/교육 환경에서는 구현 속도에 유리하지만 운영 환경에서는 최소 권한으로 좁히는 작업이 필요하다.

운영 전 점검:

1. Lambda별 실제 호출 API 기준 IAM 축소
2. AgentCore us-west-2 cross-region 권한 범위 검토
3. Secrets Manager key names와 runtime env 주입 방식 정리
4. privateWebsite/VPC endpoint 모드에서 지원 서비스와 리전 제약 검증
5. WAF rate limit과 AppSync resolver throttling 기준 검토

### 10.5 AgentCore의 리전 분리

AgentCore 배포는 us-west-2 리소스가 필요하고, 메인 스택은 다른 리전일 수 있다. 이 때문에 S3/ECR/AgentCore API 조작이 custom resource와 non-VPC Lambda로 구현되어 있다.

고려 사항:

1. cross-region 리소스 삭제 실패 시 cleanup 절차
2. ECR lifecycle와 artifact retention
3. AgentCore API 장애/지연 시 Step Functions retry/backoff
4. 운영 계정에서 us-west-2 사용 승인 및 guardrail

### 10.6 Guardrails 적용 위치

Guardrails는 input과 output 양쪽에 적용된다. output guardrail은 RAG context와 user message를 metadata로 함께 보낼 수 있어 hallucination/PII 정책에 유리하다.

단점:

1. streaming output과 guardrail post-processing은 상충한다.
2. Lambda invoke 실패 시 현재는 fail-open 성격이 강하다.
3. Bedrock guardrail과 internal guardrail을 혼용하면 정책 우선순위가 복잡해진다.

운영 정책은 "어떤 guardrail을 authoritative control로 볼 것인지"를 먼저 정해야 한다.

### 10.7 프런트엔드 source/deploy 경로

실제 React source는 `src/frontend/react-app`에 풍부하게 존재한다. 반면 CDK `UserInterface` construct의 `appPath`는 `lib/user-interface/react-app`를 가리킨다. 현재 저장소 상태에서는 이 두 경로의 동기화 방식이 중요하다.

확인 필요:

1. 빌드 전 source copy/sync 스크립트가 있는지
2. `lib/user-interface/react-app`가 배포용 artifact인지
3. 프런트 수정 시 어느 경로를 source of truth로 볼지

### 10.8 CDK와 Terraform의 이중 배포 자산

CDK가 주 배포 경로이고, Terraform은 전환/대체 배포 경로로 보인다. 두 경로가 동시에 유지되면 다음을 문서화해야 한다.

1. 기능별 source of truth
2. output 이름과 secret/parameter 이름의 호환성
3. Lambda asset packaging 방식
4. GraphQL schema와 resolver 배포 순서
5. CDK-only 기능과 Terraform-only 기능 목록

## 11. 코드상 확인된 주의 사항

다음은 문서 작성 중 코드에서 확인한 개선/검토 후보이다.

| 항목 | 위치 | 내용 |
| --- | --- | --- |
| role typo 가능성 | `send-query-lambda-resolver/index.py` | `workspace_namager` 문자열이 보이며 `workspace_manager` 오타 가능성이 있다. |
| 큰 resolver 파일 | `routes/agents.py` | agent/team/catalog/subscription/token 기능이 한 파일에 집중되어 있어 테스트/리뷰 단위가 크다. |
| 광범위 IAM | `lib/model-interfaces/langchain/index.ts` 등 | 교육/실습 편의성으로 보이나 운영 전 최소 권한화가 필요하다. |
| CDK suppression path 유지 | `lib/ax-on-mastery-stack.ts` | nested stack/construct 변경 시 suppression path가 깨질 가능성이 있다. |
| UI path source of truth | `lib/user-interface/index.ts`, `src/frontend/react-app` | CDK build path와 실제 frontend source 경로 관계를 명확히 해야 한다. |
| Agent deployer asset path | `lib/agent-stack/index.ts`, `src/lambda/agent-deployer/functions` | CDK 참조 경로와 실제 Lambda source 경로의 동기화 방식을 확인해야 한다. |
| CDK/Terraform parity | `lib/*`, `infrastructure/terraform/modules/*` | 기능 추가 시 두 배포 경로의 parity 여부를 명시해야 한다. |
| RAG-X large payload | `base.py`, `opensearch/query.py` | image base64/expanded context는 payload 제한을 쉽게 초과하므로 현재 pruning 정책 유지 필요. |

## 12. 구현 시 권장 작업 순서

새 기능을 추가할 때는 다음 순서를 권장한다.

1. 기능이 synchronous CRUD인지, asynchronous processing인지 먼저 결정한다.
2. GraphQL schema와 UI API client 계약을 먼저 정의한다.
3. Lambda resolver는 orchestration만 맡기고, 도메인 로직은 `genai_core` 또는 별도 service 모듈로 분리한다.
4. 긴 처리나 외부 API 호출은 SQS/Step Functions/Batch로 분리한다.
5. DynamoDB item schema와 status transition을 명시한다.
6. CDK에서 env var, IAM grant, event source, DLQ를 함께 추가한다.
7. CloudWatch log/metric/alarm 추가 여부를 확인한다.
8. payload 크기와 retry/idempotency를 테스트한다.
9. frontend는 `common/api-client` wrapper를 먼저 만들고 화면에서 사용한다.
10. 단위 테스트와 최소한의 integration/snapshot test를 추가한다.

## 13. 빠른 참조

| 알고 싶은 것 | 먼저 볼 파일 |
| --- | --- |
| 전체 배포 구조 | `lib/ax-on-mastery-stack.ts` |
| 설정 타입 | `lib/shared/types.ts` |
| GraphQL API 표면 | `src/lambda/chatbot-api/schema/schema.graphql` |
| API resolver 라우팅 | `src/lambda/chatbot-api/functions/api-handler/index.py` |
| 채팅 요청 publish | `src/lambda/chatbot-api/functions/resolvers/send-query-lambda-resolver/index.py` |
| 실시간 응답 publish | `src/lambda/chatbot-api/functions/outgoing-message-appsync/index.ts` |
| LangChain 런타임 | `src/lambda/model-interfaces/langchain/functions/request-handler/index.py` |
| RAG chain core | `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/base/base.py` |
| Workspace retriever | `src/lambda/python-sdk/python/genai_core/langchain/workspace_retriever.py` |
| RAG dispatcher | `src/lambda/python-sdk/python/genai_core/semantic_search.py` |
| 문서 생성/인덱싱 시작 | `src/lambda/python-sdk/python/genai_core/documents.py` |
| parser/chunker registry | `src/lambda/python-sdk/python/genai_core/chunks.py` |
| Batch file import | `src/batch-jobs/file-import-batch-job/file_import_job_main.py` |
| Agent deployer | `lib/agent-stack/index.ts` |
| Agent runtime handler | `src/lambda/model-interfaces/bedrock-agent/functions/request-handler/bedrock_agents_core.py` |
| Guardrails Lambda | `src/lambda/guardrails/functions/index.py` |
| Bifrost AI Gateway | `lib/ai-gateway/bifrost/index.ts` |
| Frontend chat | `src/frontend/react-app/src/components/chatbot` |
| Python external client | `packages/pycaesar/src/pycaesar` |
| LangChain external adapter | `packages/langchain-caesar/src/langchain_caesar` |
| Terraform root composition | `infrastructure/terraform/main.tf` |
