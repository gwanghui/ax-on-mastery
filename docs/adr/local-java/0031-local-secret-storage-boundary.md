# ADR 0031: 로컬 secret 저장 경계 분리

## Status

Accepted

## Context

로컬 Java 애플리케이션은 OpenAI-compatible provider, Ollama/vLLM endpoint, Bedrock 호환 확장, embedding/rerank provider, JWT signing key 같은 민감 설정을 다룬다. 이 값을 일반 runtime configuration이나 audit log에 그대로 저장하면 보안 사고와 실수 노출 위험이 커진다.

동시에 로컬 실행성 때문에 AWS Secrets Manager 같은 managed service를 필수로 둘 수 없다.

## Decision

Secret은 일반 설정과 분리된 저장 경계를 가진다.

정책:

- secret 값은 일반 config 조회 API 응답에 포함하지 않는다.
- provider credential은 write-only 또는 masked read로 노출한다.
- 기본 로컬 구현은 환경 변수와 파일 기반 secret reference를 우선 지원한다.
- DB 저장이 필요한 경우 암호화된 column과 별도 key material을 사용한다.
- audit log에는 secret 원문을 절대 기록하지 않는다.
- 테스트와 demo seed에는 실제 secret을 포함하지 않는다.

## Consequences

장점:

- 모델 provider credential과 JWT key 노출 위험을 줄인다.
- 로컬 실행성과 보안 경계를 동시에 만족할 수 있다.
- 후속 확장 단계에서 Vault, AWS Secrets Manager, Kubernetes Secret adapter를 추가하기 쉽다.

단점:

- 설정 관리 UI에서 secret 값 검증과 갱신 UX가 복잡해진다.
- 암호화 key material 운영 정책이 필요하다.
- provider 연결 오류 디버깅 시 masking 때문에 추가 로그 설계가 필요하다.

## Alternatives Considered

1. 모든 secret을 DB config table에 평문 저장
   - 구현은 쉽지만 보안상 허용하기 어렵다.
2. 모든 secret을 환경 변수로만 관리
   - 안전하고 단순하지만 관리자 설정 기능과 provider registry 변경 요구를 제한한다.
3. 외부 secret manager 필수화
   - 보안성은 좋지만 로컬 단일 실행 목표에 맞지 않는다.

## Related Requirements

- FR-MODEL-002
- FR-OPS-004
- NFR-SEC-001
- NFR-SEC-004
- NFR-LOCAL-002
- ADR 0009
- ADR 0025
