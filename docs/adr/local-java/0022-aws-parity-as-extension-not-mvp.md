# ADR 0022: AWS parity는 MVP가 아닌 확장 목표로 분리

## Status

Accepted

## Context

기존 AX-on-Mastery는 AWS managed service를 폭넓게 사용한다. 모든 AWS 기능을 로컬 Java MVP에 포함하면 범위가 지나치게 커지고, 로컬 실행성 목표와 충돌한다.

특히 AgentCore 실제 배포, Kendra, Bedrock Knowledge Bases, OpenSearch Serverless, cross-region ECR/S3, CodeBuild 기반 packaging은 AWS 의존성이 강하다.

## Decision

AWS parity 기능은 MVP가 아니라 확장 목표로 분리한다.

MVP에서 제외하거나 optional adapter로 정의할 기능:

- AgentCore 실제 배포
- us-west-2 cross-region deploy
- CodeBuild/ECR agent package build
- Kendra retriever
- Bedrock Knowledge Bases retriever
- OpenSearch vector store
- RAG-X GPU parser
- OAuth agent token/JWKS

단, core domain에는 adapter를 추가할 수 있는 port를 남긴다.

## Consequences

장점:

- 로컬 Java 애플리케이션의 첫 실행 가능 범위가 명확해진다.
- AWS 계정 없이 core 기능을 검증할 수 있다.
- 이후 AWS adapter 추가 시 도메인 모델을 재사용할 수 있다.

단점:

- 기존 AWS 배포판과 완전한 기능 parity는 즉시 달성되지 않는다.
- Agent marketplace, Kendra, Bedrock KB 사용자는 별도 확장 작업이 필요하다.
- 일부 운영 특성은 로컬 구현과 다르게 동작한다.

## Alternatives Considered

1. AWS parity를 MVP에 포함
   - 원본에 가깝지만 범위와 의존성이 과도하다.
2. AWS 기능 전부 제거
   - 로컬성은 좋지만 원본 AX-on-Mastery 확장 경로를 잃는다.
3. LocalStack으로 parity 확보
   - 에뮬레이션 복잡도와 Java 백엔드 목표가 충돌한다.

## Related Requirements

- 12장 범위 제외 또는 후순위
- NFR-LOCAL-005
- NFR-MAINT-001
- NFR-MAINT-002
