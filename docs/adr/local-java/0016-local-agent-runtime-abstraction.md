# ADR 0016: AgentCore 대신 local agent runtime abstraction 채택

## Status

Accepted

## Context

기존 Agent 기능은 Bedrock AgentCore Runtime, Gateway, CodeBuild, S3/ECR, cross-region deployment를 포함한다. 이 기능을 로컬에서 그대로 구현하는 것은 목적과 맞지 않으며 설치 복잡도가 매우 높다.

그러나 Agent 등록, 실행, team orchestration, thinking/tool_use streaming은 사용자 기능으로 보존할 가치가 있다.

## Decision

로컬 Java 애플리케이션은 AgentCore 배포를 구현하지 않고, `AgentRuntimePort` 기반 local agent runtime abstraction을 제공한다.

초기 runtime type:

- `mock`
- `http_endpoint`
- `local_process`
- `java_plugin`

Agent 실행 event는 chat streaming event model을 재사용한다.

Agent team은 local supervisor/router가 member agent를 순차 또는 정책 기반으로 호출하는 방식으로 정의한다.

## Consequences

장점:

- Agent 사용자 경험을 AWS 없이 제공할 수 있다.
- 외부 HTTP agent와 쉽게 연동할 수 있다.
- AgentCore adapter는 후속 확장 단계에서 추가할 수 있다.
- chat UI와 streaming event model을 공유할 수 있다.

단점:

- AgentCore runtime isolation, IAM, Gateway semantic routing과 동일하지 않다.
- agent package build/deploy 기능은 MVP에서 제외된다.
- local process 실행은 sandbox/security 정책이 필요하다.

## Alternatives Considered

1. Agent 기능 전체 제외
   - 구현은 단순하지만 기존 AX-on-Mastery의 Agentic 방향을 잃는다.
2. AgentCore 직접 연동 유지
   - AWS 의존이 강해져 로컬 실행 목표와 충돌한다.
3. Python agent runtime 유지
   - 기존 생태계 활용은 가능하나 Java 백엔드 단일성은 낮아진다.

## Related Requirements

- FR-AGT-001
- FR-AGT-002
- FR-AGT-003
- FR-AGT-004
- NFR-MAINT-001
