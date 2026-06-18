# ADR 0011: 사전 구성 application chatbot 도메인 유지

## Status

Accepted

## Context

기존 AX-on-Mastery의 애플리케이션 기능은 모델, workspace, system prompt, modality, role을 미리 묶어 웹사이트에 embed 가능한 챗봇을 제공한다. 이는 단순 채팅 플레이그라운드와 다른 사용자 가치다.

로컬 Java 애플리케이션에서도 end user가 임의 모델과 workspace를 선택하지 않고, 관리자가 정의한 사전 구성 경험을 사용해야 한다.

## Decision

Application Preset Chatbot을 독립 도메인으로 유지한다.

Application은 다음 설정을 가진다.

- name, description
- model id
- workspace id
- system prompt
- RAG system prompt
- condense prompt
- allowed roles
- allowed input modalities
- model parameters
- guardrails flag
- embed access policy

application chat 실행 시 클라이언트 요청의 model/workspace override를 허용하지 않는다.

## Consequences

장점:

- 관리자가 통제한 챗봇 경험을 제공할 수 있다.
- role 기반 application 노출 정책을 유지할 수 있다.
- iframe/embed 사용 사례를 보존한다.
- workspace와 모델 접근을 직접 노출하지 않고도 end user 기능을 제공한다.

단점:

- application 설정 변경과 기존 세션 snapshot 정책이 필요하다.
- public embed를 지원하려면 별도 보안 정책이 필요하다.
- 일반 playground chat과 application chat의 API 분기가 필요하다.

## Alternatives Considered

1. application 기능 제거
   - 백엔드는 단순해지지만 기존 주요 사용자 기능을 잃는다.
2. chat request에서 매번 model/workspace/prompt 지정
   - 유연하지만 end user 통제와 embed 경험에 부적합하다.
3. frontend-only preset
   - 보안상 사용자가 model/workspace를 override할 수 있어 부적합하다.

## Related Requirements

- FR-APP-001
- FR-APP-002
- FR-APP-003
- FR-APP-004
- FR-APP-005
- FR-CHAT-002
