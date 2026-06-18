# ADR 0021: Embed application 접근 정책 분리

## Status

Accepted

## Context

기존 application 기능은 iframe으로 웹사이트에 임베드할 수 있다. 로컬 Java 애플리케이션에서도 embed URL을 제공해야 하지만, embed는 일반 authenticated UI와 다른 보안 요구를 가진다.

무분별한 public embed는 모델 비용, 데이터 유출, prompt abuse 위험을 만든다.

## Decision

Embed application 접근 정책은 내부 사용자용과 공개용을 분리한다.

기본 정책:

- 내부 embed: JWT 필요
- 공개 embed: 별도 public token 또는 anonymous session 정책 필요
- application별 allowed origins 설정
- application별 rate limit 설정
- 공개 embed는 기본 비활성

application chat 실행 시 model/workspace/prompt는 서버 설정에서만 결정한다.

## Consequences

장점:

- application embed 기능을 유지하면서 보안 위험을 분리한다.
- 내부 업무용 embed는 JWT 기반으로 바로 사용할 수 있다.
- 공개 embed는 명시적 설정과 제한을 요구한다.

단점:

- 공개 embed를 구현하려면 token issuance, origin check, rate limit이 필요하다.
- iframe 환경에서 인증 UX가 복잡할 수 있다.
- CORS/CSP 정책을 별도로 설계해야 한다.

## Alternatives Considered

1. embed 미지원
   - 단순하지만 기존 application 가치가 줄어든다.
2. 모든 embed 공개 허용
   - 편하지만 보안과 비용 위험이 크다.
3. frontend-only role check
   - 서버 강제 보안이 아니므로 부적합하다.

## Related Requirements

- FR-APP-004
- FR-APP-005
- FR-AUTH-004
- NFR-SEC-001
- NFR-SEC-002
