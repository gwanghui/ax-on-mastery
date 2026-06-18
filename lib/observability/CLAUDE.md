# Observability

Claude Code 텔레메트리 수집/시각화 플랫폼. 듀얼 파이프라인 (메트릭 + 이벤트).

## Architecture

```
Claude Code SDK (OpenTelemetry)
  → NLB (gRPC :4317 / HTTP :4318)
  → ECS Fargate (ADOT Collector)
  ├─ [Metrics] → Prometheus Remote Write → AMP → Grafana
  └─ [Events] → CloudWatch Logs → Firehose → Lambda 변환 → S3 (Parquet) → Glue/Athena → Grafana
```

## Stack 구성

| 스택 | 타입 | 역할 |
|------|------|------|
| `ClaudeCodeTelemetryStack` | Construct (루트) | 4개 하위 컴포넌트 오케스트레이션 |
| `ClaudeCodeMetricsStack` | NestedStack | AMP 워크스페이스 |
| `ClaudeCodeEventsStack` | NestedStack | S3, Glue, Firehose, Lambda |
| CollectorStack | **Direct Construct** | ECS + ADOT + NLB (VPC 접근 필요로 NestedStack 불가) |
| `ClaudeCodeTelemetryDashboardStack` | NestedStack | Managed Grafana v10.4 |

## Symlink

- `functions/` → `src/lambda/observability/functions/`

## Lambda Functions

- **events-firehose-transformer** (512MB, 5m) — CloudWatch Logs → 플랫 JSON (Parquet 스키마 매핑)
- **partition-register** (256MB, 3m, 인라인) — S3 ObjectCreated → Glue 파티션 자동 등록

## Dashboards (Grafana, 7개)

overview, realtime-metrics, cost-analysis, api-performance, tool-analytics, usage-insights, claude-code-general

## S3 Lifecycle

- 1-30일: STANDARD → 31-365일: IA → 366-730일: GLACIER_INSTANT → 730일: 삭제
- 에러 레코드: 30일 보존

## Gotchas

- **Collector가 NestedStack이 아닌 이유**: CloudFormation이 grandchild→grandparent 리소스 참조 불허. VPC 접근에 Direct Construct 필수
- **Prometheus Temporality**: Delta 메트릭은 조용히 드롭됨. 클라이언트는 반드시 cumulative 사용
- **ADOT 헬스체크**: 포트 13133 (내장 extension). scratch 이미지라 shell 없음
- **파일명 오타**: `claucde-code-telemetry-dashboard-stack.ts` ('claucde')
- **리전 하드코딩**: datasources.yaml에 ap-northeast-2 하드코딩 (CDK는 동적)
- **CloudWatch Alarm 없음**: 메트릭은 AMP 전용, 알림은 Grafana에 위임
- **NLB Deregistration**: 30초로 단축 (기본 300초)
