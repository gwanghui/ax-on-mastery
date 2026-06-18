# ADR 0027: 사용자 피드백을 채팅의 1급 데이터로 저장

## Status

Accepted

## Context

채팅 응답에는 사용자 피드백, 검색 근거, provider metadata, guardrail 결과, latency 정보가 함께 남아야 한다. 피드백을 단순 UI 이벤트나 로그로만 남기면 품질 평가, 회귀 분석, 프롬프트 개선, RAG 개선에 활용하기 어렵다.

기존 시스템에서도 채팅 메시지와 세션 데이터가 후속 분석의 핵심이며, 로컬 Java 애플리케이션은 이를 PostgreSQL 기준의 명시적 데이터 모델로 정리해야 한다.

## Decision

사용자 피드백은 채팅 메시지에 연결된 1급 도메인 데이터로 저장한다.

저장 대상:

- 대상 `messageId`와 `sessionId`
- 평가 값: positive/negative/rating 등
- optional comment
- 선택된 근거 문서 또는 문제 fragment
- 모델, application, workspace, guardrail policy snapshot reference
- 생성/수정 시각과 사용자 정보

피드백은 audit log와 구분한다. audit log는 행위 추적이고, feedback은 모델/RAG 품질 평가 데이터다.

## Consequences

장점:

- RAG 검색 품질과 모델 응답 품질을 사후 분석할 수 있다.
- prompt/application 변경 전후 비교 데이터를 쌓을 수 있다.
- admin 화면에서 품질 지표를 만들기 쉽다.

단점:

- 개인정보 또는 민감한 comment 저장 가능성을 통제해야 한다.
- message 삭제/retention 정책과 함께 처리해야 한다.
- feedback schema가 너무 복잡해지면 초기 UI 구현이 지연될 수 있다.

## Alternatives Considered

1. 피드백을 로그에만 저장
   - 구현은 쉽지만 조회, 집계, 데이터 보존 정책 수립이 어렵다.
2. 외부 분석 도구로만 전송
   - 운영 분석에는 좋지만 로컬 실행성과 자기완결성이 떨어진다.
3. 세션 단위 피드백만 저장
   - 단순하지만 어떤 응답이 문제였는지 추적하기 어렵다.

## Related Requirements

- FR-CHAT-007
- FR-CHAT-004
- FR-RET-004
- FR-OPS-003
- NFR-OBS-002
- ADR 0010
- ADR 0018

