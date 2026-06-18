# ADR 0008: 로컬 JWT와 RBAC로 인증/인가 처리

## Status

Accepted

## Context

기존 시스템은 Cognito User Pool, Cognito Groups, AppSync Cognito auth, IAM auth를 사용한다. 로컬 Java 애플리케이션에서는 Cognito를 필수 의존성으로 유지하지 않는다.

요구사항에는 기본 역할 `admin`, `workspace_manager`, `developer`, `user`, application별 role assignment, API별 접근 통제가 포함된다.

## Decision

로컬 인증은 Spring Security 기반 JWT 인증과 RBAC로 처리한다.

기본 정책:

- 사용자는 local database에 저장한다.
- access token에는 user id와 roles를 포함한다.
- refresh token은 DB에 저장하거나 rotation 가능한 token store를 사용한다.
- application access는 user roles와 application roles의 교집합으로 판단한다.
- 모든 권한 검사는 서버에서 강제한다.

## Consequences

장점:

- Cognito 없이 로컬에서 인증/인가를 구현할 수 있다.
- 역할별 API 권한을 명확히 테스트할 수 있다.
- application preset chatbot 접근 제어와 자연스럽게 연결된다.

단점:

- SSO, OIDC/SAML federation은 기본 범위에서 빠진다.
- password policy, MFA, account recovery를 직접 구현하거나 후순위로 둬야 한다.
- 외부 enterprise IdP 연동은 별도 adapter가 필요하다.

## Alternatives Considered

1. Keycloak 기본 채택
   - 엔터프라이즈 auth에는 좋지만 로컬 MVP 의존성이 커진다.
2. Cognito 유지
   - 기존과 같지만 AWS 계정 없이 실행할 수 없다.
3. 세션 쿠키 only
   - 브라우저 앱에는 단순하지만 외부 SDK/API 사용이 불편하다.

## Related Requirements

- FR-AUTH-001
- FR-AUTH-002
- FR-AUTH-003
- FR-AUTH-004
- FR-APP-003
- NFR-SEC-001
- NFR-SEC-002
