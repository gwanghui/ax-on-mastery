# ADR 0001: Java Spring Boot 백엔드 채택

## Status

Accepted

## Context

AX-on-Mastery의 기존 백엔드는 AWS Lambda Python/TypeScript, AppSync GraphQL, SNS/SQS, Step Functions, Batch로 분산되어 있다. 사용자는 로컬 환경에서 전체 기능을 재정의하되 백엔드는 Java 애플리케이션이어야 한다고 요청했다.

로컬 실행 가능한 단일 백엔드 애플리케이션은 인증, 채팅, RAG, 문서 ingest, Agent, Guardrails, 운영 기능을 하나의 실행 단위에서 제공해야 한다. 동시에 이후 외부 LLM, vector store, object storage, Agent runtime을 교체할 수 있어야 한다.

## Decision

로컬 백엔드는 Java 21 + Spring Boot 3.x 기반 애플리케이션으로 정의한다.

기본 구성은 다음을 따른다.

- Java 21
- Spring Boot 3.x
- Spring Web MVC 또는 WebFlux는 API 요구별 선택
- Spring Security
- Spring Data JPA 또는 jOOQ
- Spring Actuator
- PostgreSQL + pgvector
- Docker Compose 기반 로컬 의존성

## Consequences

장점:

- 로컬 단일 애플리케이션으로 실행성이 높다.
- 인증, REST API, SSE, DB transaction, scheduler, actuator를 표준 Spring 기능으로 처리할 수 있다.
- Java 생태계의 테스트, 관측성, 배포 도구를 활용할 수 있다.
- AWS Lambda 중심 구조보다 도메인 경계를 명확히 나누기 쉽다.

단점:

- 기존 Python SDK와 Lambda 코드를 직접 재사용하기 어렵다.
- LangChain Python 기반 구현은 Java adapter 또는 별도 provider 호출로 대체해야 한다.
- RAG-X 같은 Python-heavy 기능은 별도 process 또는 후순위 확장으로 분리해야 한다.

## Alternatives Considered

1. Python FastAPI 백엔드
   - 기존 Python RAG 코드를 재사용하기 쉽지만 사용자 조건인 Java 백엔드와 맞지 않는다.
2. Node.js/NestJS 백엔드
   - 기존 TypeScript UI/CDK 경험과 맞지만 RAG/DB/엔터프라이즈 backend 표준성은 Spring보다 낮다.
3. 기존 AWS Lambda 유지 + LocalStack
   - 원 구조와 유사하지만 로컬 설치 복잡도가 높고 Java 백엔드 조건을 만족하지 않는다.

## Related Requirements

- NFR-LOCAL-001
- NFR-LOCAL-002
- NFR-MAINT-004
- NFR-TEST-001
