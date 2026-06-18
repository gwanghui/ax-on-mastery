# ADR 0005: pgvector를 기본 vector store로 채택

## Status

Accepted

## Context

기존 AX-on-Mastery는 Aurora pgvector, OpenSearch, Kendra, Bedrock Knowledge Bases, Neo4j 등 여러 검색 엔진을 지원한다. 로컬 Java 애플리케이션에서 이 모든 엔진을 처음부터 구현하면 설치와 운영이 과도하게 복잡해진다.

로컬 기능 동등 MVP에는 semantic search, RAG context retrieval, chunk metadata 반환이 필요하다.

## Decision

로컬 Java 애플리케이션의 기본 vector store는 PostgreSQL + pgvector로 한다.

기본 정책:

- `document_chunks` 테이블에 embedding vector를 저장한다.
- workspaceId, documentId, content, metadata, embedding, score 계산에 필요한 필드를 둔다.
- vector distance metric은 cosine 또는 l2를 지원한다.
- OpenSearch, Kendra, Bedrock KB, Neo4j는 확장 adapter로 분리한다.

## Consequences

장점:

- PostgreSQL 하나로 system of record와 vector store를 통합할 수 있다.
- 로컬 실행이 단순하다.
- Testcontainers로 통합 테스트가 쉽다.
- 10만 chunk 이하 로컬 개발 규모에는 충분하다.

단점:

- OpenSearch의 고급 hybrid search, filtering, large-scale indexing 기능은 제한된다.
- RAG-X multimodal content type 분리 검색은 별도 schema 설계가 필요하다.
- 대규모 운영에서는 dedicated vector search engine이 필요할 수 있다.

## Alternatives Considered

1. OpenSearch 기본 채택
   - 고급 검색에는 유리하지만 로컬 실행과 운영이 무겁다.
2. 인메모리 vector store
   - 테스트는 쉽지만 지속성과 실제 기능 동등성이 낮다.
3. Chroma/Qdrant
   - vector store 전용으로 좋지만 PostgreSQL과 별도 운영이 필요하다.

## Related Requirements

- FR-ING-005
- FR-RET-001
- FR-RET-002
- NFR-LOCAL-003
- NFR-PERF-002
- NFR-TEST-002
