# ADR 0019: Ports and adapters 경계 채택

## Status

Accepted

## Context

로컬 Java 애플리케이션은 처음에는 PostgreSQL, local filesystem, OpenAI-compatible/Ollama/vLLM, local agent runtime으로 시작한다. 그러나 기존 AX-on-Mastery의 특성상 후속 확장 단계에서 OpenSearch, Bedrock, S3, AgentCore 같은 외부 시스템을 다시 연결할 수 있어야 한다.

도메인 코드가 특정 외부 시스템에 결합되면 로컬 기능 동등성과 확장성을 동시에 만족하기 어렵다.

## Decision

도메인 core는 ports and adapters 구조를 따른다.

필수 port:

- `LlmClientPort`
- `EmbeddingClientPort`
- `RerankClientPort`
- `VectorStorePort`
- `ObjectStoragePort`
- `JobQueuePort`
- `ParserPort`
- `GuardrailPolicyPort`
- `AgentRuntimePort`

도메인 service는 port에만 의존하고, 외부 시스템 구현은 adapter 패키지에 둔다.

## Consequences

장점:

- 로컬 구현과 외부 시스템 연동을 분리할 수 있다.
- mock adapter로 테스트 가능성이 높아진다.
- AWS parity 기능을 후순위 adapter로 추가할 수 있다.
- 도메인 요구사항과 infrastructure concern이 분리된다.

단점:

- 초기 파일 수와 인터페이스 수가 늘어난다.
- 단순 CRUD 기능에는 추상화가 과해 보일 수 있다.
- port boundary를 잘못 잡으면 오히려 복잡해진다.

## Alternatives Considered

1. Layered architecture only
   - 익숙하지만 provider 교체성이 약할 수 있다.
2. 외부 SDK 직접 주입
   - 빠르게 구현 가능하지만 테스트와 확장성이 낮다.
3. Microservice 분리
   - 경계는 명확하지만 로컬 실행성이 나빠진다.

## Related Requirements

- NFR-MAINT-001
- NFR-MAINT-002
- NFR-MAINT-004
- NFR-MAINT-005
- NFR-TEST-003
