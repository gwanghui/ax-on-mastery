# AX on Mastery 전체 아키텍처 및 구현 방안

이 문서는 `AX-on-Mastery-Notebook-Summary.md`, PDF 교안 추출본, 그리고 현재 저장소의 CDK/백엔드 구조를 바탕으로 `AX on Mastery`를 엔터프라이즈 생성형 AI 플랫폼으로 구현하기 위한 전체 아키텍처와 단계별 구현 방안을 정리한 것이다.

## 1. 목표와 범위

`AX on Mastery`의 목표는 단순 챗봇이 아니라 다음 역량을 한 플랫폼에서 실험하고 운영할 수 있게 하는 것이다.

- 사내 문서, 웹, 정형 데이터, 외부 API를 검색 가능한 지식 자산으로 전환
- RAG 검색 품질을 파싱, 청킹, 임베딩, 검색, 리랭킹, 쿼리 변환, 평가 루프로 개선
- Amazon Bedrock, SageMaker, OpenAI 호환 모델, vLLM 기반 커스텀 모델을 통합
- Guardrails, 결정적 권한 제어, 감사 로그, 정책 저장소를 통해 생성형 AI 보안 통제 구현
- LangChain, LangGraph, Strands, AgentCore, MCP를 활용한 Agentic AI와 Multi-Agent 실험
- Observability, 평가 데이터셋, 비용/지연 추적, 회귀 테스트를 통해 운영 가능한 AI 시스템으로 발전

범위는 크게 9개 계층으로 나눈다.

| 계층 | 구현 목표 | 대표 구성 |
|---|---|---|
| 사용자/인증 | 안전한 웹 접근과 사용자 식별 | CloudFront/S3 UI, Cognito, AppSync auth |
| API/세션 | 채팅, 워크스페이스, 문서, 앱, 에이전트 API | AppSync, Lambda resolver, DynamoDB |
| 메시징/실시간 | 비동기 LLM 처리와 스트리밍 응답 | SNS, SQS, AppSync subscription |
| 모델 인터페이스 | 여러 모델 제공자를 동일한 호출 표면으로 추상화 | LangChain interface, Bedrock Agents interface, SageMaker endpoints |
| RAG 인제스천 | 문서 수집, 파싱, 청킹, 임베딩, 인덱싱 | S3, SQS, Step Functions, Batch, OpenSearch/Aurora/Kendra |
| 검색/생성 | semantic, keyword, hybrid, rerank, query expansion | WorkspaceRetriever, semantic_search, OpenSearch BM25/k-NN |
| 평가/관측 | RAG/Agent 품질 측정과 디버깅 | RAGAS, Phoenix, CloudWatch, X-Ray, feedback |
| 보안/거버넌스 | 권한, Guardrails, 감사, 민감정보 보호 | IAM, WAF, AVP/policy store, Bedrock Guardrails, CloudTrail |
| Agent/MCP | 도구 사용, Agentic RAG, Multi-Agent, 외부 도구 표준화 | AgentCore Runtime/Gateway, Strands, MCP servers |

## 2. 전체 논리 아키텍처

```mermaid
flowchart TB
  User[사용자] --> UI[React UI / CloudFront / S3]
  UI --> Cognito[Cognito User Pool]
  UI --> AppSync[AppSync GraphQL API]

  AppSync --> Resolver[API Lambda Resolvers]
  AppSync --> Realtime[Realtime GraphQL Resolvers]
  Realtime --> MsgTopic[SNS Messages Topic]
  MsgTopic --> LCQueue[SQS LangChain Queue]
  MsgTopic --> AgentQueue[SQS Bedrock Agent Queue]

  LCQueue --> LCHandler[LangChain Request Handler Lambda]
  AgentQueue --> BedrockAgentHandler[Bedrock Agents Interface]

  LCHandler --> ModelLayer[Model Layer]
  ModelLayer --> Bedrock[Amazon Bedrock]
  ModelLayer --> SageMaker[SageMaker / vLLM / Custom Models]
  ModelLayer --> OpenAICompat[OpenAI-compatible Providers]

  LCHandler --> Retriever[WorkspaceRetriever]
  Retriever --> SemanticSearch[genai_core.semantic_search]
  SemanticSearch --> OpenSearch[OpenSearch Vector/BM25]
  SemanticSearch --> Aurora[Aurora PGVector]
  SemanticSearch --> Kendra[Amazon Kendra]
  SemanticSearch --> BedrockKB[Bedrock Knowledge Bases]

  UI --> Upload[S3 Upload Bucket]
  Upload --> IngestQueue[SQS Ingestion Queue]
  IngestQueue --> UploadHandler[Upload Handler Lambda]
  UploadHandler --> ImportSM[Step Functions File Import Workflow]
  ImportSM --> Batch[AWS Batch / Fargate / GPU]
  Batch --> Parser[Parsing Strategy]
  Parser --> Chunker[Chunking Strategy]
  Chunker --> Embedding[Embedding Model]
  Embedding --> OpenSearch
  Embedding --> Aurora
  Embedding --> Kendra

  Resolver --> DDB[(DynamoDB: sessions/workspaces/documents/apps/agents)]
  Resolver --> AgentDeploy[Agent Deployer Step Functions]
  AgentDeploy --> AgentCore[Bedrock AgentCore Runtime]
  AgentCore --> Gateway[AgentCore Gateway / MCP]
  Gateway --> Tools[MCP Tools / APIs / RAG / OpenDART]

  LCHandler --> Guardrails[Guardrails / Authorization]
  Resolver --> Guardrails
  LCHandler --> Observability[CloudWatch / X-Ray / Phoenix / Evaluation]
```

핵심 구조는 `AxOnMasteryStack`이 인증, 모델, RAG 엔진, 가드레일, API, LangChain interface, Bedrock Agents interface, Agent deployer를 조립하는 방식이다. RAG와 Agent는 독립 구성요소지만 사용자 관점에서는 워크스페이스와 플레이그라운드에서 하나의 경험으로 연결된다.

## 3. 주요 런타임 플로우

### 3.1 일반 채팅 및 RAG 질의 플로우

1. 사용자가 UI에서 애플리케이션, 모델, 워크스페이스, 검색 옵션을 선택하고 질문한다.
2. AppSync mutation이 `sendQuery` 계열 resolver로 전달된다.
3. Resolver는 세션/애플리케이션 정보를 DynamoDB에 기록하고 SNS messages topic에 메시지를 발행한다.
4. 메시지 body의 `direction`, `modelInterface` 필터에 따라 LangChain 또는 Agent interface SQS queue로 라우팅된다.
5. LangChain request handler가 메시지를 소비한다.
6. RAG 옵션이 있으면 `WorkspaceRetriever`가 `genai_core.semantic_search.semantic_search()`를 호출한다.
7. `semantic_search`는 workspace의 engine에 따라 OpenSearch, Aurora PGVector, Kendra, Bedrock KB로 분기한다.
8. 검색 결과는 필요 시 query expansion, reranker, section context expansion, metadata filtering을 거쳐 context로 조립된다.
9. LLM 호출 전후로 Guardrails, 권한 정책, 입력/출력 로깅을 수행한다.
10. 응답은 AppSync subscription을 통해 UI로 스트리밍 또는 단계별 상태 메시지와 함께 전달된다.

구현 핵심:

- SNS/SQS 기반 비동기 처리로 UI와 모델 호출을 분리한다.
- `WorkspaceRetriever`가 LangChain 표준 retriever 역할을 하도록 유지한다.
- 검색 결과의 `chunk_id`, `document_id`, `score`, `path`, `page`, `section`, `content_type`을 보존해 출처와 디버깅을 가능하게 한다.
- 장기 대화에서는 session history를 그대로 누적하지 말고 요약, 최근 대화, 검색 질의 재작성용 정보로 분리한다.

### 3.2 문서 업로드 및 인제스천 플로우

1. 사용자가 워크스페이스를 생성한다.
2. 워크스페이스에는 engine, parsing strategy, chunking strategy, embedding model, search options, metadata extraction option이 저장된다.
3. UI는 presigned URL 또는 업로드 API를 통해 S3 upload bucket에 파일을 업로드한다.
4. S3 object created event가 ingestion SQS queue로 전달된다.
5. Upload handler가 document record를 생성하고 file import Step Functions workflow를 시작한다.
6. Step Functions는 document status를 `processing`으로 변경한다.
7. parsing strategy에 따라 기본 Fargate Batch, RAG-X CPU Batch, RAG-X GPU Batch로 분기한다.
8. Batch job은 파일을 읽고 파싱, 정제, 청킹, 임베딩을 수행한다.
9. 생성된 청크는 workspace engine에 따라 OpenSearch/Aurora/Kendra 등에 저장된다.
10. 성공 시 document status를 `processed`로 변경하고, 실패 시 DLQ/로그/상태를 통해 재처리 가능하게 한다.

구현 핵심:

- 파싱 전략은 `default`, `custom_pdf`, `ragx`처럼 레지스트리 기반으로 확장한다.
- 청킹 전략은 `recursive`, `hierarchical`, `semantic`, `ragx`처럼 독립 전략으로 유지한다.
- 멀티모달 문서는 text chunk와 image/table summary chunk를 분리하되 원본 위치와 source item index를 연결한다.
- GPU 파싱은 비용이 크므로 workspace 또는 document 단위 옵션으로 분기한다.
- 문서 삭제와 워크스페이스 삭제는 Step Functions로 엔진별 삭제를 보장한다.

### 3.3 검색 고도화 플로우

검색은 단일 알고리즘으로 고정하지 않는다. 질의 유형과 데이터셋에 따라 다음 경로를 조합한다.

```mermaid
flowchart LR
  Q[User Query] --> QT[Query Transformation]
  QT --> S[Semantic Search]
  QT --> K[Keyword/BM25 Search]
  S --> H[Hybrid Fusion / RRF]
  K --> H
  H --> R[Reranker]
  R --> CE[Context Expansion]
  CE --> G[Generation with Citations]
  G --> E[Evaluation / Feedback]
```

구현 옵션:

- 기본 검색: semantic top-k
- 키워드 중심 검색: BM25 + field boosting + Nori analyzer
- 하이브리드 검색: semantic 결과와 keyword 결과를 RRF 또는 weighted ensemble로 결합
- 고정밀 검색: 1차 top-n 후보를 reranker cross-encoder로 재순위화
- 고재현 검색: query expansion, multi-query, subquery, HyDE 적용
- RAG-X 문서: section 기반 context expansion 적용

튜닝 기준:

- 단순 FAQ: keyword 또는 semantic 단독으로 시작
- 상품명, 코드명, 고유명사: keyword/BM25 가중치 강화
- 의미 유사 질문: semantic 가중치 강화
- 한국어 복합명사/도메인 용어: Nori 사용자 사전, 동의어, field boosting 검증
- 답변 근거 누락: query expansion 또는 top-k 증가
- 관련 없는 근거 과다: reranker 또는 metadata filter 적용

### 3.4 평가 및 개선 플로우

1. 운영/실습 질의를 수집한다.
2. 대표 질의를 golden dataset으로 선별한다.
3. 문서별 synthetic QA를 생성하거나 사람이 기준 답변을 작성한다.
4. RAGAS 및 커스텀 루브릭으로 검색/응답 품질을 평가한다.
5. 변경 단위별로 베이스라인과 비교한다.
6. 성능 개선 후보를 적용하고 회귀 테스트를 반복한다.

최소 지표:

| 분류 | 지표 | 의미 |
|---|---|---|
| 검색 | Context Precision | 검색된 청크 중 질문과 관련 있는 비율 |
| 검색 | Context Recall | 필요한 근거를 놓치지 않았는지 |
| 생성 | Faithfulness | 답변이 컨텍스트에 근거하는지 |
| 생성 | Answer Relevancy | 답변이 질문 의도에 맞는지 |
| 생성 | Answer Correctness | 기준 답변/사실과 일치하는지 |
| 운영 | Latency | 사용자 체감 응답 시간 |
| 운영 | Cost per Query/Task | 모델/검색/리랭커/파싱 비용 |
| 보안 | Guardrail/Policy Block Rate | 차단율과 오탐/미탐 |
| Agent | Tool Selection Accuracy | 적절한 도구를 골랐는지 |

구현 핵심:

- 평가 스크립트는 모델, 프롬프트, retriever, chunking, parser 버전을 결과와 함께 저장한다.
- UI 사용자 피드백은 RAGAS 점수와 별개로 운영 품질 신호로 저장한다.
- LLM-as-a-Judge는 기준이 흔들릴 수 있으므로 샘플링과 사람 검토 루프를 둔다.

### 3.5 Agentic AI 및 MCP 플로우

Agentic AI는 일반 RAG보다 더 강한 실행 권한을 갖는다. 따라서 도구 등록, 권한, 관측, 실패 제어를 아키텍처에 포함해야 한다.

1. Agent package를 UI 또는 API로 업로드한다.
2. Agent deployer Step Functions가 artifact를 S3에 저장하고 AgentCore Runtime으로 배포한다.
3. agent metadata, runtime mapping, team/subscription 정보가 DynamoDB에 저장된다.
4. Supervisor Agent는 등록된 specialist agents를 tool처럼 호출한다.
5. AgentCore Gateway는 MCP 형태로 tool/API/RAG 기능을 노출한다.
6. 외부 시스템은 발급된 token 또는 STS role을 통해 제한적으로 Agent runtime을 호출한다.

MCP 설계 기준:

- 기능은 우선 Tool로 노출한다. 대부분의 MCP client가 Tools를 가장 안정적으로 지원한다.
- Resources는 파일, 로그, DB schema, 문서 원문처럼 읽기 중심 컨텍스트에 사용한다.
- Prompts는 코드 리뷰, 로그 분석, 문서 요약처럼 반복 가능한 템플릿에 사용한다.
- Roots는 파일 접근 범위를 제한하는데 사용한다.
- Sampling/Elicitation은 client 지원 여부가 제한적이므로 필수 경로로 두지 않는다.

Agent 구현 기준:

- System Prompt는 role, workflow, tool policy, response format, failure policy를 포함한다.
- Tool description은 "언제 사용하고 언제 사용하지 않는지"를 명확히 쓴다.
- ReAct agent는 최대 턴 수, 도구별 timeout, 재시도 횟수, 중단 조건을 가진다.
- Agentic RAG는 단순 질문에는 쓰지 않는다. 복합 질문, 멀티홉, 다중 소스, 재검색이 필요한 경우에만 라우팅한다.
- Multi-Agent는 Workflow, Agents-as-Tools, Swarm을 요구사항별로 조합한다. 핵심 비즈니스 로직은 가능한 Workflow로 고정하고, 동적 부분만 Agent에게 맡긴다.

## 4. 실제 저장소 기준 구성요소 매핑

| 영역 | 주요 파일/모듈 | 역할 |
|---|---|---|
| 최상위 CDK 조립 | `lib/ax-on-mastery-stack.ts` | Shared, Authentication, Models, RagEngines, Guardrails, ChatBotApi, LangChainInterface, BedrockAgentsInterface, AgentStackWrapper 조립 |
| API 계층 | `lib/chatbot-api/index.ts` | AppSync, WAF, resolver Lambda, realtime backend, sessions/applications/files buckets 구성 |
| RAG 엔진 | `lib/rag-engines/index.ts` | Aurora PGVector, OpenSearch, Kendra, SageMaker RAG models, DataImport, Workspaces 구성 |
| 문서 인제스천 | `lib/rag-engines/data-import/index.ts` | S3 upload/processing bucket, ingestion queue, upload handler, file import workflow, web crawling workflow 구성 |
| 파일 인제스천 workflow | `lib/rag-engines/data-import/file-import-workflow.ts` | parsing strategy에 따라 Fargate/RAG-X CPU/RAG-X GPU Batch job 분기 |
| 워크스페이스 관리 | `lib/rag-engines/workspaces/index.ts` | delete workspace/document workflow 구성 |
| Batch job | `src/batch-jobs/file-import-batch-job/file_import_job_main.py` | 파싱, 청킹, 임베딩, 벡터 저장 실행 진입점 |
| Python SDK | `src/lambda/python-sdk/python/genai_core` | workspace, document, chunk, embedding, search, guardrails, sessions, agents 공통 로직 |
| 검색 분기 | `src/lambda/python-sdk/python/genai_core/semantic_search.py` | workspace engine에 따라 Aurora/OpenSearch/Kendra/Bedrock KB 검색 호출 |
| LangChain retriever | `src/lambda/python-sdk/python/genai_core/langchain/workspace_retriever.py` | LangChain BaseRetriever로 workspace 검색 결과를 Document로 변환 |
| Query expansion | `src/lambda/python-sdk/python/genai_core/langchain/query_transformation.py` | LLM 기반 query expansion |
| Parsing registry | `src/lambda/python-sdk/python/genai_core/parsing/parsing_strategies` | default/custom_pdf/ragx 파싱 전략 확장 지점 |
| Chunking registry | `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies` | recursive/hierarchical/semantic/ragx 청킹 전략 확장 지점 |
| 모델 인터페이스 | `lib/model-interfaces/langchain/index.ts` | SQS message를 받아 Bedrock/SageMaker/RAG/Guardrails와 연결하는 Lambda 구성 |
| Agent 배포 | `lib/agent-stack/agent-stack.ts`, `lib/agent-stack/index.ts` | AgentCore Runtime 배포, Gateway, team, token, supervisor agent 구성 |
| 보안 확장 | `lib/guardrails`, `lib/security-addons` | Bedrock/Internal Guardrails, AVP 등 보안 기능 |

## 5. 데이터 모델 설계

현재 저장소는 DynamoDB 중심의 메타데이터와 S3/Vector Store 중심의 본문 저장을 사용한다.

### 5.1 Workspace

워크스페이스는 RAG 실험과 운영 격리의 기본 단위다.

권장 필드:

- `workspace_id`
- `name`, `description`
- `engine`: `opensearch`, `aurora`, `kendra`, `bedrock_kb`
- `embedding_model`, `embedding_dimension`, `embedding_version`
- `parsing_strategy`: `default`, `custom_pdf`, `ragx`
- `chunking_strategy`: `recursive`, `hierarchical`, `semantic`, `ragx`
- `chunking_params`: chunk size, overlap, parent size 등
- `search_config`: top-k, hybrid weight, reranker enabled, query expansion count
- `extract_metadata`, `expand_context`
- `owner`, `tenant`, `access_policy`
- `status`: creating, ready, deleting, failed
- `created_at`, `updated_at`

### 5.2 Document

문서 레코드는 파일 처리 상태와 원본 위치를 추적한다.

권장 필드:

- `workspace_id`, `document_id`
- `source_type`: file, website, rss, api
- `input_bucket`, `input_object_key`
- `processing_bucket`, `processing_object_key`
- `content_type`, `file_type`, `size`
- `status`: uploaded, processing, processed, failed, deleted
- `parsing_strategy`, `parser_version`
- `error_code`, `error_message`, `retry_count`
- `created_at`, `processed_at`

### 5.3 Chunk

청크는 Vector Store와 검색 결과의 최소 단위다.

권장 필드:

- `chunk_id`, `workspace_id`, `document_id`
- `document_sub_id`, `document_type`, `document_sub_type`
- `content`
- `content_complement`: 메타데이터 보강 또는 멀티모달 요약
- `content_type`: text, table, image
- `embedding`
- `metadata`: page, section, heading, item_idx, source_item_idxs, path, title
- `score`: 검색 시점 계산값
- `is_ai_generated`: table/image summary 여부

### 5.4 Session/Application/Agent

- Session: user_id, session_id, messages, selected model, selected app, workspace refs
- Application: prompt, model config, workspace binding, guardrail policy, access policy
- Agent: agent_id, artifact path, runtime arn, status, owner, team, tool permissions
- Team/Subscription: agent catalog, team membership, token denylist, external invocation policy

## 6. 구현 단계별 방안

### Phase 0 - 환경과 배포 기준 정리

목표:

- 실습/개발/운영 배포 기준을 분리한다.
- SageMaker 포함 배포와 제외 배포를 명확히 구분한다.
- 리전, 모델 접근 권한, API key, secret, quota를 사전에 검증한다.

구현 작업:

- `bin/config-*.json` 기준으로 feature flag 정리
- Bedrock model access, SageMaker quota, OpenSearch capacity, AgentCore region 확인
- Secrets Manager에 OpenAI/API key/OpenDART/Policy store 관련 secret 등록
- `npm ci`, `npm run build`, `npm run deploy` 기준 검증
- `retainOnDelete`, log retention, advanced monitoring 옵션 정리

완료 기준:

- CDK synth/build 성공
- 필수 SSM/Secrets/Quota 체크리스트 완료
- 배포 방식 문서화

### Phase 1 - Core Platform 구축

목표:

- 사용자 인증, UI, AppSync API, 세션 저장, 실시간 메시징을 구성한다.

구현 작업:

- Cognito User Pool 구성
- React UI를 S3/CloudFront로 배포
- AppSync GraphQL API와 Lambda resolver 구성
- Sessions/Application/DynamoDB tables 구성
- SNS/SQS 기반 messages topic과 realtime response path 구성
- WAF rate limit 적용

완료 기준:

- 로그인 후 플레이그라운드 접근 가능
- 모델 선택 후 non-RAG 질문 응답 가능
- AppSync subscription으로 응답 상태와 최종 답변 수신 가능

### Phase 2 - RAG Workspace와 문서 인제스천 구현

목표:

- 워크스페이스 생성, 문서 업로드, 파싱/청킹/임베딩/인덱싱이 end-to-end로 동작하게 한다.

구현 작업:

- Workspaces API 구현 및 UI 연결
- Upload bucket, processing bucket, ingestion queue, DLQ 구성
- Upload handler에서 S3 event를 document record와 Step Functions로 연결
- File Import Workflow에서 parsing strategy별 Batch job 분기
- Batch job에서 parser registry와 chunking registry 사용
- OpenSearch/Aurora/Kendra engine별 writer 구현
- 문서 처리 status와 실패 원인 표시

완료 기준:

- PDF/문서 업로드 후 workspace status ready
- document status processed/failed 추적 가능
- 검색 인덱스에 chunk 저장 확인
- 실패 문서 재처리 가능

### Phase 3 - Retrieval 및 Generation 구현

목표:

- workspace 기반 RAG 질의, 출처 표기, context assembly가 안정적으로 동작하게 한다.

구현 작업:

- `semantic_search` engine 분기 유지
- `WorkspaceRetriever`에서 검색 결과를 LangChain `Document`로 변환
- source metadata 표준화
- prompt template에 context, citation rule, unknown handling 추가
- conversation history와 retrieval query rewrite 분리
- streaming/status callback을 UI에 표시

완료 기준:

- 워크스페이스 선택 후 문서 기반 답변 생성
- 답변에 출처 문서와 page/section 정보 표시
- workspace engine이 달라도 동일한 UI/API 경험 제공

### Phase 4 - Advanced RAG 구현

목표:

- 검색 품질을 하이브리드, 리랭커, 쿼리 확장, 메타데이터 기반으로 개선한다.

구현 작업:

- OpenSearch BM25 검색 API와 semantic k-NN 검색 API 분리
- RRF 또는 weighted ensemble 구현
- Nori analyzer, 사용자 사전, synonym 설정을 workspace 옵션화
- reranker model endpoint 또는 Bedrock/SageMaker cross encoder 연결
- query expansion 결과 flatten/dedup
- metadata filter UI/API 추가
- RAG-X section context expansion 적용

완료 기준:

- semantic/keyword/hybrid 검색 결과 비교 가능
- 가중치와 top-k를 바꿔 평가 가능
- reranker 적용 전후 지표 비교 가능
- 한국어 도메인 용어 검색 회귀 테스트 통과

### Phase 5 - Evaluation/Observability 구현

목표:

- 모델/검색/프롬프트 변경을 정량적으로 비교하고 운영 문제를 추적한다.

구현 작업:

- RAGAS 평가 스크립트와 dataset schema 표준화
- user feedback bucket/table 저장
- Phoenix 또는 OpenTelemetry 기반 tracing 구성
- CloudWatch log fields 표준화: request_id, session_id, workspace_id, model_id, latency, cost estimate
- 검색 결과, reranker 결과, final context, final answer를 debug mode에서 저장
- baseline report 생성

완료 기준:

- 특정 workspace에 대해 평가 리포트 생성
- 변경 전후 context precision/faithfulness/latency 비교 가능
- Agent tool call trace 확인 가능

### Phase 6 - Security/Governance 구현

목표:

- LLM과 Agent가 직접 권한 판단을 하지 않도록 결정적 통제를 배치한다.

구현 작업:

- Cognito group/role 기반 UI/API 접근 제어
- workspace/document/application 단위 권한 모델 정의
- Bedrock Guardrails 및 internal guardrails Lambda 적용
- PII redaction, denied topics, jailbreak/prompt injection 검사
- OpenDART/외부 API tool 호출 전 policy store 검증
- CloudTrail, application audit log, tool invocation log 저장
- Secrets Manager 기반 API key 관리
- WAF rate limit과 request size 제한

완료 기준:

- 일반 사용자가 admin-only tool/API 실행 불가
- Guardrails 차단 케이스 테스트 통과
- 권한 우회 실습 시나리오가 결정적 정책으로 차단됨
- 감사 로그로 누가 어떤 tool/document에 접근했는지 추적 가능

### Phase 7 - Fine-Tuning 및 Custom Model Serving

목표:

- RAG로 해결하기 어려운 스타일, 출력 형식, 도메인 응답 패턴을 LoRA/QLoRA로 개선한다.

구현 작업:

- 파인튜닝 필요성 판단 기준 수립
- train/test/eval dataset 분리
- SDXL LoRA 또는 Qwen3 QLoRA 학습 스크립트 운영화
- vLLM serving endpoint 구성
- LoRA adapter registry와 model version 관리
- base model vs fine-tuned model 평가
- 비용과 GPU 자원 삭제 자동화

완료 기준:

- 동일 평가셋에서 base/fine-tuned 모델 비교 가능
- adapter 버전별 배포/롤백 가능
- 모델 serving 비용과 사용량 추적 가능

### Phase 8 - AgentCore, Agentic RAG, MCP 구현

목표:

- Tool-using Agent와 Multi-Agent를 운영 가능한 배포 단위로 만든다.

구현 작업:

- Agent package format 정의
- Agent upload API와 artifact bucket 연결
- Agent deployer Step Functions 구현
- AgentCore Runtime 배포 및 runtime mapping 저장
- Supervisor Agent 배포
- AgentCore Gateway/MCP endpoint 구성
- 내부 RAG, OpenDART, 계산기, 웹 검색, DB query tool을 MCP tool로 제공
- team/catalog/subscription/token denylist 구현
- Agentic RAG template 제공

완료 기준:

- UI에서 Agent 업로드 후 AgentCore Runtime 배포 가능
- Supervisor가 specialist agent를 tool처럼 호출 가능
- MCP Inspector/CLI/n8n에서 MCP tool 호출 가능
- Agentic RAG가 workspace/web routing을 수행하고 trace를 남김

### Phase 9 - Harness Engineering 및 운영 자동화

목표:

- Agent의 장기 실행, 실패, 비용, 보안 리스크를 제어한다.

구현 작업:

- TurnTracker, timeout, max retry, circuit breaker 적용
- dangerous tool/path/command 차단
- HITL approval policy 구현
- cost tracker와 per-task budget 적용
- Generator/Verifier 분리 패턴 제공
- regression detection과 automatic rollback 또는 escalation 구현
- CI/CD에서 lint/test/typecheck/eval gate 구성
- 운영 runbook과 handover checklist 작성

완료 기준:

- Agent 반복/비용 폭주가 자동 차단됨
- 위험 tool은 사람 승인 없이는 실행되지 않음
- 배포 전 평가/테스트 gate 실패 시 릴리스 차단
- 운영자가 trace와 audit log로 실패 원인을 재현 가능

## 7. 핵심 아키텍처 의사결정

### 7.1 Vector Store 선택

| 선택지 | 장점 | 단점 | 권장 사용 |
|---|---|---|---|
| OpenSearch | BM25 + vector hybrid, Nori, 운영 디버깅, 필드 부스팅 | 매핑/분석기 설계 필요 | 기본 권장 |
| Aurora PGVector | RDB 친화, SQL 조합, 트랜잭션 | 대규모 ANN/하이브리드 최적화 한계 | 정형 데이터 결합, 소규모/중간 규모 |
| Kendra | 엔터프라이즈 검색 기능, 커넥터 | 세부 튜닝 자유도 낮음 | 빠른 엔터프라이즈 검색 PoC |
| Bedrock KB | 관리형 RAG 단순화 | 커스텀 파이프라인 제어 제한 | 단순 운영형 RAG |
| Neo4j/GraphRAG | 관계 기반 멀티홉 | 구축/운영 복잡도 | 관계 추론이 핵심인 도메인 |

권장 기본값은 OpenSearch다. 교육의 핵심인 한국어 검색, BM25, Nori, vector k-NN, hybrid, debug를 모두 다룰 수 있기 때문이다.

### 7.2 파싱 전략 선택

| 문서 유형 | 권장 전략 |
|---|---|
| 일반 텍스트 PDF | default parser + recursive/hierarchical chunking |
| 복잡한 레이아웃 PDF | custom_pdf 또는 RAG-X parser |
| 스캔 PDF/이미지 문서 | OCR/VLM parser |
| 표/이미지 중심 문서 | RAG-X + multimodal summary chunk |
| 대량 문서 | CPU batch 우선, 품질 필요 문서만 GPU parser |
| 보안 민감 문서 | VPC/SageMaker private endpoint 또는 사내 parser 우선 |

### 7.3 Traditional RAG vs Agentic RAG

| 기준 | Traditional RAG | Agentic RAG |
|---|---|---|
| 질문 유형 | 단순, FAQ, 단일 문서 | 복합, 멀티홉, 다중 소스 |
| 지연 시간 | 낮음 | 높음 |
| 비용 | 낮음 | 높음 |
| 예측 가능성 | 높음 | 낮음 |
| 구현 복잡도 | 낮음 | 높음 |
| 권장 위치 | 고객 대면 FAQ, 일반 검색 | 내부 리서치, 분석 업무, 고품질 답변 |

실무 권장안은 hybrid routing이다. 단순 질문은 Traditional RAG로 처리하고, 복합 질문만 Agentic RAG로 승격한다.

### 7.4 Multi-Agent 패턴 선택

| 패턴 | 권장 상황 | 주의점 |
|---|---|---|
| Workflow | 플로우차트로 그릴 수 있는 업무, 감사/규제 중요 | 예상 밖 요청 대응이 약함 |
| Agents-as-Tools | 전문 Agent를 필요할 때 동적 호출 | Orchestrator 단일 장애점 |
| Swarm | 창의적 반복, 자율 협업, 연구/작성 | 비용/지연/디버깅 난도 큼 |
| Hybrid | 실제 운영 대부분 | 핵심 로직은 Workflow로 고정 |

### 7.5 보안 통제 위치

| 통제 | 위치 | 이유 |
|---|---|---|
| 인증 | Cognito/AppSync | 사용자 식별 |
| API 권한 | Resolver/IAM/Policy Store | 모델 이전 결정적 차단 |
| 문서 접근 | Workspace query filter | RAG context 유출 방지 |
| Tool 권한 | Tool gateway/proxy | Agent excessive agency 방지 |
| 콘텐츠 필터 | Guardrails | 유해/민감 응답 방지 |
| 감사 | CloudTrail/App logs/Tool logs | 사후 추적 |
| 비용 제한 | WAF, quota, harness, model routing | 폭주 방지 |

## 8. 비기능 요구사항

### 8.1 보안

- 모든 S3 bucket은 public access block, encryption, enforce SSL을 적용한다.
- Secrets는 Secrets Manager/SSM Parameter Store에 저장한다.
- Lambda와 Batch role은 최소 권한으로 분리한다.
- Agent tool은 사용자 권한과 resource 권한을 매 호출마다 확인한다.
- 프롬프트 주입과 민감정보 유출은 입력, 검색 결과, 출력, tool call boundary에서 다층 방어한다.

### 8.2 확장성

- 문서 처리와 질의 처리는 SQS/Step Functions/Batch로 분리한다.
- 대량 문서 처리에는 DLQ, retry, idempotency key를 둔다.
- OpenSearch index는 workspace 단위 또는 tenant 단위 분리 정책을 정한다.
- Lambda request handler는 provisioned concurrency 옵션을 두고, 장시간 처리는 Batch/Step Functions로 분리한다.

### 8.3 비용

- GPU parser와 fine-tuning 서버는 기본 off, 필요 시에만 on-demand로 사용한다.
- query expansion/reranker/Agentic RAG는 비용과 지연이 증가하므로 routing 조건을 둔다.
- 모델 라우팅을 적용한다. 단순 분류/라우팅은 저비용 모델, 최종 생성/복합 추론은 고성능 모델을 사용한다.
- 평가와 관측 로그는 sampling과 retention policy를 둔다.

### 8.4 관측성

- 모든 요청에 `request_id`, `session_id`, `workspace_id`, `model_id`를 부여한다.
- 검색 결과, 선택된 context, tool call, guardrail decision, final answer를 trace로 연결한다.
- Phoenix/OpenTelemetry 기반 trace와 CloudWatch JSON log를 함께 사용한다.
- 운영 지표는 latency, token usage, estimated cost, failure rate, guardrail block rate, retriever score distribution을 포함한다.

### 8.5 테스트

| 테스트 | 대상 |
|---|---|
| 단위 테스트 | parser, chunker, query transformation, policy decision |
| 통합 테스트 | upload -> batch -> index -> search -> answer |
| 평가 테스트 | RAGAS/golden dataset 회귀 |
| 보안 테스트 | prompt injection, unauthorized document/tool access |
| 부하 테스트 | concurrent chat, large document import |
| Agent 테스트 | tool selection, max turn, timeout, HITL escalation |

## 9. 구현 우선순위 로드맵

### MVP

1. Cognito/AppSync/UI 기반 기본 채팅
2. OpenSearch 기반 workspace와 문서 업로드
3. default/custom PDF parser와 recursive chunking
4. semantic search 기반 RAG 답변과 출처 표기
5. CloudWatch log와 기본 사용자 피드백

### Advanced RAG

1. Nori/BM25 keyword search
2. hybrid search/RRF
3. reranker
4. query expansion
5. RAGAS 평가 자동화
6. RAG-X 멀티모달 파싱과 section expansion

### Enterprise Security

1. workspace/document/application 권한 모델
2. Guardrails catalog와 internal guardrails
3. deterministic authorization for tools
4. audit log와 CloudTrail 연결
5. WAF/rate limit/cost limit

### Agent Platform

1. Agent upload/deploy workflow
2. AgentCore Runtime/Gateway
3. MCP tool server 표준화
4. Agentic RAG template
5. Supervisor/Multi-Agent patterns
6. Harness controls: turn/cost/circuit breaker/HITL

### Operations

1. evaluation gate in CI/CD
2. prompt/model/parser/chunker version registry
3. cost dashboard
4. runbook/handover checklist
5. regression dataset and scheduled evaluation

## 10. 산출물 체크리스트

| 산출물 | 설명 |
|---|---|
| Architecture diagram | 논리/물리 아키텍처 Mermaid 또는 draw.io |
| Deployment guide | config별 배포 절차, SageMaker 포함/제외 기준 |
| Data ingestion guide | 파일 유형, parser, chunker, batch, retry 정책 |
| Search tuning guide | BM25/Nori/hybrid/reranker/query expansion 튜닝 |
| Evaluation guide | golden dataset, RAGAS, custom metric, 보고서 |
| Security model | 인증/인가/Guardrails/tool policy/audit 설계 |
| Agent/MCP guide | agent package, MCP tool schema, runtime deployment |
| Ops runbook | 장애 대응, 비용 관리, 로그/trace 확인, 자원 삭제 |
| Test suite | unit/integration/security/evaluation/agent test |

## 11. 최종 구현 원칙

1. 모델보다 데이터 파이프라인이 먼저다.
2. 검색 품질은 파싱, 청킹, 토큰화, 메타데이터, 평가 루프로 개선한다.
3. LLM에게 권한 판단을 맡기지 않는다.
4. Agent는 반드시 실패한다는 전제로 timeout, turn limit, circuit breaker, HITL을 둔다.
5. 평가 없는 개선은 개선이 아니다. 모든 주요 변경은 golden dataset과 운영 지표로 비교한다.
6. MCP와 AgentCore는 도구 표준화와 배포 단위로 활용하되, 인증/인가/감사/버전 관리를 함께 설계한다.
7. 운영 전환은 문서가 아니라 역량이다. 자주 바뀌는 요소와 안정적인 요소를 분리하고, 재평가 가능한 구조를 만든다.
