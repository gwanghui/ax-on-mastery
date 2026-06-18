# ADR 0017: 관측성과 감사 로그 기준 정의

## Status

Accepted

## Context

기존 시스템은 CloudWatch, X-Ray, dashboard, Lambda logs, Step Functions history를 통해 관측성을 제공한다. 로컬 Java 애플리케이션은 CloudWatch에 의존하지 않고도 health, metrics, audit, job history를 제공해야 한다.

## Decision

로컬 Java 애플리케이션은 Spring Actuator, structured logging, audit event table을 관측성 기준으로 사용한다.

기본 기준:

- health: liveness/readiness 분리
- metrics: request latency, LLM latency, token usage, job duration
- logs: JSON structured logs
- correlation: requestId, sessionId, runId, jobId, workspaceId
- audit: 보안/관리/데이터 변경 이벤트 저장

audit 대상:

- 로그인 성공/실패
- 사용자/역할 변경
- 모델 설정 변경
- application 생성/수정/삭제
- workspace 생성/삭제
- 문서 업로드/삭제
- guardrail 차단
- agent 실행

## Consequences

장점:

- CloudWatch 없이 로컬에서 운영 상태를 파악할 수 있다.
- ingest job과 LLM 요청 디버깅이 쉬워진다.
- 보안 이벤트를 기능 요구사항과 연결할 수 있다.

단점:

- dashboard UI는 별도 구현이 필요하다.
- 로그 저장/검색은 로컬 파일 또는 외부 observability stack에 의존할 수 있다.
- audit retention과 개인정보 masking 정책이 필요하다.

## Alternatives Considered

1. 로그만 사용
   - 간단하지만 audit/query/report 요구를 충족하기 어렵다.
2. Prometheus/Grafana 기본 포함
   - 좋지만 로컬 MVP 의존성이 늘어난다.
3. CloudWatch 유지
   - 로컬 실행 목표와 맞지 않는다.

## Related Requirements

- FR-OPS-001
- FR-OPS-003
- NFR-OBS-001
- NFR-OBS-002
- NFR-OBS-003
- NFR-OBS-004
- NFR-OBS-005
