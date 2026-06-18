# ADR 0014: Hybrid search와 rerank를 선택 기능으로 분리

## Status

Accepted

## Context

기존 OpenSearch/Aurora 검색 구현은 vector search, keyword search, hybrid RRF, cross encoder rerank를 지원한다. 로컬 Java MVP에는 semantic search가 필수지만, hybrid search와 rerank는 provider 및 index tuning 의존성이 더 크다.

## Decision

semantic search는 기본 기능으로 포함하고, hybrid search와 rerank는 workspace별 선택 기능으로 분리한다.

정책:

- workspace는 `hybridSearch` flag를 가진다.
- workspace는 optional rerank model을 가질 수 있다.
- rerank 실패 시 기본 검색 결과를 반환하는 fail-open 정책을 허용한다.
- fullResponse mode에서는 vector score, keyword score, rerank score를 구분해 반환한다.

## Consequences

장점:

- MVP에서 semantic search를 먼저 안정화할 수 있다.
- 검색 품질 고도화 기능은 workspace별로 켤 수 있다.
- rerank provider 장애가 전체 검색 실패로 이어지지 않게 할 수 있다.

단점:

- 검색 결과 scoring model이 복잡해진다.
- 사용자는 workspace별로 검색 동작 차이를 이해해야 한다.
- PostgreSQL full text search와 vector search 병합 품질을 별도 검증해야 한다.

## Alternatives Considered

1. semantic search만 지원
   - 단순하지만 기존 고급 RAG 품질 기능을 잃는다.
2. hybrid/rerank를 항상 적용
   - 품질은 좋아질 수 있으나 비용과 latency가 증가한다.
3. OpenSearch를 기본으로 사용
   - 검색 기능은 강하지만 로컬 실행성이 낮아진다.

## Related Requirements

- FR-RET-001
- FR-RET-002
- FR-RET-003
- FR-EMB-002
- NFR-PERF-002
