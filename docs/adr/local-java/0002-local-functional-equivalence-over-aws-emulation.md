# ADR 0002: AWS 에뮬레이션보다 로컬 기능 동등성 우선

## Status

Accepted

## Context

기존 AX-on-Mastery는 Cognito, AppSync, Lambda, SNS/SQS, DynamoDB, S3, Step Functions, Batch, Aurora, OpenSearch, Bedrock, AgentCore 등 AWS 관리형 서비스에 의존한다. 이를 로컬에서 1:1로 에뮬레이션하려면 LocalStack, MinIO, OpenSearch, PostgreSQL, Keycloak, 별도 worker runtime을 조합해야 한다.

사용자의 목적은 기존 AWS 리소스를 복제하는 것이 아니라 전체를 애플리케이션으로 정의하고 로컬 환경에서 구현 가능하게 바꾸는 것이다.

## Decision

로컬 Java 버전은 AWS 서비스의 1:1 에뮬레이션보다 사용자 기능 동등성을 우선한다.

치환 원칙은 다음과 같다.

| 기존 AWS 중심 기능 | 로컬 기능 동등성 |
|---|---|
| Cognito | local users, roles, JWT |
| AppSync Query/Mutation | Spring REST API |
| AppSync Subscription | SSE 또는 WebSocket |
| SNS/SQS | in-process event + DB-backed job |
| DynamoDB | PostgreSQL |
| S3 | local filesystem 또는 MinIO |
| Step Functions/Batch | job table + worker |
| Aurora/OpenSearch | PostgreSQL + pgvector 우선 |
| Bedrock/SageMaker | provider adapter |
| AgentCore | local agent runtime abstraction |

## Consequences

장점:

- AWS 계정 없이 core 기능을 실행할 수 있다.
- 개발자가 로컬에서 전체 end-to-end 흐름을 빠르게 이해하고 실행할 수 있다.
- 아키텍처가 애플리케이션 도메인 중심으로 단순해진다.
- AWS 재연결은 adapter 확장으로 후순위 처리할 수 있다.

단점:

- AWS 운영 특성, IAM, managed scaling, managed queue semantics는 로컬에서 동일하지 않다.
- 원본 인프라 동작과 미세하게 다른 failure mode가 생긴다.
- AWS parity 검증은 별도 통합 계층에서 다시 필요하다.

## Alternatives Considered

1. LocalStack 기반 AWS 에뮬레이션
   - 원 구조와 유사하지만 설치와 유지보수가 무겁다.
2. 완전 제품 재설계
   - 장기 제품화에는 유리하지만 기존 AX-on-Mastery 기능 대응표를 잃기 쉽다.

## Related Requirements

- NFR-LOCAL-003
- NFR-LOCAL-004
- NFR-LOCAL-005
- NFR-MAINT-002
- 11장 기존 AWS 기능의 로컬 치환 우선순위
