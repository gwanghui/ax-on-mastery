# ADR 0028: Prompt와 application 설정 버전 관리 채택

## Status

Accepted

## Context

Application preset은 시스템 프롬프트, 모델 선택, RAG workspace 연결, guardrail 정책, embed 설정을 묶어 사용자에게 실행 가능한 chatbot을 제공한다. 이 값들은 시간이 지나며 변경될 수 있고, 같은 세션 안에서도 응답이 어떤 설정으로 생성되었는지 추적해야 한다.

버전 없이 application row만 갱신하면 과거 채팅 응답을 재현하거나 품질 문제를 분석하기 어렵다.

## Decision

Prompt와 application 실행 설정은 versioned artifact로 관리한다.

정책:

- application의 현재 상태와 실행 version을 분리한다.
- 채팅 세션 시작 시 사용한 application version reference를 session에 저장한다.
- 메시지 생성 시 provider model, prompt template version, workspace reference, guardrail policy version을 metadata로 저장한다.
- application 수정은 기존 version을 덮어쓰지 않고 새 version을 생성한다.
- 삭제는 soft delete 정책을 따른다.

## Consequences

장점:

- 과거 응답이 어떤 설정으로 생성됐는지 추적할 수 있다.
- 프롬프트 변경 전후 품질 비교가 가능하다.
- embed application을 외부에 노출할 때 안정적인 version pinning이 가능하다.

단점:

- application 수정 UI와 저장 모델이 단순 CRUD보다 복잡해진다.
- version 증가 정책과 diff 표시 정책이 필요하다.
- 오래된 version retention 관리가 필요하다.

## Alternatives Considered

1. application row를 직접 갱신
   - 구현은 간단하지만 재현성과 감사 가능성이 약하다.
2. Git 같은 외부 버전 저장소 사용
   - 강력하지만 로컬 Java MVP에는 과하다.
3. 세션에 모든 설정 snapshot을 JSON으로만 저장
   - 재현성은 확보되지만 설정 재사용과 검색이 어렵다.

## Related Requirements

- FR-APP-001
- FR-APP-002
- FR-APP-004
- FR-APP-005
- FR-CHAT-004
- FR-OPS-003
- ADR 0011
- ADR 0018
- ADR 0027

