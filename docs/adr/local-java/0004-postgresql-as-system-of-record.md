# ADR 0004: PostgreSQL을 시스템 저장소로 채택

## Status

Accepted

## Context

기존 시스템은 DynamoDB 테이블을 사용해 sessions, applications, workspaces, documents, agents, teams 등을 저장한다. 로컬 Java 애플리케이션에서는 DynamoDB를 필수 의존성으로 유지하지 않는다.

필요한 저장 특성은 다음과 같다.

- 관계형 질의가 많다.
- 역할/애플리케이션/workspace/document/session 간 관계가 명확하다.
- 로컬 실행과 테스트가 쉬워야 한다.
- vector 검색을 같은 DB에서 처리할 수 있으면 운영이 단순해진다.

## Decision

PostgreSQL을 로컬 Java 애플리케이션의 system of record로 채택한다.

PostgreSQL에는 다음 데이터를 저장한다.

- users, roles, user_roles
- models
- applications
- chat_sessions, chat_messages
- workspaces
- documents
- document_chunks
- ingest_jobs
- files
- agents, agent_teams
- guardrail_policies
- feedback
- audit_events
- system_settings

## Consequences

장점:

- 로컬 Docker Compose로 쉽게 실행할 수 있다.
- transaction과 relational integrity를 활용할 수 있다.
- JSONB를 사용해 기존 DynamoDB의 flexible metadata를 일부 보존할 수 있다.
- pgvector와 함께 사용해 vector store까지 단순화할 수 있다.

단점:

- DynamoDB의 scale-out 모델과 다르다.
- 기존 GSI 기반 access pattern은 SQL index로 재설계해야 한다.
- document chunk 대량 저장 시 index와 vacuum 튜닝이 필요하다.

## Alternatives Considered

1. DynamoDB Local
   - 기존 구조와 유사하지만 관계형 도메인 요구와 로컬 SQL 분석에 불리하다.
2. H2/SQLite
   - 가볍지만 pgvector, full text, production parity가 낮다.
3. MongoDB
   - metadata 저장은 쉽지만 vector/search와 transaction 요구에서 PostgreSQL보다 불리하다.

## Related Requirements

- FR-CHAT-004
- FR-APP-001
- FR-WS-001
- FR-DOC-006
- FR-ING-001
- NFR-LOCAL-003
- NFR-TEST-002
