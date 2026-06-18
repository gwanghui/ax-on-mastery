# ADR 0026: 프론트엔드를 백엔드 구현에서 분리된 API client로 유지

## Status

Accepted

## Context

기존 AX-on-Mastery frontend는 React 애플리케이션이며 ApiClient, chat subscription lifecycle, RAG UI flows, agent UI flows를 가진다. 기존 백엔드는 AppSync GraphQL, Lambda router, SNS/SQS relay에 강하게 묶여 있다.

로컬 Java 전환에서 프론트엔드를 백엔드 내부 템플릿으로 흡수하면 화면 재사용이 어려워지고, 향후 AWS backend나 다른 backend와의 병행 가능성이 줄어든다.

## Decision

프론트엔드는 백엔드 구현에서 분리된 API client로 유지한다.

정책:

- Java backend는 REST와 SSE API를 제공한다.
- frontend는 OpenAPI 또는 명시적 TypeScript client를 통해 API contract에 의존한다.
- 기존 GraphQL/AppSync 개념은 frontend 내부 상태 모델로 직접 노출하지 않는다.
- chat streaming은 SSE event model을 기준으로 재구성한다.
- 인증 토큰 저장, embed mode, admin/user 화면 권한 처리는 API contract와 RBAC claim을 기준으로 처리한다.

## Consequences

장점:

- 기존 React UI 흐름을 보존하면서 backend를 Java로 교체할 수 있다.
- API contract 테스트와 mock server 기반 프론트엔드 개발이 쉬워진다.
- 향후 GraphQL gateway나 AWS backend adapter를 추가해도 UI의 변경 범위를 줄일 수 있다.

단점:

- GraphQL subscription 기반 코드를 SSE 기반으로 재작성해야 한다.
- TypeScript DTO와 Java DTO의 동기화 전략이 필요하다.
- 일부 AppSync 특화 에러/인증 흐름은 제거 또는 변환해야 한다.

## Alternatives Considered

1. Java 서버가 frontend까지 server-side rendering
   - 단일 배포는 쉬우나 기존 React asset과 interaction 구조를 재사용하기 어렵다.
2. 기존 AppSync GraphQL contract 유지
   - UI 변경은 줄지만 로컬 Java 단순성 목표와 충돌한다.
3. frontend를 전면 재작성
   - 장기적으로 깔끔할 수 있으나 기존 기능 흐름 보존 비용이 커진다.

## Related Requirements

- 9장 API 기능 목록
- 10장 주요 업무 플로우
- FR-CHAT-003
- FR-APP-005
- NFR-MAINT-001
- ADR 0003
- ADR 0010

