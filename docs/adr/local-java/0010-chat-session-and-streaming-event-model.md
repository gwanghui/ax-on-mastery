# ADR 0010: 채팅 세션과 streaming event 모델 표준화

## Status

Accepted

## Context

기존 시스템은 SNS/SQS와 AppSync subscription을 통해 token, final_response, heartbeat, thinking_step, agent_tool_use 이벤트를 전달한다. UI는 sequenceNumber 기준으로 token을 정렬하고 final 이후 token을 무시한다.

로컬 Java 애플리케이션도 일반 채팅, RAG 채팅, application chat, agent 실행에서 같은 streaming 경험을 제공해야 한다.

## Decision

채팅 runtime은 표준 세션/메시지 모델과 표준 streaming event 모델을 사용한다.

세션:

- `ChatSession`
- `ChatMessage`
- `ChatRun`

event type:

- `heartbeat`
- `token`
- `thinking`
- `tool_use`
- `final`
- `error`

event 필수 필드:

- runId
- sessionId
- sequenceNumber
- type
- timestamp
- data

final event는 content, metadata, usage, sources를 포함한다.

## Consequences

장점:

- 일반 LLM, RAG, Agent 응답을 같은 UI 처리 경로로 통합할 수 있다.
- 기존 UI의 token ordering 개념을 유지할 수 있다.
- 외부 SDK도 동일한 streaming contract를 사용할 수 있다.

단점:

- provider별 streaming 응답을 표준 이벤트로 변환하는 adapter 코드가 필요하다.
- sequenceNumber는 run 단위로 정확히 관리해야 한다.
- final event 저장과 streaming token 저장 정책을 별도로 결정해야 한다.

## Alternatives Considered

1. provider raw stream 그대로 전달
   - 구현은 빠르지만 UI/SDK가 provider별 처리를 해야 한다.
2. final response only
   - 단순하지만 AX-on-Mastery의 realtime 경험을 잃는다.
3. WebSocket message model만 사용
   - Agent에는 좋지만 일반 chat에는 SSE보다 복잡하다.

## Related Requirements

- FR-CHAT-001
- FR-CHAT-002
- FR-CHAT-003
- FR-CHAT-004
- FR-AGT-002
- NFR-REL-004
