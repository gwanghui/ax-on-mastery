# Local Java Application ADR Index

이 디렉터리는 `AX-on-Mastery-Local-Java-Application-Functional-Spec.md`를 기준으로 AX-on-Mastery를 로컬 실행 가능한 Java 백엔드 애플리케이션으로 재정의할 때의 Architecture Decision Record를 보관한다.

## ADR 목록

| ADR | 제목 | 상태 |
|---|---|---|
| [0001](0001-use-java-spring-boot-backend.md) | Java Spring Boot 백엔드 채택 | Accepted |
| [0002](0002-local-functional-equivalence-over-aws-emulation.md) | AWS 에뮬레이션보다 로컬 기능 동등성 우선 | Accepted |
| [0003](0003-rest-and-sse-api-contract.md) | REST command/query와 SSE streaming API 채택 | Accepted |
| [0004](0004-postgresql-as-system-of-record.md) | PostgreSQL을 시스템 저장소로 채택 | Accepted |
| [0005](0005-pgvector-as-primary-vector-store.md) | pgvector를 기본 vector store로 채택 | Accepted |
| [0006](0006-local-object-storage-with-minio-option.md) | 로컬 파일 저장소 우선, MinIO 선택 어댑터 | Accepted |
| [0007](0007-database-backed-job-runner.md) | DB 기반 job runner로 비동기 처리 | Accepted |
| [0008](0008-local-jwt-rbac.md) | 로컬 JWT와 RBAC로 인증/인가 처리 | Accepted |
| [0009](0009-provider-adapter-model-registry.md) | 모델 registry와 provider adapter 분리 | Accepted |
| [0010](0010-chat-session-and-streaming-event-model.md) | 채팅 세션과 streaming event 모델 표준화 | Accepted |
| [0011](0011-application-preset-chatbot.md) | 사전 구성 application chatbot 도메인 유지 | Accepted |
| [0012](0012-rag-workspace-document-lifecycle.md) | RAG workspace/document lifecycle 상태 표준화 | Accepted |
| [0013](0013-parser-and-chunker-strategy-registry.md) | parser/chunker strategy registry 채택 | Accepted |
| [0014](0014-hybrid-search-and-rerank-as-optional-capabilities.md) | Hybrid search와 rerank를 선택 기능으로 분리 | Accepted |
| [0015](0015-local-guardrail-policy-service.md) | Guardrails를 로컬 policy service로 재정의 | Accepted |
| [0016](0016-local-agent-runtime-abstraction.md) | AgentCore 대신 local agent runtime abstraction 채택 | Accepted |
| [0017](0017-observability-and-audit-baseline.md) | 관측성과 감사 로그 기준 정의 | Accepted |
| [0018](0018-soft-delete-and-retention-policy.md) | Soft delete와 retention 정책 채택 | Accepted |
| [0019](0019-ports-and-adapters-boundaries.md) | Ports and adapters 경계 채택 | Accepted |
| [0020](0020-testcontainers-and-mock-provider-testing.md) | Testcontainers와 mock provider 기반 테스트 전략 | Accepted |
| [0021](0021-embed-application-access-policy.md) | Embed application 접근 정책 분리 | Accepted |
| [0022](0022-aws-parity-as-extension-not-mvp.md) | AWS parity는 MVP가 아닌 확장 목표로 분리 | Accepted |
| [0023](0023-standard-api-error-pagination-and-filtering-contract.md) | 표준 API 오류, 페이지네이션, 필터링 계약 채택 | Accepted |
| [0024](0024-flyway-managed-relational-schema.md) | Flyway 기반 관계형 스키마 마이그레이션 채택 | Accepted |
| [0025](0025-database-managed-runtime-configuration.md) | DB 관리형 런타임 설정 채택 | Accepted |
| [0026](0026-frontend-client-decoupled-from-backend-implementation.md) | 프론트엔드를 백엔드 구현에서 분리된 API client로 유지 | Accepted |
| [0027](0027-feedback-as-first-class-chat-artifact.md) | 사용자 피드백을 채팅의 1급 데이터로 저장 | Accepted |
| [0028](0028-prompt-and-application-versioning.md) | Prompt와 application 설정 버전 관리 채택 | Accepted |
| [0029](0029-ingestion-source-connector-boundary.md) | Ingestion source connector 경계 채택 | Accepted |
| [0030](0030-job-idempotency-retry-and-cancellation.md) | Job idempotency, retry, cancellation 정책 채택 | Accepted |
| [0031](0031-local-secret-storage-boundary.md) | 로컬 secret 저장 경계 분리 | Accepted |

## ADR 상태 정의

| 상태 | 의미 |
|---|---|
| Proposed | 검토 중 |
| Accepted | 현재 기준 결정 |
| Superseded | 다른 ADR로 대체됨 |
| Deprecated | 더 이상 권장하지 않음 |

## 작성 규칙

- 각 ADR은 하나의 되돌리기 어려운 아키텍처 결정을 다룬다.
- 기능 요구사항 전체 목록은 루트의 `AX-on-Mastery-Local-Java-Application-Functional-Spec.md`를 기준으로 한다.
- 구현 계획은 ADR에 포함하지 않는다. ADR은 결정과 그 결과만 기록한다.
