# ADR 0006: 로컬 파일 저장소 우선, MinIO 선택 어댑터

## Status

Accepted

## Context

기존 시스템은 S3를 사용해 채팅 첨부 파일, RAG 원본 파일, processing artifacts, chunks, Agent source zip을 저장한다. 로컬 환경에서는 S3를 필수 의존성으로 둘 필요가 없다.

필요한 파일 저장 기능은 다음과 같다.

- 업로드 파일 저장
- 문서 원문 읽기
- parser intermediate artifact 저장
- chunk/archive 저장
- 파일 접근 URL 또는 다운로드 API 제공

## Decision

기본 object storage는 local filesystem으로 한다. S3 호환이 필요한 경우 MinIO adapter를 선택적으로 제공할 수 있도록 `ObjectStoragePort`로 분리한다.

기본 local path convention:

```text
data/
  files/{ownerId}/{fileId}/{originalName}
  workspaces/{workspaceId}/documents/{documentId}/content
  workspaces/{workspaceId}/documents/{documentId}/chunks/{chunkId}.txt
  workspaces/{workspaceId}/artifacts/
```

## Consequences

장점:

- 별도 object storage 없이 로컬 실행 가능하다.
- 파일 경로를 명확히 추적할 수 있다.
- 개발자가 processing artifact를 직접 확인하기 쉽다.
- 후속 확장 단계에서 MinIO/S3로 전환하기 쉽다.

단점:

- 다중 인스턴스 운영에는 적합하지 않다.
- 파일 권한, cleanup, path traversal 방어를 애플리케이션이 직접 책임져야 한다.
- S3 presigned URL과 동일한 보안 모델은 아니다.

## Alternatives Considered

1. MinIO 기본 채택
   - S3 호환성은 좋지만 로컬 의존성이 늘어난다.
2. PostgreSQL bytea 저장
   - 백업은 단순하지만 대형 파일과 streaming 처리에 부적합하다.
3. S3 직접 사용
   - 로컬 실행 목표와 맞지 않는다.

## Related Requirements

- FR-CHAT-006
- FR-DOC-001
- FR-ING-002
- NFR-LOCAL-003
- NFR-SEC-003
