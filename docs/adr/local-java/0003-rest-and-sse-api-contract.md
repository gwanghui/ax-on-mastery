# ADR 0003: REST command/query와 SSE streaming API 채택

## Status

Accepted

## Context

기존 시스템은 AppSync GraphQL Query/Mutation과 Subscription으로 API와 realtime 응답을 제공한다. 로컬 Java 애플리케이션에서는 AppSync가 없으며, GraphQL schema 자동 resolver wiring도 유지할 필요가 없다.

필요한 API 특성은 다음과 같다.

- 일반 CRUD와 조회 기능이 많다.
- 채팅 응답은 token 단위 streaming이 필요하다.
- 브라우저와 외부 SDK에서 쉽게 호출할 수 있어야 한다.
- 로컬 구현이 단순해야 한다.

## Decision

로컬 Java 애플리케이션 API는 REST command/query와 SSE streaming을 기본으로 한다.

기본 패턴:

- 조회: `GET /api/...`
- 생성/명령: `POST /api/...`
- 수정: `PATCH /api/...`
- 삭제: `DELETE /api/...`
- 채팅 실행 요청: `POST /api/chat/sessions/{id}/messages`
- streaming 구독: `GET /api/chat/runs/{runId}/events`

SSE event type은 다음을 표준화한다.

- `heartbeat`
- `token`
- `thinking`
- `tool_use`
- `final`
- `error`

## Consequences

장점:

- AppSync 없이 브라우저와 SDK에서 쉽게 사용할 수 있다.
- REST API는 도메인별 권한 제어와 문서화가 단순하다.
- SSE는 LLM token streaming에 충분하고 WebSocket보다 운영 복잡도가 낮다.
- final response와 token event ordering을 명확히 정의할 수 있다.

단점:

- GraphQL의 field selection과 schema 통합 장점은 사라진다.
- 양방향 realtime 상호작용이 필요한 Agent 기능은 WebSocket이 더 적합할 수 있다.
- 기존 Amplify GraphQL client는 그대로 재사용하기 어렵다.

## Alternatives Considered

1. GraphQL 유지
   - 기존 schema와 개념적으로 가깝지만 AppSync 없는 GraphQL Java 운영이 추가 부담이다.
2. WebSocket 단독
   - 양방향 통신에 좋지만 일반 CRUD API까지 WebSocket으로 처리하면 불필요하게 복잡하다.
3. REST only without streaming
   - 구현은 단순하지만 AX-on-Mastery의 realtime AI 경험을 잃는다.

## Related Requirements

- FR-CHAT-002
- FR-CHAT-003
- FR-AGT-002
- NFR-PERF-001
- NFR-PERF-004
