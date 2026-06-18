# ADR 0023: 표준 API 오류, 페이지네이션, 필터링 계약 채택

## Status

Accepted

## Context

로컬 Java 애플리케이션은 Auth, Model, Chat, Application, Workspace, Document, Job, Agent, Guardrails API를 제공한다. 기능 영역이 많기 때문에 API마다 오류 응답, 목록 조회, 필터링, 정렬 방식이 달라지면 프론트엔드 구현과 테스트가 빠르게 복잡해진다.

기존 소스는 AppSync resolver와 여러 Lambda router가 기능별로 분산되어 있으며, 로컬 Java 전환에서는 HTTP API 계약을 명시적으로 표준화해야 한다.

## Decision

모든 REST API는 표준 오류 응답, 페이지네이션, 필터링, 정렬 계약을 사용한다.

표준 오류 응답은 다음 필드를 가진다.

- `code`: 기계가 판별할 수 있는 오류 코드
- `message`: 사용자 또는 운영자가 읽을 수 있는 설명
- `details`: 필드 오류, provider 오류, job 오류 등 구조화된 상세 정보
- `traceId`: 로그와 연계할 요청 식별자

목록 API는 cursor 기반 페이지네이션을 기본으로 하고, 단순 admin 조회 화면에 한해 offset/limit를 허용한다.

검색 조건은 각 도메인별 허용 필드만 노출한다. 클라이언트가 임의 SQL fragment나 내부 column 이름을 전달하지 못하게 한다.

## Consequences

장점:

- 프론트엔드 API client가 오류 처리와 목록 UI를 공통화할 수 있다.
- 테스트 fixture와 API 문서 작성이 쉬워진다.
- 내부 엔티티 구조가 API contract로 새어 나가는 일을 줄인다.

단점:

- 단순 CRUD API에도 공통 DTO와 mapper가 필요하다.
- 도메인별 특수 필터는 별도 명세가 필요하다.
- cursor 기반 페이지네이션은 디버깅 시 offset보다 직관성이 낮다.

## Alternatives Considered

1. API마다 개별 오류/목록 형식 사용
   - 초기 구현은 빠르지만, 기능 수가 늘수록 프론트엔드와 테스트 비용이 증가한다.
2. GraphQL 단일 API 유지
   - 기존 AppSync 구조와 가깝지만, 로컬 Java MVP의 단순 실행성과 충돌한다.
3. offset/limit만 사용
   - 구현은 쉽지만 대량 메시지, 문서, job 조회에서 성능과 중복 조회 문제가 커진다.

## Related Requirements

- 9장 API 기능 목록
- FR-OPS-001
- FR-OPS-002
- NFR-MAINT-001
- NFR-OBS-001

