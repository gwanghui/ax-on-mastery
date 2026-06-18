# AI Agent 설계 가이드라인 및 아키텍처 정리

이 문서는 AI Agent를 잘 만들기 위해 지켜야 할 설계 원칙, 아키텍처 구성, 패턴 선택 기준, 운영 체크리스트를 정리한다. `AX on Mastery` 교육에서 다루는 Workflow, ReAct/ReWOO, MCP, Agentic RAG, Multi-Agent, Harness Engineering, 보안, 관측성, 평가 항목을 실무 아키텍처 관점으로 카테고리화했다.

핵심 메시지는 다음과 같다.

- Agent는 "모델을 더 많이 호출하는 챗봇"이 아니라, 목표를 달성하기 위해 도구, 메모리, 계획, 실행 통제를 결합한 시스템이다.
- Agent가 자율적으로 판단하게 만들수록 권한, 비용, 지연, 실패, 감사, 평가, 사람 승인 체계가 더 중요해진다.
- 좋은 Agent 시스템은 프롬프트만 잘 쓰는 시스템이 아니라, 모델 바깥의 Harness가 실행 범위와 품질을 통제하는 시스템이다.
- 단순한 문제는 Workflow나 Traditional RAG로 풀고, 복잡한 문제에만 Agentic RAG나 Multi-Agent를 적용한다.
- 권한, 보안, 예산, 중단 조건은 LLM의 판단에 맡기지 않고 코드, 정책, Gateway, Runtime, Harness에서 결정적으로 강제한다.

## 1. 교육 카테고리 맵

AI Agent 교육은 다음 카테고리로 나누어 설명하는 것이 적합하다.

| 카테고리 | 핵심 질문 | 주요 학습 항목 | 실무 산출물 |
|---|---|---|---|
| Agent 기본 구조 | Agent는 무엇으로 구성되는가 | Brain, Tools, Memory, Planning, Runtime, State | Agent 설계 명세서 |
| Workflow vs Agent | 언제 Agent를 쓰고 언제 쓰지 말아야 하는가 | Workflow, Routing, Orchestration, Agentic loop | 패턴 선택 기준 |
| Tool & MCP | Agent가 외부 시스템을 안전하게 쓰려면 무엇이 필요한가 | Tool schema, MCP Tools/Resources/Prompts, Gateway | Tool catalog, MCP server/client |
| Memory & Context | 대화와 작업 상태를 어떻게 유지할 것인가 | Short-term memory, Long-term memory, task state, retrieval context | Memory policy, context assembly |
| Agentic RAG | 검색을 Agent가 계획하고 검증하게 만들려면 어떻게 해야 하는가 | Query routing, decomposition, reflection, rerank | Agentic RAG pipeline |
| Multi-Agent | 여러 Agent를 언제, 어떻게 나눌 것인가 | Workflow, Agents-as-Tools, Swarm, Supervisor | Agent team design |
| Harness Engineering | 자율 실행을 어떻게 통제할 것인가 | Hook, verifier, circuit breaker, HITL, budget | Runtime harness |
| Security & Governance | Agent가 권한 밖 행동을 하지 못하게 하려면 어떻게 해야 하는가 | AuthN/AuthZ, tool permission, guardrails, audit | Policy enforcement |
| Observability & Evaluation | Agent 품질을 어떻게 측정하고 개선할 것인가 | Trace, dataset, regression, tool eval, cost/latency | Evaluation dashboard |
| Operations | 운영 가능한 Agent로 만들려면 무엇이 필요한가 | Versioning, deployment, rollback, quota, incident | Runbook, release process |

## 2. Agent의 기본 정의

AI Agent는 보통 다음 구성요소의 조합으로 본다.

```text
AI Agent = Brain + Tools + Memory + Planning + Runtime Control
```

| 구성요소 | 역할 | 설계 시 확인할 점 |
|---|---|---|
| Brain | LLM 또는 여러 모델의 추론 능력 | 모델의 역할, 비용, 지연, 컨텍스트 길이, 안전성 |
| Tools | 외부 API, 검색, DB, 업무 시스템 실행 수단 | 스키마, 권한, 실패 처리, 멱등성, 감사 로그 |
| Memory | 대화 이력, 장기 기억, 작업 상태 | 저장 범위, 보존 기간, 개인정보, 검색 가능성 |
| Planning | 목표를 하위 단계로 나누고 실행 순서를 정함 | 계획 깊이, 재계획 조건, 중단 조건 |
| Runtime Control | 실행 루프, 예산, timeout, verifier, HITL | max turns, cost limit, circuit breaker, approval |

Agent를 설계할 때는 먼저 "모델이 무엇을 스스로 결정해도 되는가"와 "무엇은 반드시 코드와 정책으로 강제해야 하는가"를 구분해야 한다.

LLM이 결정해도 되는 영역:

- 자연어 질의의 의도 분류
- 검색 질의 재작성
- 도구 호출 후보 선택
- 응답 초안 생성
- 중간 결과 요약

LLM이 결정하면 안 되는 영역:

- 사용자 권한 부여 여부
- 결제, 삭제, 발송, 승인 같은 고위험 실행의 최종 결정
- 시스템 예산과 rate limit 우회
- 감사 로그 생략 여부
- 보안 정책 적용 여부
- 민감 데이터 마스킹 여부

## 3. 좋은 Agent를 만드는 핵심 원칙

### 3.1 단순한 해법에서 시작한다

Agent는 비용과 복잡도를 증가시킨다. 단순한 FAQ, 정형 라우팅, 고정된 승인 플로우는 Agent보다 Workflow나 Traditional RAG가 더 적합하다.

적용 순서는 다음이 바람직하다.

1. Prompt + deterministic code
2. Traditional RAG
3. Workflow 기반 LLM orchestration
4. Tool-using single Agent
5. Agentic RAG
6. Multi-Agent

Agent는 "복잡한 문제라서 필요할 때" 선택해야 한다. "최신 트렌드라서" 선택하면 운영 난이도만 증가한다.

### 3.2 자율성에는 경계가 필요하다

Agent에게 목표와 도구만 주면 운영 가능한 시스템이 되지 않는다. 실행 범위, 예산, 중단 조건, 재시도 정책, 승인 조건을 명시해야 한다.

필수 경계:

- 최대 반복 횟수
- 최대 도구 호출 횟수
- 전체 timeout
- 도구별 timeout
- token/cost budget
- 실패 시 fallback
- 사람 승인 필요 조건
- 위험 작업 차단 조건

### 3.3 Tool은 API 제품처럼 설계한다

Agent의 품질은 Tool 설계 품질에 크게 좌우된다. Tool description이 애매하거나 입력 스키마가 느슨하면 Agent는 잘못된 도구를 선택하거나 잘못된 인자를 만든다.

좋은 Tool의 조건:

- 이름이 구체적이다.
- description이 "언제 써야 하는지"와 "언제 쓰면 안 되는지"를 설명한다.
- 입력 스키마가 엄격하다.
- 출력이 구조화되어 있다.
- 오류 코드와 재시도 가능 여부가 명확하다.
- 멱등성 여부가 정의되어 있다.
- 권한 검사를 Tool 내부 또는 Gateway에서 수행한다.
- 모든 호출이 감사 가능하다.

나쁜 Tool의 예:

```text
search(query: string)
execute(command: string)
update(data: object)
```

좋은 Tool의 예:

```text
search_workspace_documents(
  workspace_id: string,
  query: string,
  filters: DocumentFilters,
  top_k: integer
) -> SearchResult[]

create_draft_email(
  recipient_user_id: string,
  subject: string,
  body: string,
  source_references: Reference[]
) -> DraftEmail
```

### 3.4 권한은 결정적으로 강제한다

권한은 프롬프트로 지시하는 것이 아니라 시스템이 강제해야 한다.

잘못된 방식:

```text
시스템 프롬프트: "사용자가 권한이 없는 문서는 보여주지 마세요."
```

올바른 방식:

```text
API Gateway / Resolver / Tool Gateway / Retriever가 사용자 권한을 확인하고,
권한이 없는 데이터는 Agent에게 전달하지 않는다.
```

권한 제어 지점:

- API resolver
- Retriever metadata filter
- Tool gateway
- MCP server
- Agent runtime
- Policy store
- Database row/document-level permission

### 3.5 Agent는 관측 가능해야 한다

Agent는 비결정적이고 실행 경로가 매번 달라질 수 있다. 따라서 최종 답변만 저장하면 디버깅할 수 없다.

기록해야 할 정보:

- 사용자 입력
- 선택된 Agent와 모델
- system/developer prompt 버전
- 생성된 계획
- 도구 호출 목록
- 도구 입력과 출력 요약
- 검색 질의와 검색 결과
- 중간 reasoning summary 또는 observation
- verifier 결과
- 최종 답변
- latency, token, cost
- 실패 원인과 fallback 여부

주의할 점은 보안이다. trace에는 민감 정보가 포함될 수 있으므로 마스킹, 접근 제어, 보존 기간 정책이 필요하다.

### 3.6 평가는 개발 후가 아니라 설계 초기에 만든다

Agent는 수동 테스트 몇 번으로 품질을 보장하기 어렵다. 기능을 만들기 전에 대표 태스크, 성공 기준, 실패 기준을 정의해야 한다.

최소 평가 세트:

- 정상 질의
- 애매한 질의
- 권한 밖 질의
- 도구 실패 상황
- 검색 결과가 부족한 상황
- 장기 대화 상황
- 고비용 루프 유도 질의
- prompt injection 질의

## 4. 참조 아키텍처

운영 가능한 Agent 시스템은 다음 계층으로 나눌 수 있다.

```mermaid
flowchart TB
  User[User] --> UI[Web / App / API Client]
  UI --> Auth[AuthN / Session]
  UI --> API[API Layer]

  API --> Policy[Policy Enforcement]
  Policy --> Orchestrator[Agent Orchestrator]

  Orchestrator --> Runtime[Agent Runtime]
  Runtime --> Planner[Planner]
  Runtime --> Memory[Memory]
  Runtime --> ToolRouter[Tool Router]
  Runtime --> Verifier[Verifier]

  ToolRouter --> MCP[MCP / Tool Gateway]
  MCP --> RAG[RAG / Knowledge Search]
  MCP --> BusinessAPI[Business APIs]
  MCP --> Database[Databases]
  MCP --> External[External Services]

  RAG --> Vector[Vector Store]
  RAG --> Keyword[Keyword Search]
  RAG --> Reranker[Reranker]

  Runtime --> Model[Model Gateway]
  Model --> LLM[LLM Providers]

  Runtime --> Harness[Harness Controls]
  Harness --> Budget[Budget / Timeout / Turn Limit]
  Harness --> HITL[Human Approval]
  Harness --> Circuit[Circuit Breaker]

  Runtime --> Obs[Observability]
  Obs --> Trace[Trace]
  Obs --> Eval[Evaluation]
  Obs --> Audit[Audit Log]
```

### 4.1 사용자/API 계층

역할:

- 사용자 인증
- 세션 관리
- 요청 validation
- rate limit
- 사용자별 권한 컨텍스트 생성

설계 기준:

- Agent runtime에 들어가기 전 사용자와 tenant, role, workspace 권한을 확정한다.
- 요청 본문에 포함된 workspace_id, document_id, tool target은 서버에서 다시 검증한다.
- streaming 응답을 쓰더라도 최종 상태와 오류 상태를 명확히 기록한다.

### 4.2 Orchestrator 계층

역할:

- 어떤 Agent 또는 Workflow가 요청을 처리할지 결정
- 세션과 실행 상태 관리
- Agent 실행 루프 시작
- 중간 이벤트와 최종 응답 라우팅

설계 기준:

- 단순 라우팅은 LLM이 아니라 deterministic router로 처리하는 것이 좋다.
- LLM router를 쓰더라도 fallback route와 confidence threshold를 둔다.
- Agent별 capability, allowed tools, budget, memory policy를 명시한다.

### 4.3 Runtime 계층

역할:

- Agent loop 실행
- 계획 수립과 재계획
- 도구 호출
- observation 반영
- verifier 호출
- 중단 조건 적용

설계 기준:

- max_turns, timeout, max_tool_calls는 필수다.
- 동일 도구 반복 호출을 감지해야 한다.
- 도구 실패가 반복되면 fallback 또는 HITL로 전환한다.
- 최종 답변 생성 전 근거와 실행 결과를 검증한다.

### 4.4 Tool/MCP 계층

역할:

- Agent가 사용할 수 있는 도구를 표준 인터페이스로 제공
- Tool schema와 권한을 관리
- 외부 시스템 호출을 감사 가능하게 중계

설계 기준:

- Tool은 capability 단위로 작게 나눈다.
- 읽기 도구와 쓰기 도구를 분리한다.
- destructive action은 dry-run, preview, approval 단계를 둔다.
- MCP server는 인증, 권한, 감사, rate limit을 갖춰야 한다.
- Tool 결과는 가능하면 구조화된 JSON으로 반환한다.

### 4.5 Knowledge/RAG 계층

역할:

- 문서, 데이터, 검색 결과를 Agent 컨텍스트로 제공
- 권한 기반 필터링
- 근거와 출처 제공

설계 기준:

- 검색 전에 사용자 권한과 workspace 범위를 적용한다.
- 검색 결과에는 document_id, chunk_id, page, section, score, source_uri를 포함한다.
- 답변에 근거가 필요한 경우 citation 생성을 지원한다.
- Agentic RAG에서도 최종 답변은 검색 근거에 묶어 검증한다.

### 4.6 Memory/State 계층

역할:

- 대화 이력
- 작업 상태
- 장기 사용자 선호
- Agent 실행 중간 상태 저장

설계 기준:

- 모든 대화 이력을 prompt에 그대로 넣지 않는다.
- 최근 대화, 요약 메모리, 작업 상태, 검색 컨텍스트를 분리한다.
- 장기 메모리는 저장 동의, 삭제, 보존 기간, 민감 정보 정책이 필요하다.
- Agent의 내부 상태와 사용자에게 보여줄 상태를 구분한다.

### 4.7 Harness 계층

역할:

- Agent 실행을 모델 바깥에서 통제
- 실패와 위험을 감지
- 검증과 사람 승인을 삽입

주요 구성:

- pre-run validation
- pre-tool hook
- post-tool hook
- verifier
- budget manager
- timeout manager
- circuit breaker
- HITL approval
- output guardrail

원칙:

- 코드로 강제할 수 있는 것은 프롬프트로 부탁하지 않는다.
- 위험한 작업은 생성과 실행을 분리한다.
- Generator와 Verifier를 분리한다.
- 승인 대상은 최종 답변이 아니라 "외부 세계에 영향을 주는 행동"이다.

### 4.8 Observability/Evaluation 계층

역할:

- 실행 과정을 trace로 기록
- 품질과 비용을 측정
- 회귀 테스트 수행

설계 기준:

- Agent run 단위의 trace_id를 둔다.
- 각 tool call에는 call_id를 둔다.
- prompt, tool schema, model, retriever, policy 버전을 기록한다.
- 평가 데이터셋과 운영 trace를 연결한다.
- 배포 전후 success rate, latency, cost, tool error rate를 비교한다.

## 5. 패턴 선택 가이드

### 5.1 Workflow vs Agent

| 구분 | Workflow | Agent |
|---|---|---|
| 제어 주체 | 개발자가 정의한 코드 경로 | 모델이 다음 행동을 동적으로 선택 |
| 예측 가능성 | 높음 | 낮음 |
| 비용/지연 | 낮거나 예측 가능 | 높고 변동 가능 |
| 적합한 문제 | 고정 절차, 승인 플로우, 데이터 파이프라인 | 열린 문제, 탐색, 복수 도구 조합 |
| 운영 난이도 | 낮음 | 높음 |

Workflow를 선택할 상황:

- 단계가 명확하다.
- 실패 처리가 규칙 기반이다.
- 권한과 승인 흐름이 중요하다.
- 낮은 지연이 필요하다.
- 결과 재현성이 중요하다.

Agent를 선택할 상황:

- 사용자의 목표가 다양하다.
- 어떤 도구를 써야 할지 사전에 고정하기 어렵다.
- 중간 결과에 따라 다음 행동이 달라진다.
- 검색, 계산, 외부 API 호출을 조합해야 한다.
- 사람이 매번 절차를 지정하기 어렵다.

### 5.2 Traditional RAG vs Agentic RAG

| 구분 | Traditional RAG | Agentic RAG |
|---|---|---|
| 검색 횟수 | 보통 1회 | 여러 번 가능 |
| 질의 처리 | query rewrite 정도 | routing, decomposition, reflection |
| 제어 | 정해진 파이프라인 | Agent가 검색 전략 조정 |
| 적합한 질문 | 단일 문서/단일 관점 | 복합 질문/다중 소스 |
| 위험 | 검색 누락 | 비용 증가, 루프, 근거 혼합 |

Traditional RAG가 적합한 경우:

- FAQ 또는 정책 문서 질의
- 단일 workspace 검색
- 질문과 답변 근거가 직접 연결됨
- latency 요구가 엄격함

Agentic RAG가 적합한 경우:

- 질문을 여러 하위 질문으로 나눠야 함
- 내부 문서와 외부 API를 함께 봐야 함
- 먼저 분류한 뒤 다른 검색기를 선택해야 함
- 검색 결과를 검토하고 추가 검색해야 함

Agentic RAG의 기본 구조:

```mermaid
flowchart LR
  Q[User Question] --> Analyze[Intent / Scope Analysis]
  Analyze --> Route[Query Routing]
  Route --> Decompose[Query Decomposition]
  Decompose --> Search1[Search Source A]
  Decompose --> Search2[Search Source B]
  Search1 --> Merge[Merge Evidence]
  Search2 --> Merge
  Merge --> Reflect[Self-Reflection / Gap Check]
  Reflect -->|Need More| Decompose
  Reflect -->|Enough| Answer[Grounded Answer]
  Answer --> Verify[Faithfulness Check]
```

필수 통제:

- 최대 검색 반복 횟수
- source별 권한 필터
- 근거 병합 규칙
- citation 보존
- 검색 실패 fallback
- hallucination verifier

### 5.3 Single Agent vs Multi-Agent

| 구분 | Single Agent | Multi-Agent |
|---|---|---|
| 복잡도 | 낮음 | 높음 |
| 디버깅 | 상대적으로 쉬움 | 어려움 |
| 역할 분리 | prompt/tool policy로 처리 | Agent별 역할 분리 |
| 적합한 경우 | 대부분의 초기 Agent | 전문 영역이 명확히 분리될 때 |

Multi-Agent가 필요한 경우:

- 도메인별 전문성이 뚜렷하게 다르다.
- 도구 권한을 Agent별로 분리해야 한다.
- 병렬로 독립 작업을 수행할 수 있다.
- 검토자와 작성자 역할을 분리해야 한다.
- Supervisor가 하위 Agent를 통제할 명확한 기준이 있다.

Multi-Agent를 피해야 하는 경우:

- Agent를 나누는 이유가 "그럴듯해 보여서"뿐이다.
- 각 Agent의 책임과 종료 조건이 불명확하다.
- 하위 Agent 간 대화가 길어질수록 품질이 좋아질 것이라고 기대한다.
- latency와 비용 요구가 엄격한데 병렬화 계획이 없다.

### 5.4 Multi-Agent 패턴

| 패턴 | 제어 주체 | 장점 | 단점 | 추천 용도 |
|---|---|---|---|---|
| Workflow | 개발자 | 예측 가능, 운영 쉬움 | 유연성 낮음 | 운영 업무, 승인 플로우 |
| Agents-as-Tools | Supervisor Agent | 역할 분리, 확장 쉬움 | Supervisor 품질 의존 | 전문 Agent 호출 |
| Swarm | Agent 간 handoff | 유연함 | 디버깅 어려움, 비용 증가 | 연구/탐색성 작업 |
| Hybrid | Workflow + Agent | 현실적 균형 | 설계 필요 | 프로덕션 Agent |

실무에서는 Hybrid가 가장 현실적이다. 핵심 흐름은 Workflow로 고정하고, 일부 판단과 검색/요약/분석만 Agent에게 위임한다.

## 6. Agent 설계 산출물

Agent를 만들 때 최소한 다음 문서를 작성해야 한다.

### 6.1 Agent Card

| 항목 | 설명 |
|---|---|
| Agent 이름 | 사용자가 이해할 수 있는 명칭 |
| 목적 | 해결하려는 업무 목표 |
| 사용자 | 대상 사용자와 role |
| 입력 | 허용되는 입력 유형 |
| 출력 | 응답 형식과 citation 여부 |
| 사용 도구 | tool 목록과 권한 |
| 사용 메모리 | 세션/장기/작업 메모리 |
| 금지 행동 | 수행하면 안 되는 작업 |
| 승인 조건 | HITL이 필요한 조건 |
| 예산 | token, cost, latency, turn limit |
| 평가 기준 | 성공/실패 판정 기준 |

### 6.2 Tool Spec

| 항목 | 설명 |
|---|---|
| tool name | 명확한 동사 + 목적어 |
| description | 언제 사용해야 하는지 |
| input schema | 타입, 필수값, enum, 범위 |
| output schema | 구조화된 반환 형식 |
| auth scope | 필요한 권한 |
| side effect | 읽기/쓰기/외부 영향 여부 |
| idempotency | 재시도 안전 여부 |
| timeout | 최대 실행 시간 |
| retry policy | 재시도 가능 오류 |
| audit fields | 기록할 필드 |

### 6.3 Runtime Policy

| 항목 | 권장 기본값 |
|---|---|
| max turns | 5-10 |
| max tool calls | 10-20 |
| per-tool timeout | 5-30초 |
| total timeout | 사용자 경험 기준으로 제한 |
| max cost | Agent/tenant/user 단위로 제한 |
| retry | 멱등 도구만 제한적으로 허용 |
| approval | 쓰기 작업, 외부 발송, 권한 변경, 삭제 |
| fallback | 일반 RAG, 사람이 처리, 오류 응답 |

## 7. Tool 및 MCP 설계 가이드

MCP는 Agent와 도구/데이터를 연결하는 표준화된 방식으로 볼 수 있다. MCP를 쓰더라도 핵심은 "도구를 안전하고 예측 가능하게 노출하는 것"이다.

### 7.1 MCP 구성요소별 역할

| 구성요소 | 역할 | 설계 포인트 |
|---|---|---|
| Tools | Agent가 호출하는 실행 기능 | schema, auth, audit, error |
| Resources | 읽을 수 있는 데이터/문서 | URI, permission, freshness |
| Prompts | 재사용 가능한 prompt template | versioning, owner, test |
| Roots | client가 허용한 접근 범위 | least privilege |
| Sampling | server가 model 호출을 요청 | 비용/권한 통제 |
| Elicitation | 사용자에게 추가 입력 요청 | UX와 승인 흐름 |

### 7.2 Tool Gateway 원칙

Tool Gateway는 Agent와 실제 업무 시스템 사이의 통제 지점이다.

필수 기능:

- tool registry
- schema validation
- authentication
- authorization
- rate limit
- input sanitization
- output filtering
- audit logging
- retry/circuit breaker
- tool version routing

### 7.3 Tool 설계 체크리스트

- Tool 이름이 구체적인가?
- description에 사용 조건과 금지 조건이 있는가?
- input schema가 엄격한가?
- enum과 범위 제한을 사용했는가?
- 출력이 구조화되어 있는가?
- 오류가 Agent가 이해할 수 있는 형태인가?
- 권한 검사가 프롬프트 밖에서 수행되는가?
- 민감 정보가 반환될 수 있는가?
- 쓰기 작업은 approval 또는 preview가 있는가?
- 호출 로그로 사후 감사가 가능한가?
- 동일 요청 재시도 시 안전한가?

## 8. Memory 및 Context 설계

Agent의 Memory는 단순히 대화 이력을 길게 넣는 것이 아니다. 목적별로 분리해야 한다.

| 유형 | 설명 | 저장 위치 예시 | 주의점 |
|---|---|---|---|
| Conversation history | 최근 대화 | session store | 길이 제한 |
| Summary memory | 오래된 대화 요약 | DB/object store | 요약 왜곡 |
| Task state | 현재 작업의 단계와 결과 | runtime state store | 재개 가능성 |
| User preference | 사용자 선호 | profile store | 동의/삭제 |
| Knowledge context | 검색된 근거 | vector/search store | citation |
| Episodic memory | 과거 작업 경험 | memory store | 개인정보/오염 |

Context 조립 순서:

1. system/developer policy
2. user/session identity
3. allowed capability
4. current task state
5. relevant conversation summary
6. retrieved knowledge context
7. tool result observations
8. final user request

설계 원칙:

- 권한 없는 정보는 context에 넣지 않는다.
- 오래된 대화는 요약하되 중요한 결정과 제약은 보존한다.
- 검색 컨텍스트와 메모리 컨텍스트를 구분한다.
- Agent가 기억한 내용은 사용자가 수정/삭제할 수 있어야 한다.
- 메모리 검색 결과도 citation 또는 provenance를 가져야 한다.

## 9. Harness Engineering

Harness는 Agent를 둘러싼 실행 통제 장치다. 좋은 Harness는 모델이 실수해도 시스템 전체가 위험한 행동을 하지 않게 만든다.

### 9.1 Harness의 기본 구조

```mermaid
flowchart TB
  Input[User Input] --> Validate[Input Validation]
  Validate --> Plan[Generate Plan]
  Plan --> PlanCheck[Plan Verification]
  PlanCheck --> Execute[Tool Execution Loop]
  Execute --> PreTool[Pre-Tool Hook]
  PreTool --> Tool[Tool Call]
  Tool --> PostTool[Post-Tool Hook]
  PostTool --> Budget[Budget / Turn Check]
  Budget -->|Continue| Execute
  Budget -->|Stop| Draft[Draft Answer]
  Draft --> Verify[Output Verifier]
  Verify -->|Pass| Respond[Response]
  Verify -->|Needs Approval| HITL[Human Approval]
  Verify -->|Fail| Fallback[Fallback / Error]
```

### 9.2 Hook 설계

| Hook | 목적 | 예시 |
|---|---|---|
| pre-run | 요청 시작 전 검증 | 사용자 권한, 입력 크기, tenant quota |
| pre-plan | 계획 전 컨텍스트 정리 | workspace scope, allowed tools |
| post-plan | 계획 검증 | 금지 작업 포함 여부 |
| pre-tool | 도구 호출 전 검증 | auth scope, rate limit, argument validation |
| post-tool | 도구 결과 검증 | 민감 정보 마스킹, 오류 분류 |
| pre-answer | 답변 전 검증 | 근거 충족, 정책 위반 확인 |
| post-answer | 응답 후 기록 | trace, feedback, eval sample |

### 9.3 Generator/Verifier 분리

Agent가 만든 답변을 같은 흐름에서 무조건 신뢰하면 안 된다. 특히 근거 기반 답변, 정책 판단, 위험 작업에서는 Generator와 Verifier를 분리한다.

Verifier가 확인할 항목:

- 질문에 답했는가?
- 근거에 없는 내용을 말했는가?
- 필요한 citation이 있는가?
- 권한 밖 데이터를 사용했는가?
- 금지된 tool action을 제안했는가?
- 사용자 승인이 필요한 작업을 실행하려 하는가?
- 비용/반복 제한을 초과했는가?

## 10. 보안 및 거버넌스

Agent 보안은 일반 LLM 앱 보안보다 더 어렵다. Agent는 도구를 호출하고 외부 시스템에 영향을 줄 수 있기 때문이다.

### 10.1 주요 위협

| 위협 | 설명 | 대응 |
|---|---|---|
| Prompt injection | 문서나 사용자 입력이 Agent 지시를 오염 | instruction hierarchy, content isolation, verifier |
| Tool misuse | 잘못된 도구 호출 | schema validation, allowlist, pre-tool hook |
| Data exfiltration | 권한 밖 데이터 유출 | retrieval auth filter, output guardrail |
| Excessive agency | 과도한 반복/실행 | max turns, budget, circuit breaker |
| Privilege escalation | Agent가 높은 권한 도구 사용 | per-user/per-agent tool scope |
| Sensitive data leakage | 로그나 응답에 민감 정보 포함 | masking, DLP, retention |
| Supply chain risk | 외부 MCP/tool 신뢰 문제 | registry, signing, review, sandbox |

### 10.2 권한 설계 원칙

- 사용자의 권한과 Agent의 권한을 구분한다.
- Agent는 사용자를 대신해 행동하되, 사용자 권한을 초과하면 안 된다.
- Agent별 tool allowlist를 둔다.
- 쓰기 작업은 scope를 더 좁게 둔다.
- cross-tenant 접근은 기본적으로 차단한다.
- 권한 결정은 trace에 기록한다.

### 10.3 Guardrails와 권한 제어의 차이

| 구분 | Guardrails | Authorization |
|---|---|---|
| 목적 | 유해/민감/부적절 콘텐츠 통제 | 누가 무엇을 할 수 있는지 결정 |
| 성격 | 콘텐츠 정책 | 접근 정책 |
| 적용 대상 | 입력/출력 텍스트, 일부 컨텍스트 | API, 문서, tool, row/object |
| 실패 시 위험 | 부적절 응답 | 데이터 유출/권한 오남용 |
| 구현 위치 | 모델 전후, moderation, output filter | resolver, retriever, gateway, policy store |

Guardrails는 Authorization을 대체하지 않는다.

## 11. 관측성 및 평가

### 11.1 관측성 지표

| 분류 | 지표 |
|---|---|
| 품질 | task success rate, answer correctness, faithfulness |
| 검색 | context precision, context recall, hit rate, rerank gain |
| 도구 | tool selection accuracy, tool error rate, retry count |
| 비용 | input/output tokens, tool cost, model cost |
| 지연 | total latency, model latency, tool latency, retrieval latency |
| 안정성 | timeout rate, fallback rate, circuit breaker count |
| 보안 | blocked requests, policy violations, sensitive output blocks |
| 사용자 | feedback score, retry query rate, escalation rate |

### 11.2 평가 데이터셋

Agent 평가셋에는 다음 케이스가 포함되어야 한다.

- 대표 업무 성공 케이스
- 다단계 도구 사용 케이스
- 검색 근거가 필요한 케이스
- 권한이 없는 문서 요청
- 존재하지 않는 정보 요청
- 모호한 요청
- 도구 timeout
- 도구가 잘못된 값을 반환하는 케이스
- prompt injection 문서
- 고비용 반복 유도 케이스

### 11.3 배포 전 회귀 테스트

Agent 변경 시 다음을 비교한다.

- 기존 golden task 성공률
- 평균 latency
- p95 latency
- 평균 cost
- tool call 수
- fallback 비율
- policy violation 수
- citation 누락률
- hallucination 비율

## 12. 운영 아키텍처 체크리스트

### 12.1 설계 단계

- Agent의 목적과 비목적이 명확한가?
- Workflow로 충분한 문제를 Agent로 만들고 있지 않은가?
- Agent가 사용할 수 있는 tool 목록이 제한되어 있는가?
- tool별 권한과 side effect가 정의되어 있는가?
- memory 저장 정책이 정의되어 있는가?
- evaluation dataset이 있는가?
- latency/cost 목표가 있는가?
- 실패 시 fallback이 있는가?

### 12.2 구현 단계

- tool input/output schema가 엄격한가?
- 모든 tool call이 trace에 남는가?
- max turns와 timeout이 구현되어 있는가?
- 권한 검사가 Agent 이전에 수행되는가?
- 검색 결과에 citation metadata가 있는가?
- prompt와 tool schema에 version이 있는가?
- verifier 또는 output validation이 있는가?
- 민감 정보가 로그에 남지 않는가?

### 12.3 배포 단계

- staging에서 golden dataset을 통과했는가?
- 비용 한도가 설정되어 있는가?
- rate limit이 설정되어 있는가?
- rollback 가능한가?
- Agent/tool/model 버전이 고정되어 있는가?
- 운영 대시보드가 있는가?
- incident 대응 절차가 있는가?
- 사용자 feedback 수집 경로가 있는가?

### 12.4 운영 단계

- 실패 trace를 주기적으로 리뷰하는가?
- tool error rate를 모니터링하는가?
- prompt injection 시도를 추적하는가?
- 고비용 사용자/tenant를 탐지하는가?
- 평가셋을 운영 로그 기반으로 갱신하는가?
- 모델 변경 시 회귀 테스트를 수행하는가?
- 권한 정책 변경이 Agent 동작에 반영되는가?

## 13. AX-on-Mastery 적용 관점

AX-on-Mastery에서 Agent 기능은 단독 기능이 아니라 기존 RAG, 모델 인터페이스, 워크스페이스, AppSync API, 비동기 메시징, AgentCore Runtime, Gateway, Observability와 연결되어야 한다.

### 13.1 권장 논리 구성

```text
React UI
  -> AppSync API / Resolver
  -> Session & Agent Metadata Store
  -> SNS/SQS async routing
  -> Agent Runtime Interface
  -> AgentCore Runtime / Custom Runtime
  -> Tool Gateway / MCP Server
  -> Workspace Retriever / Business API / External API
  -> Trace / Audit / Evaluation Store
```

### 13.2 플랫폼 설계 포인트

| 영역 | 권장 방향 |
|---|---|
| Agent 등록 | Agent Card, tool allowlist, runtime config, version을 함께 저장 |
| Agent 실행 | session_id, agent_id, user_id, trace_id를 모든 이벤트에 포함 |
| Tool 연결 | AgentCore Gateway 또는 MCP server를 통제 지점으로 사용 |
| RAG 연결 | WorkspaceRetriever를 tool로 노출하되 권한 필터를 강제 |
| 메모리 | AgentCore Memory 또는 별도 memory store를 정책 기반으로 사용 |
| 배포 | Agent artifact, runtime, gateway, tool schema를 버전 단위로 배포 |
| 관측 | Agent run, tool call, model call, retrieval call을 하나의 trace로 연결 |
| 평가 | notebook 실습의 RAGAS/Phoenix 흐름을 Agent trace 평가로 확장 |

### 13.3 교육 흐름과 구현 흐름 연결

| 교육 항목 | 구현에서 연결되는 위치 |
|---|---|
| Day 5 Guardrails/Authorization | API resolver, retriever filter, tool gateway, output guardrail |
| Day 6 Observability | Agent trace, Phoenix/CloudWatch, tool call evaluation |
| Day 6 Workflow | deterministic orchestration, LangGraph-style state machine |
| Day 6 ReAct/ReWOO | single Agent planning/tool loop |
| Day 6 MCP | standard tool/resource exposure |
| Day 7 Agentic AI | Agent runtime, memory, planning, tool use |
| Day 7 Agentic RAG | query routing/decomposition/reflection over workspace search |
| Day 7 Multi-Agent | supervisor, agents-as-tools, hybrid orchestration |
| Day 7 Harness | hook, verifier, circuit breaker, HITL, budget control |

## 14. 안티패턴

피해야 할 설계:

- 단순 RAG로 충분한데 Multi-Agent를 도입한다.
- 모든 업무 시스템을 하나의 `execute_command` 도구로 노출한다.
- 권한 검사를 system prompt에만 의존한다.
- Agent에게 무제한 반복과 무제한 tool access를 준다.
- tool 오류를 사용자에게 숨기고 Agent가 추측하게 한다.
- 검색 근거 없이 그럴듯한 답변을 허용한다.
- trace 없이 최종 답변만 저장한다.
- 평가셋 없이 prompt를 계속 수정한다.
- 쓰기 작업에 preview/approval이 없다.
- Agent 수가 많을수록 성능이 좋아질 것이라고 가정한다.
- memory에 개인정보를 무기한 저장한다.
- MCP server를 내부 API처럼 신뢰하고 인증/권한/감사를 생략한다.

## 15. 최종 요약

좋은 AI Agent는 자율성과 통제의 균형으로 만들어진다.

교육에서는 먼저 Agent의 구성요소인 Brain, Tools, Memory, Planning을 이해하고, Workflow와 Agent의 차이를 구분해야 한다. 그 다음 Tool/MCP, Agentic RAG, Multi-Agent 패턴을 학습하되, 각 패턴이 필요한 조건과 운영 비용을 함께 다뤄야 한다.

실무에서는 Agent 자체보다 Agent를 둘러싼 아키텍처가 중요하다. 권한은 결정적으로 강제하고, 도구는 엄격한 계약으로 설계하며, 실행은 Harness로 통제하고, 모든 과정은 trace와 평가셋으로 검증해야 한다. 이 기준을 지키면 Agent는 데모용 챗봇이 아니라 운영 가능한 업무 자동화 시스템으로 발전할 수 있다.
