# Multi-Agent Latency 최적화 가이드

## 개요

Supervisor-Subagent 아키텍처에서 end-to-end latency를 줄이기 위한 전략을 정리한다.
본 프로젝트(ax-on-mastery)의 Supervisor Agent가 Math Agent, Agentic RAG, OpenDART Agent를 호출하는 구조에서 발생하는 latency 병목과 그 해결 방안을 다룬다.

## Latency 병목 분석

Multi-agent 시스템의 latency는 크게 세 가지 계층에서 발생한다:

```
[사용자 요청]
    ↓
[Supervisor Agent] ─── LLM 호출 #1: 라우팅 결정 (2~4s)
    ↓
[Proxy Lambda] ─── HTTP/SSE 호출 오버헤드 (0.5~2s, cold start 포함)
    ↓
[Subagent] ─── LLM 호출 #2~N: 실제 작업 수행 (3~15s)
    ↓
[Supervisor Agent] ─── LLM 호출 #N+1: 결과 합성 (2~4s)
    ↓
[사용자 응답]
```

### 주요 병목 요인

| 계층 | 병목 | 체감 영향 |
|------|------|-----------|
| LLM 호출 횟수 | Supervisor 라우팅 + Subagent 작업 + 결과 합성 | 각 호출당 2~4초 |
| Subagent 내부 파이프라인 | 불필요한 단계 실행 (Verify, Explain 등) | 5~10초 추가 |
| Lambda cold start | Proxy Lambda 초기화 | 1~3초 (첫 호출) |
| 순차 호출 | Subagent를 하나씩 순서대로 호출 | 선형 증가 |
| 프레임워크 오버헤드 | CrewAI 등 orchestration 프레임워크 자체 latency | 1~3초 |

## 최적화 전략

### 전략 1: Subagent 모드 분리 (현재 적용됨)

Subagent로 호출될 때와 standalone으로 호출될 때의 실행 경로를 분리한다.

Subagent 모드에서는 Supervisor가 결과를 합성하므로, 개별 agent가 자체적으로 요약/검증/설명 단계를 수행할 필요가 없다.

적용 사례:
- Math Agent: subagent 모드에서 Solver만 실행, Verify/Explain 스킵
- OpenDART Agent: `skip_summary=True`로 재무 데이터 원본 JSON 반환, LLM 요약 스킵
- Agentic RAG: subagent 모드에서 thinking 메시지 스킵, 검색 결과만 반환

```
Standalone: Solve → Verify → Explain → 사용자 응답 (12~15s)
Subagent:   Solve → 결과 반환 (3~5s)
```

평가: 이 접근은 올바른 방향이다. [AWS Prescriptive Guidance의 multi-agent collaboration 패턴](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-patterns/multi-agent-collaboration.html)에서도 각 agent는 자신의 전문 영역에 집중하고, 합성은 supervisor가 담당하는 구조를 권장한다.

### 전략 2: Strands 전환 (적용됨)

CrewAI에서 Strands Agents SDK로 전환하여 프레임워크 오버헤드를 줄이고 코드를 단순화했다.

적용 사례:
- Math Agent: CrewAI 3-Agent 파이프라인(460줄) → Strands 단일 Agent(180줄). subagent/standalone 분기가 system prompt 차이만으로 처리됨
- Agentic RAG: Agent 싱글턴 제거, 동적 모델 선택 작동, subagent 로직 분리 (640줄 → 280줄)
- Supervisor Agent: invoke 함수 470줄 → 30줄. StreamProcessor 클래스로 이벤트 처리 통합 (654줄 → 492줄)

Strands 전환의 이점:
- Bedrock Converse API 네이티브 통합 (LiteLLM 중간 레이어 불필요)
- `@tool` 데코레이터로 tool 정의 간소화 (docstring → JSON Schema 자동 변환)
- CrewAI + Haiku 모델 호환성 문제 자체가 사라짐
- `CacheConfig(strategy="auto")`로 prompt caching 네이티브 지원

전환하지 않은 agent:
- OpenDART Agent: deterministic workflow (process_input → get_financial → summarize)로 Strands의 ReAct loop이 불필요. LangGraph StateGraph가 적합

### 전략 3: 병렬 Subagent 호출 (미적용, 권장)

현재 Supervisor는 subagent를 순차적으로 호출한다. 독립적인 subagent 호출은 병렬로 실행하면 wall time을 크게 줄일 수 있다.

```
순차 호출:
  Math Agent (5s) → OpenDART Agent (8s) → Agentic RAG (4s) = 17s

병렬 호출:
  Math Agent (5s)  ─┐
  OpenDART Agent (8s) ─┼→ max(5, 8, 4) = 8s
  Agentic RAG (4s) ─┘
```

[LangGraph의 fan-out/fan-in 패턴](https://markaicode.com/langgraph-parallel-fan-out-fan-in/)에서는 이 구조로 60%까지 latency를 줄인 사례가 보고되었다. [focused.io의 분석](https://focused.io/lab/your-customer-service-bot-is-slow-because-its-single-threaded)에서도 3개 research agent를 병렬화하여 12초 → 6.5초(45% 감소)를 달성했다.

구현 방법:
- LangGraph: `Send` API 또는 static fan-out edges 사용
- Python asyncio: `asyncio.gather()`로 여러 subagent 동시 호출
- AWS Step Functions: Parallel state로 Lambda 동시 실행

주의사항:
- 병렬 호출 시 state 병합 로직 필요 (`Annotated[list, operator.add]` 패턴)
- Bedrock API throttling 한도 확인 필요 (동시 호출 수 제한)
- 결과 간 의존성이 있는 경우 병렬화 불가 (예: RAG 결과를 Math Agent에 전달해야 하는 경우)

### 전략 4: Lambda Cold Start 최소화

[AWS 공식 문서](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-advanced-performance.html)에서 권장하는 방법:

- Provisioned Concurrency: Proxy Lambda에 provisioned concurrency 설정으로 cold start 제거
- 같은 리전 배치: Lambda와 Bedrock endpoint를 동일 리전에 배치
- 패키지 최적화: Lambda 배포 패키지 크기 최소화, 불필요한 의존성 제거
- Lambda SnapStart: Java 런타임 사용 시 SnapStart로 초기화 시간 단축

```
Cold start 포함: ~3s (첫 호출)
Provisioned Concurrency: ~0.1s (항상)
```

### 전략 5: Bedrock Latency-Optimized Inference

[Bedrock latency-optimized inference](https://docs.aws.amazon.com/bedrock/latest/userguide/latency-optimized-inference.html)를 사용하면 모델 추론 자체의 latency를 줄일 수 있다.

```python
response = bedrock.converse(
    modelId=model_id,
    messages=messages,
    performanceConfig={"latency": "optimized"}  # latency 최적화 모드
)
```

지원 모델 (preview):
- Amazon Nova Pro
- Anthropic Claude 3.5 Haiku
- Meta Llama 3.1 70B/405B

제한사항:
- us-east-2, us-west-2 리전에서만 사용 가능 (cross-region inference 필요)
- 사용량 quota 초과 시 standard latency로 fallback
- ap-northeast-2에서 직접 사용 불가, cross-region inference profile 설정 필요

### 전략 6: 응답 프로토콜 통일

Subagent 간 응답 형식을 통일하면 Supervisor의 파싱 오버헤드와 재시도를 줄일 수 있다.

현재 적용된 프로토콜:
```json
{
  "type": "result",
  "data": "<JSON string 또는 텍스트>",
  "metadata": {
    "mode": "subagent",
    "status": "success"
  }
}
```

이전에는 agent마다 `"type": "documents"`, `"type": "content"` 등 다른 형식을 사용하여 Supervisor가 결과를 해석하지 못하고 반복 호출하는 문제가 있었다. 프로토콜 통일로 불필요한 재시도를 방지한다.

### 전략 7: Prompt Caching (적용됨)

[Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)을 적용하여 반복되는 system prompt와 tool definitions의 입력 토큰 비용과 latency를 줄인다.

적용 방법:
- Strands agent: `BedrockModel(cache_config=CacheConfig(strategy="auto"))` — 자동으로 system prompt + tool schema에 cachePoint 삽입
- Bedrock Converse API 직접 호출 (OpenDART): system 배열에 `{"cachePoint": {"type": "default"}}` 추가

```python
# Strands (math_agent, agentic_rag, supervisor)
bedrock_model = BedrockModel(
    model_id=model_id,
    cache_config=CacheConfig(strategy="auto"),
)

# Bedrock Converse API 직접 호출 (opendart)
kwargs["system"] = [
    {"text": system_prompt},
    {"cachePoint": {"type": "default"}},
]
```

효과 ([AWS 공식 블로그](https://aws.amazon.com/blogs/machine-learning/effectively-use-prompt-caching-on-amazon-bedrock/)):
- 입력 토큰 비용 최대 90% 절감 (캐시 히트 시)
- latency 최대 85% 개선 (첫 호출 이후)
- TTL 5분 (캐시 히트마다 리셋)

특히 supervisor agent에서 효과가 크다. MCP Gateway의 tool schema가 수십 개 tool definition을 포함하며, 이것이 매 호출마다 재전송되던 것이 캐싱된다.

### 전략 8: Subagent 응답 압축 (적용됨)

각 subagent가 `mode=subagent`로 호출될 때, supervisor에게 전달하는 응답을 자체적으로 압축한다. Proxy Lambda가 아닌 각 subagent에서 처리하는 것이 원칙이다 — supervisor는 어떤 agent가 붙을지 모르므로 특정 agent 응답 구조에 의존하면 안 된다.

적용 사례:
- Agentic RAG: document content를 1500자로 제한, 불필요한 메타데이터(chunk_id, document_id, path, score) 제거. title과 content만 반환
- OpenDART: 재무 데이터에서 빈 값(`""`, `None`, `[]`, `{}`) 항목 제거
- Math Agent: 이미 간결한 텍스트 결과만 반환하므로 추가 작업 불필요

### 전략 9: Proxy Lambda 제거 (불가, 아키텍처 제약)

현재 통신 경로: `Supervisor → MCP Gateway → Proxy Lambda → AgentCore Runtime`

Proxy Lambda를 제거하고 Gateway에서 AgentCore Runtime을 직접 호출할 수 있는지 조사한 결과, 현재 아키텍처에서는 불가능하다.

AgentCore Gateway가 지원하는 target 유형 ([공식 문서](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-supported-targets.html)):
1. Lambda function
2. API Gateway REST API stage
3. OpenAPI schema
4. Smithy model
5. MCP server (외부 MCP 서버 URL)

"AgentCore Runtime"이라는 target 유형은 존재하지 않는다. MCP server target이 가장 가까운 대안이지만, AgentCore Runtime은 SSE 기반 HTTP endpoint를 노출할 뿐 MCP 프로토콜을 네이티브로 지원하지 않는다. Runtime을 MCP server로 동작시키려면 `BedrockAgentCoreApp` 패턴을 완전히 바꿔야 한다.

결론: Proxy Lambda는 "궁여지책"이 맞으며, 현재로서는 유일한 방법이다.

향후 가능성:
- AgentCore Runtime이 MCP server 모드를 네이티브 지원하면 MCP server target으로 직접 등록 가능
- A2A protocol이 성숙하면 Gateway 없이 agent 간 직접 통신 가능 ([AWS 블로그](https://aws.amazon.com/blogs/machine-learning/introducing-agent-to-agent-protocol-support-in-amazon-bedrock-agentcore-runtime/))

### 전략 10: Agent 간 통신 비용 분석

Multi-agent 시스템의 근본적인 비용 구조를 이해해야 한다.

현재 통신 흐름 (subagent 1개 호출 시):
```
1. Supervisor LLM → 라우팅 결정 (LLM 호출 #1, 2~4s)
2. Supervisor → MCP Gateway → Proxy Lambda → Subagent Runtime (HTTP 왕복)
3. Subagent LLM → tool 호출 → 결과 생성 (LLM 호출 #2, 3~10s)
4. Subagent → Proxy Lambda → MCP Gateway → Supervisor (SSE 응답)
5. Supervisor LLM → 결과 합성 (LLM 호출 #3, 2~4s)
```
총 LLM 호출 3회 + HTTP 왕복 2회. 최소 7~18초.

비용 절감 방법 (효과 순):

| 방법 | 효과 | 적용 상태 |
|------|------|-----------|
| Prompt caching | 비용 40~80%↓, latency 13~31%↓ | ✅ 적용됨 |
| Subagent 응답 압축 | 토큰 20%↓ | ✅ 적용됨 |
| Subagent 모드 분리 | LLM 호출 1~2회 절약 | ✅ 적용됨 |
| In-process 통합 (agents-as-tools) | latency 50%↓ | ❌ 독립 배포 불가 trade-off |
| Proxy Lambda 제거 | latency 1~3s↓ | ❌ Gateway 아키텍처 제약 |
| A2A protocol | 장기적 개선 | ❌ 아직 초기 단계 |

참고 연구:
- [AgentPrune](https://openreview.net/forum?id=LkzuPorQ5L): agent 간 통신에서 중복 메시지 제거로 토큰 21% 절감
- [jaime.win 실험](https://jaime.win/agent-orchestration-lessons/): prompt caching으로 41~80% 비용 절감, 13~31% latency 개선
- MCP metadata가 전체 토큰의 40% 차지 가능 — tool schema 최적화 필요

### 전략 11: 모델 선택 최적화

작업 복잡도에 따라 모델을 차등 적용한다:

| 작업 유형 | 권장 모델 | 이유 |
|-----------|-----------|------|
| Supervisor 라우팅 | Claude 3.5 Haiku | 빠른 분류, 낮은 latency |
| 단순 계산 (subagent) | Claude 3.5 Haiku | tool calling 위주, 추론 부담 적음 |
| 복잡한 분석/요약 | Claude Sonnet 4 | 품질 중요, latency 허용 |
| 재무 데이터 요약 | Claude Sonnet 4 | 정확성 중요 |

Supervisor의 라우팅 결정은 상대적으로 단순하므로 Haiku 같은 경량 모델을 사용하면 2~4초 → 0.5~1초로 줄일 수 있다.

## 현재 구현 평가

### 적용 완료

1. Subagent 모드 분리: 불필요한 단계를 스킵하여 latency를 크게 줄임
2. 응답 프로토콜 통일: `"type": "result"`로 통일하여 Supervisor 재시도 방지
3. Strands 전환: Math Agent, Agentic RAG, Supervisor를 Strands로 전환하여 코드 단순화 및 프레임워크 오버헤드 제거
4. Prompt caching: 전체 agent에 Bedrock prompt caching 적용 (Strands `CacheConfig` + Converse API `cachePoint`)
5. Subagent 응답 압축: 각 subagent에서 자체적으로 불필요한 메타데이터 제거, content 길이 제한
6. 모델 통일: 전체 agent의 default model을 `us.anthropic.claude-sonnet-4-5-20250929-v1:0`으로 통일

### 추가 개선 가능 영역

1. 병렬 subagent 호출: 독립적인 subagent를 동시에 호출하는 구조 도입
2. Supervisor 모델 경량화: 라우팅 전용 경량 모델(Haiku) 사용
3. Provisioned Concurrency: Proxy Lambda에 적용하여 cold start 제거
4. OpenDART 복수 회사 병렬 호출: 현재 순차 `call_dart_api`를 `asyncio.gather`로 병렬화
5. 캐싱: 동일 기업/연도 재무 데이터를 DynamoDB/ElastiCache에 캐싱
6. A2A protocol: agent 간 직접 통신으로 MCP Gateway + Proxy Lambda hop 제거 (장기)

## 참고 자료

- [AgentCore Gateway Performance Optimization](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-advanced-performance.html) - AWS 공식 문서
- [AgentCore Gateway Supported Targets](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-supported-targets.html) - AWS 공식 문서
- [Bedrock Prompt Caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) - AWS 공식 문서
- [Effectively Use Prompt Caching on Amazon Bedrock](https://aws.amazon.com/blogs/machine-learning/effectively-use-prompt-caching-on-amazon-bedrock/) - AWS 블로그
- [Multi-agent Collaboration Patterns](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-patterns/multi-agent-collaboration.html) - AWS Prescriptive Guidance
- [Multi-Agent Collaboration Patterns with Strands Agents](https://aws.amazon.com/blogs/machine-learning/multi-agent-collaboration-patterns-with-strands-agents-and-amazon-nova/) - AWS 블로그
- [Strands Agents 1.0](https://aws.amazon.com/blogs/opensource/introducing-strands-agents-1-0-production-ready-multi-agent-orchestration-made-simple/) - AWS Open Source 블로그
- [A2A Protocol Support in AgentCore Runtime](https://aws.amazon.com/blogs/machine-learning/introducing-agent-to-agent-protocol-support-in-amazon-bedrock-agentcore-runtime/) - AWS 블로그
- [Bedrock Latency-Optimized Inference](https://docs.aws.amazon.com/bedrock/latest/userguide/latency-optimized-inference.html) - AWS 공식 문서
- [AgentCore Runtime Invoke Best Practices](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-invoke-agent.html) - AWS 공식 문서
- [LangGraph Parallel Fan-Out/Fan-In](https://markaicode.com/langgraph-parallel-fan-out-fan-in/) - LangGraph 병렬 실행 패턴
- [Parallel Sub-Agent Pattern Analysis](https://focused.io/lab/your-customer-service-bot-is-slow-because-its-single-threaded) - focused.io
- [Experiments on Building Agentic Systems](https://jaime.win/agent-orchestration-lessons/) - prompt caching 비용 분석
- [AgentPrune: Economical Communication Pipeline](https://openreview.net/forum?id=LkzuPorQ5L) - agent 간 통신 최적화 논문
- [Optimizing Sequential Multi-Step Tasks with Parallel LLM Agents](https://arxiv.org/html/2507.08944v1) - arXiv
- [Learning Latency-Aware Orchestration for Parallel Multi-Agent Systems](https://arxiv.org/html/2601.10560) - arXiv
