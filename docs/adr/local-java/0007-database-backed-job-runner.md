# ADR 0007: DB 기반 job runner로 비동기 처리

## Status

Accepted

## Context

기존 시스템은 SNS/SQS, Step Functions, AWS Batch를 사용해 모델 요청과 문서 ingest를 비동기로 처리한다. 로컬 Java 애플리케이션에서는 이 구조를 그대로 유지하지 않는다.

로컬에서 필요한 비동기 처리 기능은 다음과 같다.

- 문서 parsing/chunking/embedding/vector 저장
- website crawling
- RSS ingest
- reindex
- document deletion cleanup
- job retry/cancel/status 조회

## Decision

비동기 처리는 PostgreSQL `ingest_jobs` 테이블과 Spring worker/scheduler를 사용하는 DB 기반 job runner로 처리한다.

기본 상태:

- `queued`
- `running`
- `succeeded`
- `failed`
- `cancelled`
- `retrying`

worker는 다음 원칙을 따른다.

- active job 중복 실행 방지
- retry count와 lastError 저장
- 단계별 progress 저장
- cooperative cancellation
- document/workspace 상태 전이와 transaction 연계

## Consequences

장점:

- 별도 queue 없이 로컬 실행 가능하다.
- job 상태와 audit이 DB에 남아 디버깅이 쉽다.
- Step Functions 없이도 처리 상태 전이를 명시할 수 있다.
- 테스트가 쉽다.

단점:

- 고처리량 queue semantics는 SQS보다 약하다.
- worker concurrency, lock, stale job recovery를 직접 설계해야 한다.
- 장기 실행 job에는 별도 process 분리가 필요할 수 있다.

## Alternatives Considered

1. RabbitMQ 또는 Kafka
   - 확장성은 좋지만 로컬 MVP에는 과하다.
2. in-memory executor only
   - 단순하지만 재시작 시 job 상태를 잃는다.
3. Temporal/Camunda
   - workflow에는 강하지만 운영 부담이 크다.

## Related Requirements

- FR-ING-001
- FR-ING-006
- FR-OPS-002
- NFR-REL-001
- NFR-REL-002
- NFR-PERF-003
