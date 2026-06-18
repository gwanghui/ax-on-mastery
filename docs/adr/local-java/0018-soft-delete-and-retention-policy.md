# ADR 0018: Soft delete와 retention 정책 채택

## Status

Accepted

## Context

기존 시스템은 DynamoDB/S3 removal policy와 retained resources를 CDK config로 제어한다. 로컬 Java 애플리케이션에서는 사용자, application, sessions, documents, audit events 등 데이터 삭제 정책을 애플리케이션 도메인에서 정의해야 한다.

특히 application 설정 변경, 세션 이력, 감사 로그는 사후 추적을 위해 보존이 필요하다.

## Decision

핵심 도메인 데이터는 soft delete를 기본으로 한다. 물리 삭제는 storage cleanup과 retention worker를 통해 별도 수행한다.

Soft delete 대상:

- users
- applications
- chat sessions
- workspaces
- documents
- agents

보존 대상:

- audit events
- chat final messages
- feedback
- job history

물리 삭제 대상:

- orphan files
- deleted document chunks
- expired temporary uploads
- configured retention을 지난 artifacts

## Consequences

장점:

- 운영 중 실수로 인한 데이터 손실을 줄인다.
- application 설정과 세션 이력을 추적할 수 있다.
- audit 요구사항과 잘 맞는다.

단점:

- 쿼리마다 deleted/active 필터를 고려해야 한다.
- storage cleanup worker가 필요하다.
- 개인정보 삭제 요청에는 별도 hard delete 정책이 필요할 수 있다.

## Alternatives Considered

1. 즉시 물리 삭제
   - 단순하지만 복구와 감사가 어렵다.
2. 모든 데이터 영구 보존
   - 감사에는 좋지만 저장 비용과 개인정보 문제가 생긴다.
3. 도메인별 임의 정책
   - 일관성이 떨어져 유지보수가 어렵다.

## Related Requirements

- FR-AUTH-002
- FR-APP-002
- FR-DOC-007
- FR-OPS-003
- FR-OPS-004
- NFR-REL-005
