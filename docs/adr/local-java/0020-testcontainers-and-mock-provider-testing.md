# ADR 0020: Testcontainers와 mock provider 기반 테스트 전략

## Status

Accepted

## Context

로컬 Java 애플리케이션은 PostgreSQL + pgvector, LLM provider, embedding provider, file storage, job runner를 포함한다. 외부 LLM provider에 의존하는 테스트는 느리고 불안정하며 비용이 발생할 수 있다.

반면 vector search와 권한 검사는 실제 DB behavior가 중요하다.

## Decision

테스트 전략은 Testcontainers와 mock provider를 조합한다.

기준:

- PostgreSQL/pgvector 통합 테스트는 Testcontainers로 수행한다.
- LLM, embedding, rerank provider는 mock adapter를 기본 테스트 구현으로 사용한다.
- ingest pipeline은 작은 fixture 문서로 end-to-end 테스트한다.
- 권한 matrix는 API integration test로 검증한다.
- SSE streaming은 event order와 final event를 테스트한다.

## Consequences

장점:

- vector SQL과 migration을 실제 DB로 검증할 수 있다.
- LLM 비용과 외부 장애 없이 테스트가 안정적이다.
- 로컬 개발자와 CI가 같은 테스트 전략을 사용할 수 있다.

단점:

- Testcontainers 실행 환경에는 Docker가 필요하다.
- provider 실제 호환성은 별도 contract/integration 테스트가 필요하다.
- mock embedding은 실제 검색 품질을 보장하지 않는다.

## Alternatives Considered

1. H2 기반 테스트
   - 빠르지만 pgvector와 PostgreSQL behavior를 검증할 수 없다.
2. 실제 provider API만 사용
   - 현실성은 높지만 비용과 불안정성이 크다.
3. 단위 테스트만 사용
   - 빠르지만 ingest/search 권한 통합 결함을 놓치기 쉽다.

## Related Requirements

- NFR-TEST-001
- NFR-TEST-002
- NFR-TEST-003
- NFR-TEST-004
- NFR-TEST-005
