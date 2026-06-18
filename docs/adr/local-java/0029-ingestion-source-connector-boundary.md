# ADR 0029: Ingestion source connector 경계 채택

## Status

Accepted

## Context

RAG 문서 등록은 파일, 직접 텍스트, QnA, website, RSS feed처럼 입력 형태가 다양하다. 입력 수집 방식과 parsing/chunking/embedding pipeline을 한 서비스에 섞으면 source type이 추가될 때마다 ingest 전체가 변경된다.

기존 시스템도 file import, website crawl, RSS, RAG-X parser 등 source와 parser 전략이 분리될 필요가 있는 구조다.

## Decision

Ingestion source connector 경계를 둔다.

각 connector는 source type별 원천 데이터를 표준 `DocumentInput` 형태로 변환한다.

기본 connector:

- file upload connector
- plain text connector
- QnA connector
- website connector
- RSS connector

connector 이후 단계는 parser/chunker/embedding/vector store pipeline이 공통으로 처리한다. connector는 vector 저장, embedding 생성, rerank 같은 후속 처리에 직접 접근하지 않는다.

## Consequences

장점:

- source type 추가가 ingest pipeline 전체 변경으로 번지지 않는다.
- website/RSS 재수집 정책과 파일 업로드 정책을 분리할 수 있다.
- parser/chunker strategy registry와 책임이 명확해진다.

단점:

- connector별 validation과 error mapping이 필요하다.
- source metadata schema를 공통화해야 한다.
- website/RSS connector는 네트워크 실패와 rate limit 정책을 별도로 다뤄야 한다.

## Alternatives Considered

1. source type별 ingest service를 별도 구현
   - 빠르게 시작할 수 있지만 embedding/vector 저장 로직 중복이 커진다.
2. 모든 입력을 파일로 변환 후 처리
   - 단순하지만 QnA, RSS, website metadata가 손실될 수 있다.
3. parser가 source 수집까지 담당
   - parser 책임이 과도해지고 테스트가 어려워진다.

## Related Requirements

- FR-DOC-001
- FR-DOC-002
- FR-DOC-003
- FR-DOC-004
- FR-DOC-005
- FR-ING-002
- FR-ING-003
- ADR 0012
- ADR 0013

