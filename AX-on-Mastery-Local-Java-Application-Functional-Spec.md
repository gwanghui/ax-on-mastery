# AX-on-Mastery 로컬 Java 애플리케이션 상세 기능 명세

작성일: 2026-06-14  
기준 문서:

- `AX-on-Mastery-Source-Code-Deep-Dive.md`
- `AX-on-Mastery-Code-Flow-and-Software-Architecture.md`
- `FUNCTION_POINTS.md`
- `docs/documentation/access-control.md`
- `docs/documentation/applications.md`
- `docs/documentation/retriever.md`

이 문서는 AX-on-Mastery를 AWS CDK/Lambda/AppSync 중심 솔루션이 아니라, 로컬 환경에서 실행 가능한 Java 백엔드 애플리케이션으로 재정의할 때 필요한 전체 기능 요구사항과 비기능 요구사항을 정리한다. 사용자의 최신 요청에 따라 직접 구현 계획이나 코드 스캐폴딩은 포함하지 않고, 애플리케이션 기능을 도메인별로 상세하게 정의한다.

## 1. 문서 목적

### 1.1 목표

AX-on-Mastery의 기존 구현은 AWS 관리형 서비스에 강하게 결합되어 있다.

기존 핵심 런타임은 다음 네 가지 백본으로 구성된다.

1. AppSync GraphQL API backbone
2. SNS/SQS realtime model backbone
3. RAG SDK/Batch backbone
4. AgentCore deployment/invocation backbone

로컬 Java 애플리케이션으로 재정의할 때는 위 백본을 그대로 복제하지 않고, 사용자 기능과 데이터 흐름을 유지하면서 로컬 실행 가능한 애플리케이션 구조로 치환한다.

### 1.2 전제

- 백엔드는 Java 애플리케이션이어야 한다.
- 권장 백엔드 스택은 Java 21 + Spring Boot 3.x이다.
- 로컬 환경에서 전체 기능을 실행할 수 있어야 한다.
- AWS 의존 기능은 로컬 대체 기능 또는 어댑터로 분리한다.
- 기존 React UI는 재사용 가능하지만, API 계약은 REST/SSE 중심으로 재정의할 수 있다.
- 기존 GraphQL operation은 기능 도출 기준으로 사용하되, 새 API가 반드시 GraphQL일 필요는 없다.

### 1.3 이 문서에서 말하는 로컬 기능 동등성

로컬 기능 동등성은 기존 AWS 리소스의 1:1 복제가 아니다. 다음 조건을 만족하면 기능 동등으로 본다.

| 기존 기능 | 로컬 기능 동등성 기준 |
|---|---|
| Cognito 인증 | 로컬 사용자/역할/JWT로 동일한 접근 제어 가능 |
| AppSync mutation/query | REST API 또는 internal command로 같은 업무 수행 |
| AppSync subscription | SSE 또는 WebSocket으로 streaming 응답 수신 |
| SNS/SQS fanout | 로컬 event/job dispatcher로 비동기 처리 |
| DynamoDB table | PostgreSQL 테이블로 동일한 상태 관리 |
| S3 object | local filesystem 또는 MinIO object로 동일한 파일 참조 |
| Step Functions/Batch | job table + worker로 동일한 처리 상태 전이 |
| Aurora/OpenSearch vector store | PostgreSQL + pgvector 우선 |
| Bedrock/SageMaker/OpenAI | LLM/Embedding provider adapter |
| AgentCore Runtime | Local Agent Runtime abstraction |

## 2. 규모 측정

### 2.1 기존 시스템 규모

`FUNCTION_POINTS.md` 기준 기존 AX-on-Mastery v5.0.0 규모는 다음과 같다.

| 항목 | 값 |
|---|---:|
| Unadjusted Function Point | 434 FP |
| Value Adjustment Factor | 1.25 |
| Adjusted Function Point | 543 FP |
| 복잡도 | Very High |
| 예상 SLOC | 약 28,779 |
| 예상 공수 | 약 92 개발자-월 |

기존 시스템은 Multi-engine RAG, realtime AI streaming, Agent orchestration, AWS deployment automation을 모두 포함한다.

### 2.2 로컬 Java 애플리케이션 기준 규모 재산정

로컬 Java 버전은 AWS 인프라 배포 기능을 제거하고, 애플리케이션 런타임 기능을 중심으로 재정의한다.

| 기능군 | 기존 복잡도 근거 | 로컬 Java 목표 범위 | FP 추정 |
|---|---|---|---:|
| 인증/권한 | Cognito, 역할별 GraphQL 접근 | local users, roles, JWT, RBAC | 25-35 |
| 모델 관리 | Bedrock/SageMaker/OpenAI catalog | provider/model registry, adapter config | 35-50 |
| 채팅/세션 | sendQuery, receiveMessages, session table | REST command + SSE streaming + session history | 60-85 |
| 애플리케이션 | application CRUD, role assignment, embed | preset chatbot, role-limited access, iframe URL | 35-50 |
| RAG workspace | Aurora/OpenSearch/Kendra/KB workspace | pgvector workspace 중심, pluggable engine interface | 60-90 |
| 문서 관리/인제스트 | file/text/QnA/website/RSS, Batch | local upload, parser, chunker, job status | 80-115 |
| 검색/임베딩/rerank | semantic/hybrid/cross encoder | pgvector search, optional rerank hook | 45-70 |
| Agent 기본 | AgentCore deploy/invoke/team | local agent registry, invoke, team routing | 40-65 |
| Guardrails | Bedrock/internal guardrails | local policy engine, input/output checks | 25-40 |
| 운영/관측성 | CloudWatch dashboard | actuator, metrics, audit, job history | 25-40 |
| **합계** | 543 FP 원본 | 로컬 기능 동등 MVP+ | **430-640** |

로컬 MVP만 구현하면 330-460 FP 수준으로 축소 가능하다. 그러나 사용자가 요청한 “전체적으로 정리” 범위는 기존 기능군 대부분을 포함하므로 문서상 전체 목표 범위는 430-640 FP로 잡는다.

### 2.3 우선순위 레벨

| 레벨 | 의미 | 포함 범위 |
|---|---|---|
| P0 | 로컬 Java 백엔드의 최소 동작 필수 | 인증, 모델, 채팅, 세션, 기본 RAG |
| P1 | 기존 AX-on-Mastery 주요 사용자 가치 | 애플리케이션, 문서 ingest, semantic search, feedback |
| P2 | 고급 RAG/운영 기능 | hybrid search, rerank, RSS/website crawling, guardrails |
| P3 | Agentic/Marketplace 고급 기능 | agent team, catalog, subscription, token, external agent |
| P4 | AWS parity 또는 확장 | OpenSearch, Kendra, Bedrock KB, AgentCore 호환 adapter |

## 3. 사용자와 역할

### 3.1 사용자 유형

| 사용자 | 설명 |
|---|---|
| Admin | 전체 시스템 설정, 사용자/역할/모델/애플리케이션/워크스페이스 관리 |
| Workspace Manager | RAG workspace와 문서, 검색 설정 관리 |
| Developer | 모델/Agent/고급 설정 실험과 개발용 기능 사용 |
| End User | 할당된 애플리케이션 또는 일반 채팅 사용 |
| External Client | SDK/API를 통해 채팅, 검색, Agent 기능을 호출하는 외부 시스템 |

### 3.2 기본 역할

| 역할 | 권한 요약 |
|---|---|
| `admin` | 전체 접근 |
| `workspace_manager` | RAG, 모델 조회, 채팅, 세션 접근. 관리자 애플리케이션 설정 일부 제한 가능 |
| `developer` | 개발/테스트용 Agent, 모델 실험 기능 접근 |
| `user` | 할당된 애플리케이션과 본인 세션 중심 접근 |

### 3.3 역할별 화면 접근

| 화면/기능 | admin | workspace_manager | developer | user |
|---|---:|---:|---:|---:|
| 홈/문서 | 허용 | 허용 | 허용 | 제한 |
| 채팅 플레이그라운드 | 허용 | 허용 | 허용 | 선택 |
| 멀티챗 플레이그라운드 | 허용 | 허용 | 허용 | 제한 |
| 세션 목록 | 허용 | 허용 | 본인 중심 | 본인 중심 |
| 모델 목록 | 허용 | 허용 | 허용 | 제한 |
| RAG 대시보드 | 허용 | 허용 | 조회 가능 | 제한 |
| RAG 워크스페이스 관리 | 허용 | 허용 | 제한 | 제한 |
| 문서 업로드/삭제 | 허용 | 허용 | 제한 | 제한 |
| 애플리케이션 관리 | 허용 | 제한 또는 읽기 | 제한 | 제한 |
| 애플리케이션 사용자 화면 | 허용 | 허용 | 허용 | 허용된 앱만 |
| Agent 관리 | 허용 | 제한 | 허용 | 제한 |
| Guardrails 관리 | 허용 | 읽기 또는 제한 | 읽기 | 제한 |
| 운영/감사 로그 | 허용 | 제한 | 제한 | 제한 |

## 4. 전체 기능 맵

로컬 Java 애플리케이션은 다음 도메인으로 나눈다.

| 도메인 | 목적 |
|---|---|
| Auth & Access Control | 사용자, 역할, JWT, 권한 |
| Model Registry | LLM, embedding, rerank 모델 등록/조회 |
| Chat Runtime | 채팅 요청, streaming 응답, 세션 저장 |
| Application Preset | 사전 구성 챗봇, embed, 역할 기반 노출 |
| Workspace Management | RAG workspace 생성/조회/삭제 |
| Document Management | 문서 등록, 업로드, 삭제, 상태 조회 |
| Ingestion Pipeline | parse, chunk, embedding, vector 저장 |
| Retrieval | semantic/hybrid search, source 반환 |
| Embeddings & Rerank | embedding 계산, passage rerank |
| Agent Runtime | 로컬 agent 등록, 실행, team orchestration |
| Guardrails | 입력/출력 정책 검사 |
| Feedback | 응답 feedback 수집 |
| Admin & Operations | health, metrics, audit, job 관리 |
| Local Storage | 파일 저장, URL 발급, cleanup |
| Integration API | 외부 SDK/API access |

## 5. 기능 요구사항

### 5.1 Auth & Access Control

#### FR-AUTH-001 사용자 로그인

사용자는 이메일 또는 사용자명과 비밀번호로 로그인할 수 있어야 한다.

상세 요구사항:

- 로그인 성공 시 access token과 refresh token을 발급한다.
- access token에는 user id, roles, display name, token expiry가 포함되어야 한다.
- 로그인 실패 시 계정 존재 여부를 노출하지 않는 공통 오류를 반환한다.
- 로컬 개발 모드에서는 seed admin 계정을 제공할 수 있다.

#### FR-AUTH-002 사용자 관리

Admin은 사용자를 생성, 수정, 비활성화, 삭제할 수 있어야 한다.

상세 요구사항:

- 사용자 필드: id, username, email, displayName, status, roles, createdAt, updatedAt.
- 비활성화된 사용자는 로그인할 수 없다.
- 삭제는 물리 삭제보다 비활성화 또는 soft delete를 기본으로 한다.
- 사용자 삭제 시 기존 세션과 감사 로그는 보존한다.

#### FR-AUTH-003 역할 관리

Admin은 역할을 생성하고 사용자에게 할당할 수 있어야 한다.

상세 요구사항:

- 기본 역할은 `admin`, `workspace_manager`, `developer`, `user`이다.
- 커스텀 역할은 애플리케이션 접근 제어에 사용할 수 있다.
- 역할 이름은 영문, 숫자, `_`, `-`만 허용한다.
- 시스템 기본 역할은 삭제할 수 없다.

#### FR-AUTH-004 권한 검사

모든 API는 인증 상태와 역할을 기준으로 접근을 제어해야 한다.

상세 요구사항:

- admin은 모든 기능에 접근한다.
- workspace_manager는 workspace/document/search 관리에 접근한다.
- user는 본인 세션과 할당된 애플리케이션에 접근한다.
- application 호출 시 application에 연결된 roles 중 하나가 있어야 한다.

### 5.2 Model Registry

#### FR-MODEL-001 모델 목록 조회

사용자는 접근 가능한 LLM 모델 목록을 조회할 수 있어야 한다.

상세 요구사항:

- 모델 필드: provider, name, displayName, interfaceType, inputModalities, outputModalities, streamingSupported, ragSupported, enabled.
- interfaceType은 `chat`, `multimodal`, `image`, `video`, `agent`, `gateway` 중 하나로 분류한다.
- 비활성 모델은 admin에게만 표시하거나 명시적으로 제외한다.

#### FR-MODEL-002 모델 등록/수정

Admin은 모델 provider와 모델 설정을 등록할 수 있어야 한다.

상세 요구사항:

- provider 유형: OpenAI-compatible, Ollama, vLLM, Bedrock optional, mock.
- 모델별 기본 maxTokens, temperature, topP, contextWindow를 설정한다.
- API key 또는 endpoint secret은 평문 응답으로 반환하지 않는다.
- 모델 삭제 시 해당 모델을 사용하는 application이 있으면 삭제를 차단하거나 비활성화로 전환한다.

#### FR-MODEL-003 embedding 모델 관리

RAG workspace에서 사용할 embedding 모델을 관리할 수 있어야 한다.

상세 요구사항:

- embedding provider, model, dimensions를 저장한다.
- dimensions는 vector table schema와 일치해야 한다.
- dimensions가 다른 모델로 workspace를 변경하려면 reindex가 필요하다는 상태를 표시한다.

#### FR-MODEL-004 rerank 모델 관리

검색 결과 재정렬에 사용할 cross encoder 또는 rerank 모델을 관리할 수 있어야 한다.

상세 요구사항:

- rerank 모델은 optional이다.
- workspace마다 rerank 사용 여부와 모델을 선택할 수 있다.
- rerank 실패 시 기본 검색 결과를 반환하는 fail-open 정책을 선택할 수 있다.

### 5.3 Chat Runtime

#### FR-CHAT-001 세션 생성

사용자는 채팅 세션을 생성할 수 있어야 한다.

상세 요구사항:

- 세션 필드: id, userId, title, mode, applicationId, workspaceId, createdAt, updatedAt, archived.
- 세션 title은 첫 사용자 메시지 또는 명시 입력으로 생성한다.
- application chat과 playground chat을 구분할 수 있어야 한다.

#### FR-CHAT-002 메시지 전송

사용자는 모델에 메시지를 전송할 수 있어야 한다.

상세 요구사항:

- 입력 데이터: text, sessionId, model provider/name, workspaceId, files, modelKwargs, guardrail flag.
- message validation은 text 길이, 첨부 파일 수, 허용 modality를 검사한다.
- application mode에서는 클라이언트가 model/workspace를 직접 지정하지 않고 application 설정을 사용한다.
- 요청은 즉시 request id를 반환하고, 응답은 SSE stream으로 전달한다.

#### FR-CHAT-003 streaming 응답

사용자는 token 단위 또는 chunk 단위 streaming 응답을 받아야 한다.

상세 요구사항:

- 이벤트 유형: `heartbeat`, `token`, `thinking`, `tool_use`, `final`, `error`.
- token event에는 sequenceNumber가 포함되어야 한다.
- final event는 완성된 content, metadata, usage를 포함한다.
- 클라이언트는 final 이후 도착한 token을 무시할 수 있어야 한다.

#### FR-CHAT-004 세션 히스토리 저장

모든 사용자/AI 메시지는 세션에 저장되어야 한다.

상세 요구사항:

- 사용자 메시지, AI final 응답, metadata, source documents, token usage를 저장한다.
- streaming token 전체를 저장할지 final content만 저장할지는 설정 가능하다.
- 메시지는 createdAt 기준으로 조회된다.
- 세션별 최대 메시지 수 또는 retention policy를 설정할 수 있다.

#### FR-CHAT-005 RAG 기반 응답

workspaceId가 지정된 경우 RAG 검색 결과를 context로 사용해야 한다.

상세 요구사항:

- 검색 결과는 prompt context로 주입된다.
- final metadata에는 source document, chunk id, score, path, title이 포함된다.
- application 설정에서 RAG system prompt를 별도로 지정할 수 있다.
- 사용자가 semantic search off를 요청하면 keyword-only 또는 direct chat으로 처리한다.

#### FR-CHAT-006 파일 첨부

사용자는 이미지, 문서, 비디오 파일을 채팅 메시지에 첨부할 수 있어야 한다.

상세 요구사항:

- 모델의 input modality가 파일 종류를 지원해야 한다.
- 파일 크기와 확장자 제한을 검사한다.
- 로컬 저장소에 업로드한 후 message payload에는 file id만 전달한다.
- provider adapter가 필요할 때 파일 bytes 또는 file URI로 변환한다.

#### FR-CHAT-007 사용자 피드백

사용자는 AI 응답에 feedback을 남길 수 있어야 한다.

상세 요구사항:

- feedback 필드: messageId, rating, reason, comment, createdBy, createdAt.
- 동일 메시지에 대한 중복 feedback 정책을 정의한다.
- admin은 feedback 목록을 조회할 수 있다.

### 5.4 Application Preset

#### FR-APP-001 애플리케이션 생성

Admin은 사전 구성된 챗봇 애플리케이션을 생성할 수 있어야 한다.

상세 요구사항:

- 필드: id, name, description, model, workspace, roles, systemPrompt, systemPromptRag, condensePrompt.
- 모델 파라미터: streaming, maxTokens, temperature, topP, seed.
- 입력 허용 여부: image, document, video.
- guardrails 사용 여부를 설정한다.

#### FR-APP-002 애플리케이션 수정/삭제

Admin은 애플리케이션 설정을 수정하거나 삭제할 수 있어야 한다.

상세 요구사항:

- 수정 시 기존 세션에는 변경 전 설정 snapshot을 유지할 수 있어야 한다.
- 삭제된 application URL은 더 이상 접근할 수 없어야 한다.
- soft delete를 기본으로 하여 audit trail을 보존한다.

#### FR-APP-003 애플리케이션 목록 조회

사용자는 자신에게 허용된 application만 조회할 수 있어야 한다.

상세 요구사항:

- admin/workspace_manager는 전체 또는 관리 가능한 application을 조회한다.
- user는 자신의 roles와 application.roles가 교집합인 application만 조회한다.
- 비활성 application은 일반 사용자에게 보이지 않는다.

#### FR-APP-004 애플리케이션 실행

사용자는 application URL 또는 embed URL을 통해 사전 구성된 챗봇을 사용할 수 있어야 한다.

상세 요구사항:

- applicationId로 chat session을 생성한다.
- model/workspace/system prompt는 application 설정에서 주입된다.
- 사용자가 임의로 model/workspace를 override할 수 없어야 한다.
- iframe embed 시 최소한의 UI chrome만 표시하는 모드를 제공한다.

#### FR-APP-005 embed 지원

외부 웹 페이지에 application chat을 iframe 또는 script 방식으로 임베드할 수 있어야 한다.

상세 요구사항:

- embed URL 형식: `/applications/{applicationId}/embed`.
- allowed origins를 application별로 설정할 수 있다.
- embed mode에서는 권한 정책을 명확히 해야 한다.
  - 내부 사용자용: JWT 필요.
  - 공개 embed: 별도 public token 또는 anonymous session 정책 필요.

### 5.5 Workspace Management

#### FR-WS-001 workspace 생성

workspace_manager 이상은 RAG workspace를 생성할 수 있어야 한다.

상세 요구사항:

- 필드: name, description, engine, embeddingModel, chunkingStrategy, parsingStrategy, hybridSearch, advancedRag, extractMetadata.
- 로컬 MVP engine은 `pgvector`이다.
- `opensearch`, `kendra`, `bedrock_kb`, `neo4j`는 확장 engine으로 정의하되 기본 구현 범위에서는 optional이다.
- 생성 시 embedding model dimensions와 vector schema compatibility를 검증한다.

#### FR-WS-002 workspace 조회

사용자는 권한에 따라 workspace 목록과 상세 정보를 조회할 수 있어야 한다.

상세 요구사항:

- 목록에는 status, documentCount, chunkCount, sizeBytes, updatedAt이 포함된다.
- 상세에는 parsing/chunking/search 설정이 포함된다.
- user role은 application에 연결된 workspace만 간접 사용 가능하고 직접 관리 화면은 제한한다.

#### FR-WS-003 workspace 삭제

workspace_manager 이상은 workspace를 삭제할 수 있어야 한다.

상세 요구사항:

- 삭제 가능한 상태: ready, error.
- processing 중인 문서가 있으면 삭제를 차단하거나 cancel 후 삭제한다.
- 삭제 시 documents, chunks, stored files, jobs를 정리한다.
- 삭제 전 application이 참조 중이면 경고 또는 차단한다.

#### FR-WS-004 workspace 상태 관리

workspace는 명확한 상태를 가져야 한다.

상태:

| 상태 | 의미 |
|---|---|
| `submitted` | 생성 요청 접수 |
| `creating` | index/table 준비 중 |
| `ready` | 검색 가능 |
| `updating` | 설정 변경 또는 reindex 중 |
| `error` | 생성/처리 실패 |
| `deleting` | 삭제 중 |

### 5.6 Document Management

#### FR-DOC-001 파일 문서 등록

사용자는 workspace에 파일 문서를 등록할 수 있어야 한다.

상세 요구사항:

- 파일 등록은 metadata 생성과 파일 업로드를 분리한다.
- 지원 확장자: pdf, txt, md, docx, csv, html.
- RAG-X 확장에서는 image/table/formula가 포함된 PDF를 별도 처리 대상으로 분류할 수 있다.
- 같은 path 파일 재업로드 시 기존 document를 재처리하거나 새 version을 만든다.

#### FR-DOC-002 텍스트 문서 등록

사용자는 text content를 직접 입력해 문서로 등록할 수 있어야 한다.

상세 요구사항:

- title과 content가 필수이다.
- content는 local storage에 저장하고 ingest job을 생성한다.
- 기존 text document와 중복 처리 정책을 정의한다.

#### FR-DOC-003 QnA 문서 등록

사용자는 질문/답변 쌍을 문서로 등록할 수 있어야 한다.

상세 요구사항:

- question과 answer가 필수이다.
- QnA는 batch parsing 없이 바로 chunk 저장할 수 있다.
- 검색 content는 question 중심, generation context는 answer 중심으로 구성할 수 있다.

#### FR-DOC-004 웹사이트 등록

사용자는 웹 URL을 등록해 웹 콘텐츠를 수집할 수 있어야 한다.

상세 요구사항:

- URL scheme은 http/https만 허용한다.
- localhost, private IP, link-local, internal hostname은 기본 차단한다.
- followLinks, limit, contentTypes를 지정할 수 있다.
- sitemap URL은 followLinks를 비활성화하고 sitemap URL 목록을 따른다.

#### FR-DOC-005 RSS feed 등록

사용자는 RSS feed를 등록해 post를 문서로 수집할 수 있어야 한다.

상세 요구사항:

- feed URL 검증은 website URL 검증과 동일한 보안 정책을 따른다.
- feed 문서는 enabled/disabled 상태를 가진다.
- lastCheckedAt을 저장한다.
- post는 parent feed document 아래 sub-document로 저장한다.

#### FR-DOC-006 문서 목록/상세 조회

사용자는 workspace 문서 목록과 상세 상태를 조회할 수 있어야 한다.

상세 요구사항:

- 목록 필드: documentId, type, subtype, title, path, status, vectors, sizeBytes, processingTime, updatedAt.
- type별 paging과 정렬을 지원한다.
- RSS post는 parent feed 기준으로 조회할 수 있어야 한다.

#### FR-DOC-007 문서 삭제

workspace_manager 이상은 문서를 삭제할 수 있어야 한다.

상세 요구사항:

- 삭제 가능한 상태: processed, error, enabled.
- processing 상태 문서는 cancel 후 삭제해야 한다.
- 삭제 시 chunks, embeddings, local files, sub-documents를 정리한다.
- workspace counters를 갱신한다.

### 5.7 Ingestion Pipeline

#### FR-ING-001 ingest job 생성

문서 등록 후 ingest job이 생성되어야 한다.

상세 요구사항:

- job 필드: id, workspaceId, documentId, type, status, attempt, progress, error, startedAt, finishedAt.
- job type: file_import, website_crawl, rss_ingest, reindex, delete_document.
- 같은 document에 active job이 있으면 중복 실행을 막는다.

#### FR-ING-002 parsing

ingest worker는 문서에서 text 또는 structured content를 추출해야 한다.

상세 요구사항:

- 기본 parser: txt, md, html, csv, pdf text extraction.
- docx parser는 선택 구현 또는 external library로 정의한다.
- parser result는 raw text와 metadata를 포함한다.
- RAG-X 수준 parser는 확장 기능으로 image/table/page/section metadata를 포함한다.

#### FR-ING-003 chunking

파싱된 content는 workspace chunking strategy에 따라 chunk로 나뉘어야 한다.

지원 전략:

| 전략 | 설명 | 우선순위 |
|---|---|---:|
| recursive | 길이/overlap 기반 기본 chunking | P0 |
| semantic | 의미 단위 분할 | P2 |
| hierarchical | parent-child chunk | P2 |
| ragx | multimodal structured chunk | P3 |

#### FR-ING-004 embedding 생성

각 chunk는 embedding vector로 변환되어야 한다.

상세 요구사항:

- embedding provider adapter를 통해 호출한다.
- 실패 시 job retry를 수행한다.
- provider rate limit을 고려해 batch size를 조정할 수 있어야 한다.
- chunk text가 token limit을 초과하면 split 또는 summarization 정책을 적용한다.

#### FR-ING-005 vector 저장

chunk와 embedding은 vector store에 저장되어야 한다.

로컬 MVP 기준:

- PostgreSQL `document_chunks` 테이블에 content, metadata, embedding을 저장한다.
- pgvector index를 사용한다.
- workspaceId와 documentId 기준으로 삭제/재처리가 가능해야 한다.

#### FR-ING-006 job retry와 실패 처리

ingest job은 실패 시 재시도할 수 있어야 한다.

상세 요구사항:

- retry count와 lastError를 저장한다.
- 최대 retry 초과 시 document status를 error로 변경한다.
- 사용자는 error reason을 조회할 수 있다.
- error 문서는 재처리할 수 있다.

### 5.8 Retrieval

#### FR-RET-001 semantic search

사용자는 workspace에서 semantic search를 수행할 수 있어야 한다.

상세 요구사항:

- 입력: workspaceId, query, limit, fullResponse, filters.
- query embedding을 생성한다.
- pgvector similarity search를 수행한다.
- 결과에는 chunkId, documentId, title, path, content, score, metadata가 포함된다.

#### FR-RET-002 hybrid search

workspace가 hybridSearch를 활성화한 경우 vector search와 keyword search를 결합해야 한다.

상세 요구사항:

- PostgreSQL full text search를 사용할 수 있다.
- vector result와 keyword result를 chunkId 기준 병합한다.
- RRF 또는 configurable merge strategy를 사용한다.
- fullResponse에서는 vector score와 keyword score를 모두 반환한다.

#### FR-RET-003 rerank

rerank 모델이 설정된 경우 검색 결과를 재정렬할 수 있어야 한다.

상세 요구사항:

- query와 passage list를 rerank provider에 전달한다.
- rerank score로 결과를 정렬한다.
- rerank 실패 시 기본 검색 결과를 반환할 수 있다.

#### FR-RET-004 context expansion

RAG-X 또는 hierarchical chunking에서는 검색된 chunk 주변 context를 확장할 수 있어야 한다.

상세 요구사항:

- section id 또는 parent chunk id 기준으로 관련 chunk를 추가 조회한다.
- 확장 context는 최대 문자 수 제한을 가진다.
- source metadata에는 원본 hit와 확장 chunk를 구분한다.

### 5.9 Embeddings & Rerank API

#### FR-EMB-001 embedding 계산 API

관리자는 임의 passage list에 대한 embedding을 계산할 수 있어야 한다.

상세 요구사항:

- provider, model, passages, task를 입력받는다.
- task는 store/retrieve로 구분한다.
- passage별 vector를 반환한다.
- 운영 모드에서는 호출량 제한이 필요하다.

#### FR-EMB-002 passage rank API

관리자는 query와 passage list를 입력해 rerank score를 계산할 수 있어야 한다.

상세 요구사항:

- provider/model/reference/passages를 입력받는다.
- passage별 score와 원문을 반환한다.
- 검색 품질 테스트와 디버깅 용도이다.

### 5.10 Agent Runtime

#### FR-AGT-001 agent 등록

developer 이상은 로컬 agent를 등록할 수 있어야 한다.

상세 요구사항:

- 필드: agentId, name, description, ownerId, runtimeType, endpoint, status, version.
- runtimeType은 local_process, http_endpoint, java_plugin, mock 중 하나로 시작한다.
- AgentCore 배포 기능은 로컬 MVP에서는 external adapter로만 정의한다.

#### FR-AGT-002 agent 실행

사용자는 권한이 있는 agent를 실행할 수 있어야 한다.

상세 요구사항:

- 입력: prompt, sessionId, workspaceId, model hint, context.
- 출력은 chat streaming event와 동일한 event model을 사용한다.
- agent 실행 중 thinking/tool_use event를 보낼 수 있다.
- timeout과 max chain depth를 설정한다.

#### FR-AGT-003 agent team

developer 이상은 여러 agent를 team으로 묶을 수 있어야 한다.

상세 요구사항:

- team 필드: teamId, name, description, supervisorPrompt, memberAgents.
- team invoke는 supervisor routing을 통해 각 agent를 호출한다.
- 로컬 MVP에서는 간단한 sequential routing으로 시작할 수 있다.

#### FR-AGT-004 agent catalog

agent를 catalog에 공개하고 사용 신청할 수 있어야 한다.

상세 요구사항:

- catalog card: title, description, owner, tags, status, accessPolicy.
- subscription status: pending, approved, rejected, revoked.
- P3 범위로 두며 MVP 필수는 아니다.

### 5.11 Guardrails

#### FR-GRD-001 policy catalog

관리자는 guardrail policy 목록을 조회할 수 있어야 한다.

상세 요구사항:

- policy 필드: name, displayName, description, source, enabled.
- 기본 policy: banned words, PII masking, prompt injection heuristic, output length policy.

#### FR-GRD-002 input guardrail

모델 호출 전 사용자 입력을 검사할 수 있어야 한다.

상세 요구사항:

- 차단, 경고, masking, pass 결과를 반환한다.
- 차단된 요청은 모델 provider로 전달하지 않는다.
- audit event를 남긴다.

#### FR-GRD-003 output guardrail

모델 응답 후 출력 내용을 검사할 수 있어야 한다.

상세 요구사항:

- final response 전 검사를 수행한다.
- masking이 발생하면 사용자는 masking된 응답만 받는다.
- fail-open/fail-closed 정책을 시스템 설정으로 둔다.

### 5.12 Admin & Operations

#### FR-OPS-001 health check

시스템 health를 조회할 수 있어야 한다.

상세 요구사항:

- app status, DB status, vector extension status, storage status, LLM provider status를 포함한다.
- readiness와 liveness를 구분한다.

#### FR-OPS-002 job 관리

관리자는 ingest/job 목록과 상태를 조회하고 재시도/취소할 수 있어야 한다.

상세 요구사항:

- job type/status/createdAt/workspaceId/documentId로 필터링한다.
- failed job은 error stack summary를 제공한다.
- running job cancel은 cooperative cancellation으로 처리한다.

#### FR-OPS-003 감사 로그

중요한 작업은 audit event로 기록되어야 한다.

대상 작업:

- 로그인 성공/실패
- 사용자/역할 변경
- 모델 설정 변경
- application 생성/수정/삭제
- workspace 생성/삭제
- 문서 업로드/삭제
- guardrail 차단
- agent 실행

#### FR-OPS-004 설정 관리

관리자는 시스템 설정을 조회하고 일부 수정할 수 있어야 한다.

설정 예:

- default model
- default embedding model
- upload limit
- retention days
- streaming timeout
- job retry count
- guardrail fail policy

## 6. 비기능 요구사항

### 6.1 로컬 실행성

| ID | 요구사항 |
|---|---|
| NFR-LOCAL-001 | 백엔드는 Java 애플리케이션으로 실행되어야 한다. |
| NFR-LOCAL-002 | 필수 외부 의존성은 Docker Compose로 실행 가능해야 한다. |
| NFR-LOCAL-003 | 기본 로컬 구성은 PostgreSQL + pgvector + local filesystem으로 충분해야 한다. |
| NFR-LOCAL-004 | OpenAI-compatible/Ollama/vLLM provider 중 하나만 있어도 채팅 기능을 검증할 수 있어야 한다. |
| NFR-LOCAL-005 | AWS 계정 없이 core 기능을 실행할 수 있어야 한다. |

### 6.2 성능

| ID | 목표 |
|---|---|
| NFR-PERF-001 | 일반 채팅 요청의 첫 streaming event p95 3초 이내 |
| NFR-PERF-002 | semantic search p95 1초 이내, 10만 chunk 이하 기준 |
| NFR-PERF-003 | 파일 ingest는 비동기 처리하며 API 요청은 2초 이내 job id 반환 |
| NFR-PERF-004 | SSE connection은 idle heartbeat를 제공한다. |
| NFR-PERF-005 | 동시 채팅 20개, 동시 ingest 3개를 로컬 개발 환경 목표치로 둔다. |

### 6.3 신뢰성

| ID | 요구사항 |
|---|---|
| NFR-REL-001 | ingest job은 재시도 가능해야 한다. |
| NFR-REL-002 | document reprocess는 기존 chunk를 안전하게 replace해야 한다. |
| NFR-REL-003 | model provider 장애 시 사용자에게 일반화된 오류를 반환하고 상세 오류는 로그에 남긴다. |
| NFR-REL-004 | SSE stream 중단 시 final 상태를 세션에서 확인할 수 있어야 한다. |
| NFR-REL-005 | application 설정 변경은 진행 중 세션을 깨지 않아야 한다. |

### 6.4 보안

| ID | 요구사항 |
|---|---|
| NFR-SEC-001 | 모든 관리 API는 JWT 인증을 요구한다. |
| NFR-SEC-002 | RBAC는 서버에서 강제되어야 한다. |
| NFR-SEC-003 | 파일 업로드는 크기, 확장자, MIME, path traversal을 검증한다. |
| NFR-SEC-004 | website/RSS crawling은 private network target을 차단한다. |
| NFR-SEC-005 | API key와 provider secret은 응답에 노출하지 않는다. |
| NFR-SEC-006 | prompt/input/output guardrail 결과를 audit에 남긴다. |
| NFR-SEC-007 | RAG source metadata는 권한 정책에 따라 숨길 수 있어야 한다. |

### 6.5 관측성

| ID | 요구사항 |
|---|---|
| NFR-OBS-001 | structured JSON log를 지원한다. |
| NFR-OBS-002 | requestId/sessionId/jobId/workspaceId를 로그 correlation id로 사용한다. |
| NFR-OBS-003 | Spring Actuator health/metrics endpoint를 제공한다. |
| NFR-OBS-004 | LLM token usage와 latency를 기록한다. |
| NFR-OBS-005 | ingest 단계별 처리 시간을 저장한다. |

### 6.6 유지보수성

| ID | 요구사항 |
|---|---|
| NFR-MAINT-001 | LLM, embedding, vector store, storage, agent runtime은 port/interface로 분리한다. |
| NFR-MAINT-002 | AWS 서비스명은 core domain에 직접 등장하지 않아야 한다. |
| NFR-MAINT-003 | parser/chunker/search strategy는 registry 구조로 확장 가능해야 한다. |
| NFR-MAINT-004 | 도메인별 패키지는 auth, chat, rag, document, agent 등 책임 단위로 나눈다. |
| NFR-MAINT-005 | API DTO와 persistence entity를 분리한다. |

### 6.7 테스트 가능성

| ID | 요구사항 |
|---|---|
| NFR-TEST-001 | 핵심 service는 unit test 가능해야 한다. |
| NFR-TEST-002 | PostgreSQL/pgvector 통합 테스트는 Testcontainers로 검증 가능해야 한다. |
| NFR-TEST-003 | LLM provider는 mock adapter로 대체 가능해야 한다. |
| NFR-TEST-004 | ingest pipeline은 작은 fixture 문서로 end-to-end 테스트 가능해야 한다. |
| NFR-TEST-005 | 권한 matrix는 API test로 검증해야 한다. |

## 7. 로컬 Java 애플리케이션 도메인 구조

### 7.1 권장 패키지 구조

```text
axonmastery/
  auth/
  users/
  roles/
  models/
  chat/
  applications/
  workspaces/
  documents/
  ingest/
  parsing/
  chunking/
  embeddings/
  retrieval/
  vectorstore/
  llm/
  agents/
  guardrails/
  files/
  jobs/
  audit/
  operations/
  shared/
```

### 7.2 주요 포트

| Port | 목적 |
|---|---|
| `LlmClientPort` | chat completion, streaming completion |
| `EmbeddingClientPort` | text embedding 생성 |
| `RerankClientPort` | passage rerank |
| `VectorStorePort` | chunk 저장, 삭제, vector search |
| `ObjectStoragePort` | 파일 저장, 읽기, URL 생성 |
| `JobQueuePort` | ingest job 생성/상태 전이 |
| `ParserPort` | 파일/text parsing |
| `ChunkingStrategy` | content chunking |
| `GuardrailPolicyPort` | input/output validation |
| `AgentRuntimePort` | agent invoke |

## 8. 데이터 요구사항

### 8.1 핵심 엔티티

| Entity | 주요 필드 |
|---|---|
| User | id, username, email, displayName, status |
| Role | id, name, description, systemRole |
| Model | id, provider, name, interfaceType, modalities, enabled |
| Application | id, name, modelId, workspaceId, prompts, roles, settings |
| ChatSession | id, userId, applicationId, workspaceId, title, status |
| ChatMessage | id, sessionId, role, content, metadata, usage |
| Workspace | id, name, engine, embeddingModel, strategies, status |
| Document | id, workspaceId, type, path, title, status, counters |
| DocumentChunk | id, workspaceId, documentId, content, metadata, embedding |
| IngestJob | id, workspaceId, documentId, type, status, attempt |
| FileObject | id, ownerId, storagePath, originalName, contentType, size |
| Agent | id, ownerId, name, runtimeType, endpoint, status |
| AgentTeam | id, name, supervisorPrompt, members |
| Feedback | id, messageId, rating, reason, comment |
| AuditEvent | id, actorId, action, targetType, targetId, metadata |

### 8.2 상태 enum

Document status:

```text
submitted
processing
processed
enabled
disabled
error
deleting
deleted
```

Job status:

```text
queued
running
succeeded
failed
cancelled
retrying
```

Workspace status:

```text
submitted
creating
ready
updating
error
deleting
deleted
```

Agent status:

```text
draft
ready
disabled
error
deleted
```

## 9. API 기능 목록

이 절은 구현 API 설계가 아니라 기능 단위 API surface를 정리한다.

### 9.1 Auth API

| 기능 | Method/Path 예시 |
|---|---|
| 로그인 | `POST /api/auth/login` |
| 토큰 갱신 | `POST /api/auth/refresh` |
| 내 정보 | `GET /api/me` |
| 로그아웃 | `POST /api/auth/logout` |

### 9.2 Model API

| 기능 | Method/Path 예시 |
|---|---|
| 모델 목록 | `GET /api/models` |
| 모델 생성 | `POST /api/models` |
| 모델 수정 | `PATCH /api/models/{id}` |
| 모델 비활성화 | `POST /api/models/{id}/disable` |
| embedding 모델 목록 | `GET /api/embedding-models` |
| rerank 모델 목록 | `GET /api/rerank-models` |

### 9.3 Chat API

| 기능 | Method/Path 예시 |
|---|---|
| 세션 생성 | `POST /api/chat/sessions` |
| 세션 목록 | `GET /api/chat/sessions` |
| 세션 상세 | `GET /api/chat/sessions/{id}` |
| 메시지 전송 | `POST /api/chat/sessions/{id}/messages` |
| stream 구독 | `GET /api/chat/runs/{runId}/events` |
| 세션 삭제 | `DELETE /api/chat/sessions/{id}` |
| feedback 등록 | `POST /api/chat/messages/{id}/feedback` |

### 9.4 Application API

| 기능 | Method/Path 예시 |
|---|---|
| application 생성 | `POST /api/applications` |
| application 목록 | `GET /api/applications` |
| application 상세 | `GET /api/applications/{id}` |
| application 수정 | `PATCH /api/applications/{id}` |
| application 삭제 | `DELETE /api/applications/{id}` |
| application chat 시작 | `POST /api/applications/{id}/sessions` |
| embed 설정 조회 | `GET /api/applications/{id}/embed-config` |

### 9.5 Workspace API

| 기능 | Method/Path 예시 |
|---|---|
| workspace 생성 | `POST /api/workspaces` |
| workspace 목록 | `GET /api/workspaces` |
| workspace 상세 | `GET /api/workspaces/{id}` |
| workspace 수정 | `PATCH /api/workspaces/{id}` |
| workspace 삭제 | `DELETE /api/workspaces/{id}` |
| strategy 목록 | `GET /api/rag/strategies` |
| semantic search | `POST /api/workspaces/{id}/search` |

### 9.6 Document API

| 기능 | Method/Path 예시 |
|---|---|
| pending file 생성 | `POST /api/workspaces/{id}/documents/pending-file` |
| 파일 업로드 | `POST /api/files` |
| text 문서 추가 | `POST /api/workspaces/{id}/documents/text` |
| QnA 문서 추가 | `POST /api/workspaces/{id}/documents/qna` |
| website 추가 | `POST /api/workspaces/{id}/documents/website` |
| RSS 추가 | `POST /api/workspaces/{id}/documents/rss` |
| 문서 목록 | `GET /api/workspaces/{id}/documents` |
| 문서 상세 | `GET /api/workspaces/{id}/documents/{documentId}` |
| 문서 삭제 | `DELETE /api/workspaces/{id}/documents/{documentId}` |
| 문서 재처리 | `POST /api/workspaces/{id}/documents/{documentId}/reprocess` |

### 9.7 Job API

| 기능 | Method/Path 예시 |
|---|---|
| job 목록 | `GET /api/jobs` |
| job 상세 | `GET /api/jobs/{id}` |
| job 재시도 | `POST /api/jobs/{id}/retry` |
| job 취소 | `POST /api/jobs/{id}/cancel` |

### 9.8 Agent API

| 기능 | Method/Path 예시 |
|---|---|
| agent 등록 | `POST /api/agents` |
| agent 목록 | `GET /api/agents` |
| agent 상세 | `GET /api/agents/{id}` |
| agent 수정 | `PATCH /api/agents/{id}` |
| agent 삭제 | `DELETE /api/agents/{id}` |
| agent 실행 | `POST /api/agents/{id}/runs` |
| team 생성 | `POST /api/agent-teams` |
| team 실행 | `POST /api/agent-teams/{id}/runs` |

### 9.9 Guardrails API

| 기능 | Method/Path 예시 |
|---|---|
| policy 목록 | `GET /api/guardrails/policies` |
| policy 수정 | `PATCH /api/guardrails/policies/{id}` |
| text 검사 | `POST /api/guardrails/validate` |

## 10. 주요 업무 플로우

### 10.1 일반 채팅

```text
사용자 메시지 입력
  -> Chat API message command
  -> 권한/입력 검증
  -> chat run 생성
  -> LLM adapter streaming 호출
  -> SSE token event 전송
  -> final response 저장
  -> feedback 가능 상태
```

### 10.2 RAG 채팅

```text
사용자 메시지 + workspaceId
  -> workspace ready 확인
  -> query embedding 생성
  -> vector/hybrid search
  -> source chunks context 구성
  -> prompt 생성
  -> LLM streaming 호출
  -> final response + source metadata 저장
```

### 10.3 application 채팅

```text
application URL 접근
  -> application 접근 권한 확인
  -> application 설정 로드
  -> session 생성
  -> 사용자 메시지
  -> application model/workspace/prompt/settings 주입
  -> 일반 또는 RAG 채팅 실행
```

### 10.4 파일 문서 ingest

```text
문서 metadata 생성
  -> 파일 저장
  -> ingest job queued
  -> worker가 parsing
  -> chunking
  -> embedding
  -> vector 저장
  -> document status processed
```

### 10.5 website ingest

```text
URL 입력
  -> private network 차단 검증
  -> crawl job 생성
  -> URL fetch
  -> html to text
  -> sub-document 생성
  -> chunk/embedding/vector 저장
```

### 10.6 agent 실행

```text
agent 선택
  -> 권한 확인
  -> run 생성
  -> agent runtime adapter 호출
  -> thinking/tool/token/final event streaming
  -> session history 저장
```

## 11. 기존 AWS 기능의 로컬 치환 우선순위

| 기존 기능 | 로컬 기능 | 우선순위 |
|---|---|---|
| Cognito | Local JWT auth | P0 |
| AppSync Query/Mutation | Spring REST API | P0 |
| AppSync Subscription | SSE | P0 |
| DynamoDB sessions/app/workspaces/documents | PostgreSQL | P0 |
| S3 files | local filesystem | P0 |
| SNS/SQS | local event dispatcher/job table | P0 |
| Step Functions/Batch | Spring job worker | P0 |
| Aurora pgvector | PostgreSQL + pgvector | P0 |
| Bedrock/OpenAI/SageMaker | LLM adapter | P0/P1 |
| OpenSearch | optional vector store adapter | P2 |
| Kendra | external retriever adapter | P3 |
| Bedrock KB | external retriever adapter | P3 |
| AgentCore | local agent runtime | P2 |
| AgentCore Gateway | local agent team router | P3 |
| Guardrails Lambda | local guardrail service | P1 |
| CloudWatch | Actuator + logs + metrics | P1 |
| CloudFront/S3 website | local frontend dev server | P1 |

## 12. 범위 제외 또는 후순위

다음은 전체 기능 명세에는 남기되 초기 로컬 Java 애플리케이션의 필수 조건에서 제외할 수 있다.

| 기능 | 이유 |
|---|---|
| AgentCore 실제 배포 | AWS 관리형 런타임 의존 |
| us-west-2 cross-region deploy | 로컬 애플리케이션 목적과 불일치 |
| CodeBuild/ECR 기반 agent package build | 로컬 MVP에서는 agent endpoint 등록으로 대체 |
| Kendra/Bedrock KB | AWS external retriever로 adapter화 |
| RAG-X GPU parser | 로컬 설치 난이도 높음 |
| video generation | provider 의존이 강함 |
| public anonymous embed | 보안 정책 별도 설계 필요 |
| OAuth agent token/JWKS | Agent marketplace 고급 기능 |

## 13. 완료 기준

이 명세 기준의 애플리케이션 정의가 완료되었다고 판단하려면 다음 산출물이 있어야 한다.

1. 기능 요구사항 목록이 도메인별로 정리되어 있다.
2. 비기능 요구사항이 로컬 실행성, 성능, 보안, 신뢰성, 관측성, 테스트 가능성 기준으로 정리되어 있다.
3. 기존 AWS 기능과 로컬 Java 기능의 치환 관계가 명확하다.
4. 역할별 접근 정책이 정리되어 있다.
5. 주요 데이터 엔티티와 상태 전이가 정의되어 있다.
6. 주요 업무 플로우가 end-to-end로 설명되어 있다.
7. 우선순위와 후순위 기능이 분리되어 있다.
8. 기능점수 기반 규모 추정이 포함되어 있다.

## 14. 요약

AX-on-Mastery를 로컬 Java 애플리케이션으로 정의하면 핵심은 AWS 리소스를 복제하는 것이 아니라 다음 도메인을 애플리케이션 기능으로 재구성하는 것이다.

1. 인증/역할 기반 접근 제어
2. 모델/LLM provider registry
3. 실시간 streaming chat runtime
4. 사전 구성 application chatbot
5. RAG workspace/document/search
6. 비동기 ingest pipeline
7. local vector store와 embedding/rerank
8. agent runtime abstraction
9. guardrail policy service
10. 운영/감사/관측성

백엔드는 Java Spring Boot 단일 애플리케이션으로 시작하되, LLM, vector store, object storage, agent runtime은 반드시 interface로 분리해야 한다. 그래야 로컬 MVP에서 시작해 OpenSearch, Bedrock, AgentCore 같은 외부 시스템을 나중에 adapter로 다시 연결할 수 있다.
