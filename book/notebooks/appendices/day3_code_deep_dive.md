# Day 3 코드 딥다이브 - 파일 인제스천 파이프라인 · RAG 검색 · 인프라

## 목차
1. [들어가며](#1-들어가며)
2. [문서 처리 로직](#2-문서처리)
3. [검색 로직](#3-검색-로직)
4. [인프라 — CDK Stack](#4-인프라--cdk-stack)
5. [마치며](#5-마치며)

## 1. 들어가며
3일차 강의에서는 지난 이틀간 학습하셨던 내용에 대한 코드 구현을 함께 확인했습니다. 오전에는 워크스페이스에 파일을 업로드한 후 진행되는 파싱/청킹/임베딩 및 저장 로직을, 오후에는 플레이그라운드 등에서 검색 문장을 입력해 질의한 후 수행되는 검색 및 응답 로직을 구현한 코드를 다루었습니다.

핵심이 되는 문서 처리 및 검색 로직을 강의 이후에도 쉽게 확인하실 수 있도록, 로직이 있는 파일을 정리하고 로직의 흐름을 간략히 요약해 드리고자 합니다. 크게 세 가지로 나누어 살펴보겠습니다.

1. **문서 처리 로직** — 파일 업로드부터 파싱, 청킹, 임베딩 및 인덱싱까지의 전체 파이프라인
2. **검색 로직** — 플레이그라운드 채팅과 의미 기반 검색 두 가지 진입점에서의 검색 흐름
3. **인프라** — CDK Stack 기반의 리소스 구성

### 1.1. 주요 파일 목록

| 영역        | 파일 경로                                                                        |
| --------- | ---------------------------------------------------------------------------- |
| 파싱 전략     | `genai_core/parsing/parsing_strategies/default_parsing_strategy.py`          |
|           | `genai_core/parsing/parsing_strategies/custom_pdf_parsing_strategy.py`       |
|           | `genai_core/parsing/parsing_strategies/ragx_parsing_strategy.py`             |
| 청킹 전략     | `genai_core/chunking/chunking_strategies/recursive_chunking_strategy.py`     |
|           | `genai_core/chunking/chunking_strategies/semantic_chunking_strategy.py`      |
|           | `genai_core/chunking/chunking_strategies/hierachical_chunking_strategy.py`   |
|           | `genai_core/chunking/chunking_strategies/ragx_chunking_strategy.py`          |
| 임베딩       | `genai_core/embeddings.py`                                                   |
| 배치 작업     | `src/batch-jobs/file-import-batch-job/file_import_job_main.py`               |
| 업로드 핸들러   | `src/lambda/rag-engines/data-import/functions/upload-handler/index.py`       |
| 검색        | `genai_core/langchain/workspace_retriever.py`                                |
|           | `genai_core/semantic_search.py`                                              |
|           | `genai_core/opensearch/query.py`                                             |
| 모델 어댑터    | `model-interfaces/langchain/functions/request-handler/adapters/base/base.py` |
| 요청 핸들러    | `model-interfaces/langchain/functions/request-handler/index.py`              |
| CDK 인프라   | `lib/ax-on-mastery-stack.ts`                                                 |
|           | `lib/rag-engines/data-import/file-import-workflow.ts`                        |
|           | `lib/rag-engines/data-import/file-import-batch-job.ts`                       |
| 워크스페이스 생성 | `genai_core/opensearch/create.py`                                            |
|           | `genai_core/workspaces.py`                                                   |

---

## 2. 문서처리
문서 처리는 사용자가 파일을 업로드하는 시점부터 벡터 저장소에 인덱싱되기까지의 전체 파이프라인을 다룹니다.실행 아키텍처와, 파이프라인의 세 단계인 파싱 → 청킹 → 임베딩/인덱싱을 순서대로 살펴보겠습니다.

### 2.1. 실행 아키텍처: 업로드에서 배치 작업까지
파일 업로드 시 수행되는 로직의 전체 흐름은 다음과 같습니다.
```
S3 업로드 → SQS → Lambda (upload-handler) → Step Functions → AWS Batch → file_import_job_main.py
```

### 2.2. 파싱 (Parsing)
파싱은 S3에 저장된 원본 파일을 텍스트(또는 구조화된 데이터)로 변환하는 단계입니다. 파싱 전략은 Registry 패턴으로 관리되어 새로운 전략을 쉽게 추가할 수 있는 구조입니다.

#### 진입점: `genai_core.chunks.parse_document()`

#### 파싱 전략 3가지

| 전략 | 클래스 | 설명 |
|------|--------|------|
| `default` | `DefaultParsingStrategy` | 기본 텍스트 추출. 파일 확장자에 따라 적절한 로더 사용 |
| `custom_pdf` | `CustomPdfParsingStrategy` | PDF 특화 파싱. 커스텀 로더를 사용하여 더 정교한 텍스트 추출 |
| `ragx` | `RagXParsingStrategy` | 멀티모달 파싱. MinerU/Docling 등을 활용하여 텍스트, 표, 이미지, 수식 등을 추출. `RagXParseResult` 객체를 반환 |

### 2.3. 청킹 (Chunking)
청킹은 파싱된 텍스트를 검색에 적합한 크기의 조각(chunk)으로 분할하는 단계입니다. 청킹 전략 또한 Registry 패턴으로 관리되어 새로운 전략을 쉽게 추가할 수 있는 구조입니다.

#### 진입점: `genai_core.chunks.split_content()`

#### 청킹 전략 4가지

| 전략 | 클래스 | 설명 |
|------|--------|------|
| `recursive` | `RecursiveChunkingStrategy` | LangChain의 `RecursiveCharacterTextSplitter` 기반. `chunk_size`, `chunk_overlap` 파라미터 사용 |
| `semantic` | `SemanticChunkingStrategy` | 의미 단위 분할. 임베딩 유사도 기반으로 자연스러운 경계에서 분할 |
| `hierarchical` | `HierarchicalChunkingStrategy` | 부모-자식 관계의 계층적 청크 생성. 부모 청크(큰 단위)와 자식 청크(작은 단위)를 함께 저장 |
| `ragx` | `RagXChunkingStrategy` | RAG-X 파서 결과(`RagXParseResult`)를 처리. 텍스트/이미지/테이블 등 멀티모달 청크를 `content_type`별로 분류 |

### 2.4. 임베딩 및 인덱싱 (Embedding & Indexing)
청킹된 조각들을 벡터로 변환하고 벡터 저장소(OpenSearch)에 저장하는 단계입니다.

#### 진입점: `genai_core.chunks.store_chunks()`

각 청킹 전략 클래스가 자체적으로 `store_chunks()` 메서드를 구현하며, 내부적으로 `genai_core.embeddings.generate_embeddings()`를 호출하여 벡터를 생성한 뒤 OpenSearch에 인덱싱합니다.

---

## 3. 검색 로직
검색은 최종적으로 `opensearch/query.py`의 `query_workspace_open_search()` 로직을 수행합니다.

### 3.1. 실행 아키텍처
AX-on-Mastery 시스템에서 검색은 여러 진입점을 통해 이루어질 수 있습니다. 그 중 하나가 플레이그라운드 채팅(RAG 대화)이며, 내용을 살펴보겠습니다.
```
사용자 메시지 → GraphQL Mutation (sendQuery)
→ send-query-lambda-resolver → SNS (messagesTopic)
→ SQS (LangChain ingestionQueue, 필터: direction=In, modelInterface=LangChain)
→ Lambda (request-handler/index.py)
→ ModelAdapter.run_with_chain_v2()
→ WorkspaceRetriever._get_relevant_documents()
→ genai_core.semantic_search.semantic_search()
→ query_workspace_open_search()
```

### 3.2. Retriever
LangChain의 `BaseRetriever`를 상속한 커스텀 리트리버인 `WorkspaceRetriever`를 사용합니다.
  
```python
class WorkspaceRetriever(BaseRetriever):
    workspace_id: str
    context_document_limit: int = 3
    use_semantic_search: bool = True
```

함께 살펴본 것처럼, WorkspaceRetriever 내부 `_get_relevant_documents()` 메서드에서 `genai_core.semantic_search.semantic_search()`를 호출하여 관련 문서를 가져오게 됩니다.

#### 3.2.1. 벡터 검색 (Vector Search)

`use_semantic_search`가 True인 경우:

1. 임베딩 모델을 조회하고 쿼리 텍스트를 벡터로 변환
2. `parsing_strategy`에 따라 분기:
    - **ragx**: 텍스트 청크와 멀티모달 청크(이미지+테이블)를 분리하여 검색한 뒤 결과를 합침
    - **기타**: 통합 벡터 검색 (`vector_query()`)

#### 3.2.2. 하이브리드 검색 (Hybrid Search) + RRF

`hybrid_search`가 True인 경우:

1. 벡터 검색 결과와 키워드 검색 결과를 각각 수행
2. **RRF (Reciprocal Rank Fusion)** 알고리즘으로 두 결과를 융합:

    ```python
    vector_rrf = apply_rrf(vector_search_records, weight=0.4)
    keyword_rrf = apply_rrf(keyword_search_records, weight=0.6)
    ```

    - 벡터 검색 가중치: 0.4
    - 키워드 검색 가중치: 0.6

3. `chunk_id` 기준으로 중복을 제거하며 RRF 점수를 합산
4. 합산 점수 기준 내림차순 정렬

### 3.3. 응답하기
스트리밍이 활성화된 경우 `conversation.stream()`으로, 그렇지 않으면 `conversation.invoke()`로 호출합니다. RAG 흐름에서는 대화 이력이 자동 업데이트되지 않으므로, 응답 후 수동으로 `HumanMessage`와 `AIMessage`를 추가합니다.

---

## 4. 인프라 — CDK Stack

### 4.1. 전체 스택 구성 (`ax-on-mastery-stack.ts`)

`AxOnMasteryStack`은 전체 시스템의 최상위 CDK Stack으로, 다음 Construct들을 조합합니다:

| Construct | 역할 |
|-----------|------|
| `Shared` | VPC, KMS 키 등 공유 리소스 |
| `Authentication` | Cognito User Pool, 페더레이션 인증 |
| `Models` | SageMaker 엔드포인트, Bedrock 모델 설정 |
| `RagEngines` | OpenSearch, Aurora, Kendra 등 RAG 엔진 + 데이터 임포트 파이프라인 |
| `ChatBotApi` | AppSync GraphQL API, REST API, SNS/SQS 메시징 |
| `LangChainInterface` | LangChain 모델 인터페이스 (SNS → SQS → Lambda) |
| `BedrockAgentsInterface` | Bedrock Agents 인터페이스 |
| `AgentDeployerStack` | AgentCore 기반 에이전트 배포 (Nested Stack) |
| `UserInterface` | CloudFront + S3 프론트엔드 |
| `Monitoring` | CloudWatch 대시보드, 알람 (Nested Stack) |
| `Guardrails` | 내부 가드레일 (설정 시) |

메시지 라우팅은 필터 정책으로 구현됩니다:

```typescript
// LangChain 인터페이스로의 라우팅
chatBotApi.messagesTopic.addSubscription(
    new subscriptions.SqsSubscription(langchainInterface.ingestionQueue, {
        filterPolicyWithMessageBody: {
            direction: sns.FilterOrPolicy.filter(
                sns.SubscriptionFilter.stringFilter({ allowlist: [Direction.In] })
            ),
            modelInterface: sns.FilterOrPolicy.filter(
                sns.SubscriptionFilter.stringFilter({ allowlist: [ModelInterface.LangChain] })
            ),
        },
    })
);
```

---

## 5. 마치며

3일차 강의에서 다룬 두 가지 로직과 인프라 핵심 흐름을 요약하면 다음과 같습니다.

1. **문서 처리**: S3 업로드 → upload-handler Lambda → Step Functions (파싱 전략별 Batch Job 분기) → `file_import_job_main.py`에서 파싱 → 청킹 → 임베딩/인덱싱의 3단계 파이프라인 실행

2. **검색**: 플레이그라운드 채팅(SNS/SQS → LangChain → WorkspaceRetriever)과 시맨틱 검색 API 두 진입점 모두 `query_workspace_open_search()`에 도달하여 벡터 검색 + 하이브리드 검색(RRF) 등을 수행

3. **인프라**: CDK Stack이 전체 리소스를 조합
