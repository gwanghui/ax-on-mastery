# ADR 0024: Flyway 기반 관계형 스키마 마이그레이션 채택

## Status

Accepted

## Context

로컬 Java 애플리케이션은 PostgreSQL을 시스템 저장소로 사용한다. Auth, model registry, chat, application, workspace, document, job, agent, guardrails, audit 데이터가 모두 관계형 스키마에 의존하므로 schema drift가 생기면 실행 안정성이 떨어진다.

개발자는 Docker Compose로 로컬 DB를 띄우고 반복적으로 애플리케이션을 실행해야 한다. 테스트 환경도 동일한 스키마를 사용해야 한다.

## Decision

DB schema 변경은 Flyway migration으로 관리한다.

정책:

- 모든 테이블, 인덱스, enum 대체 check constraint, pgvector extension 활성화는 migration으로 선언한다.
- seed data는 운영 필수 기본값과 demo/sample data를 분리한다.
- migration 파일은 되돌릴 수 없는 변경을 피하고, 필요한 경우 expand-and-contract 방식으로 나눈다.
- 테스트는 애플리케이션 시작 시점의 JPA 자동 DDL에 의존하지 않는다.

## Consequences

장점:

- 개발, 테스트, 로컬 운영 스키마가 같은 절차로 생성된다.
- pgvector index, job lease index, audit 조회 index 같은 성능 관련 구조를 명시적으로 관리할 수 있다.
- 배포 전 schema 변경 리뷰가 가능하다.

단점:

- 작은 필드 추가도 migration 파일을 작성해야 한다.
- 잘못 배포된 migration은 단순 코드 수정보다 복구가 어렵다.
- 테스트 fixture와 seed data 경계 관리가 필요하다.

## Alternatives Considered

1. Hibernate `ddl-auto` 사용
   - 개발 편의성은 높지만 schema 변경 이력과 운영 재현성이 부족하다.
2. 수동 SQL 실행
   - 단순하지만 팀 작업과 CI에서 누락 위험이 크다.
3. Liquibase 사용
   - 기능은 충분하지만 이 프로젝트 범위에서는 Flyway의 단순한 SQL migration 모델이 더 적합하다.

## Related Requirements

- 8장 데이터 요구사항
- NFR-LOCAL-001
- NFR-REL-001
- NFR-TEST-001
- ADR 0004
- ADR 0005

