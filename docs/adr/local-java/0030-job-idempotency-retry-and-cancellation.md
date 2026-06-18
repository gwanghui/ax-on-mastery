# ADR 0030: Job idempotency, retry, cancellation 정책 채택

## Status

Accepted

## Context

Ingestion, embedding, website/RSS 수집, agent 실행, batch성 유지보수 작업은 비동기 job으로 처리된다. 로컬 DB 기반 job runner는 SQS/Step Functions와 달리 중복 실행, worker crash, 재시도, 취소 상태를 애플리케이션 레벨에서 직접 관리해야 한다.

단순히 `PENDING/RUNNING/SUCCEEDED/FAILED`만 관리하면 문서 중복 등록, embedding 중복 생성, partial failure 복구 문제가 생긴다.

## Decision

Job runner는 idempotency, retry, cancellation 정책을 명시적으로 가진다.

정책:

- 외부 요청으로 생성되는 job은 `idempotencyKey`를 선택적으로 받는다.
- job step은 재실행 가능하도록 입력과 산출물 reference를 저장한다.
- retry는 최대 횟수, backoff, 재시도 가능 오류 여부를 기준으로 결정한다.
- cancellation은 `CANCEL_REQUESTED` 상태를 거쳐 worker가 안전 지점에서 중단한다.
- worker crash 복구를 위해 lease timeout이 지난 `RUNNING` job은 재획득 가능하게 한다.
- job 결과는 성공/실패 여부와 함께 단계별 error summary를 남긴다.

## Consequences

장점:

- 사용자가 같은 파일/URL을 반복 제출해도 중복 처리 위험을 줄일 수 있다.
- worker crash 후에도 job을 복구할 수 있다.
- admin job 관리 화면에서 retry/cancel 동작을 일관되게 제공할 수 있다.

단점:

- job 상태 모델과 worker 구현이 복잡해진다.
- 모든 step이 idempotent하도록 설계되어야 한다.
- cancellation 즉시성이 낮을 수 있다.

## Alternatives Considered

1. 단순 fire-and-forget background task
   - 구현은 쉽지만 실패 추적과 재시도가 어렵다.
2. 외부 queue 시스템 필수화
   - 운영 안정성은 좋지만 로컬 실행성 목표와 충돌한다.
3. 실패 시 전체 job을 처음부터 재실행
   - 단순하지만 큰 문서 ingest 비용이 커지고 중복 산출물이 생길 수 있다.

## Related Requirements

- FR-ING-001
- FR-ING-006
- FR-OPS-002
- NFR-REL-001
- NFR-REL-002
- ADR 0007
- ADR 0012

