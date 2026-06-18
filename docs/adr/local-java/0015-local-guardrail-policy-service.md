# ADR 0015: Guardrails를 로컬 policy service로 재정의

## Status

Accepted

## Context

기존 시스템은 Bedrock native guardrails와 internal Guardrails Lambda를 함께 사용할 수 있다. 로컬 Java 애플리케이션은 Guardrails Lambda를 사용하지 않으며, Bedrock guardrails도 provider-specific optional 기능이다.

그럼에도 입력/출력 안전성, masking, 차단, audit은 애플리케이션 기능으로 필요하다.

## Decision

Guardrails는 Java 애플리케이션 내부의 local policy service로 재정의한다.

기본 policy:

- banned words
- PII masking
- prompt injection heuristic
- output length policy

검사 지점:

- input guardrail: model provider 호출 전
- output guardrail: final response 전

결과:

- pass
- warn
- mask
- block

fail-open/fail-closed 정책은 system setting으로 관리한다.

## Consequences

장점:

- AWS 없이 Guardrail 기능을 검증할 수 있다.
- 입력/출력 정책을 audit과 연결할 수 있다.
- provider native guardrail과 independent하게 동작한다.

단점:

- Bedrock Guardrails와 동일한 품질을 제공하지 않는다.
- LLM judge 기반 정책은 별도 provider 호출과 비용이 필요하다.
- masking 정확도와 false positive를 운영 중 조정해야 한다.

## Alternatives Considered

1. Guardrails 제외
   - 단순하지만 보안/안전 요구를 충족하지 못한다.
2. Bedrock Guardrails만 사용
   - AWS 의존이 생긴다.
3. 별도 guardrail microservice
   - 확장성은 좋지만 로컬 단일 애플리케이션 목표와 맞지 않는다.

## Related Requirements

- FR-GRD-001
- FR-GRD-002
- FR-GRD-003
- NFR-SEC-006
- NFR-SEC-007
