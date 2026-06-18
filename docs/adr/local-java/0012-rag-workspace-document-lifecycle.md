# ADR 0012: RAG workspace/document lifecycle 상태 표준화

## Status

Accepted

## Context

기존 시스템은 WorkspacesTable과 DocumentsTable에서 workspace/document 상태를 관리한다. 문서 ingest는 Step Functions와 Batch를 거쳐 submitted, processing, processed, error 같은 상태로 전이된다.

로컬 Java 애플리케이션에서도 workspace와 document 상태를 명확히 정의해야 job retry, 삭제, 재처리, 검색 가능 여부를 안정적으로 판단할 수 있다.

## Decision

workspace, document, job 상태 enum을 표준화한다.

Workspace status:

- `submitted`
- `creating`
- `ready`
- `updating`
- `error`
- `deleting`
- `deleted`

Document status:

- `submitted`
- `processing`
- `processed`
- `enabled`
- `disabled`
- `error`
- `deleting`
- `deleted`

Job status:

- `queued`
- `running`
- `succeeded`
- `failed`
- `cancelled`
- `retrying`

검색은 `workspace.status=ready`와 `document.status=processed`인 chunk를 기준으로 수행한다.

## Consequences

장점:

- 검색 가능성과 삭제 가능 조건이 명확해진다.
- ingest job failure와 document status를 연결할 수 있다.
- API 응답에서 사용자에게 진행 상태를 설명하기 쉽다.
- 재처리와 cleanup 정책을 구현하기 쉽다.

단점:

- 상태 전이 규칙을 엄격히 지켜야 한다.
- 일부 작업은 transaction boundary와 비동기 worker 사이에서 race condition을 고려해야 한다.
- legacy AWS 상태명과 완전히 동일하지 않을 수 있다.

## Alternatives Considered

1. boolean flags만 사용
   - 단순하지만 processing/error/deleting 상태를 표현하기 어렵다.
2. job status만 사용하고 document status 제거
   - 문서 목록에서 사용자 경험이 나빠진다.
3. 기존 DynamoDB 상태명을 그대로 유지
   - 일부 상태는 AWS workflow에 특화되어 로컬 도메인에 맞지 않는다.

## Related Requirements

- FR-WS-004
- FR-DOC-006
- FR-DOC-007
- FR-ING-001
- FR-ING-006
