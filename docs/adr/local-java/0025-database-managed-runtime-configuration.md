# ADR 0025: DB 관리형 런타임 설정 채택

## Status

Accepted

## Context

AX-on-Mastery는 모델 provider, embedding/rerank 모델, guardrail policy, parser/chunker 전략, application preset, 운영 설정처럼 런타임에 조정할 값이 많다.

로컬 Java 애플리케이션에서 모든 설정을 `application.yml` 또는 환경 변수로만 관리하면 관리자 화면의 설정 관리 기능과 충돌하고, 설정 변경마다 재시작이 필요해진다.

## Decision

런타임에서 변경 가능한 운영 설정은 DB 관리형 설정으로 저장한다.

분리 기준:

- bootstrap 설정: DB 접속, 서버 포트, JWT signing key 위치, 기본 profile 등 애플리케이션 기동 전에 필요한 값
- runtime 설정: 모델 기본값, provider endpoint, chunk size 기본값, guardrail 활성화 여부, job worker 설정, UI 노출 옵션
- secret 값: ADR 0031의 secret 저장 경계에 따른 별도 처리

설정 변경은 audit log를 남기고, 영향 범위에 따라 즉시 반영 또는 재시작 필요로 구분한다.

## Consequences

장점:

- 관리자 화면에서 운영 설정을 조회하고 변경할 수 있다.
- demo, workshop, 로컬 검증 환경별 설정을 seed data로 구성할 수 있다.
- 모델/provider/guardrail 설정 변경을 코드 배포와 분리할 수 있다.

단점:

- 설정 캐시 무효화 정책이 필요하다.
- 잘못된 설정 변경이 런타임 장애로 이어질 수 있다.
- 설정 schema와 validation을 별도로 관리해야 한다.

## Alternatives Considered

1. 모든 설정을 파일과 환경 변수로 관리
   - 단순하지만 운영 UI와 런타임 조정 요구를 만족하지 못한다.
2. 외부 config server 사용
   - 확장성은 좋지만 로컬 단일 애플리케이션 목표에 비해 과하다.
3. 설정을 각 도메인 테이블에 흩어 저장
   - 도메인 특화 설정에는 적합하지만 공통 운영 설정 추적이 어렵다.

## Related Requirements

- FR-OPS-004
- FR-MODEL-002
- FR-GRD-001
- NFR-LOCAL-002
- NFR-SEC-004
- NFR-MAINT-001

