# Claude Code VS Code Extension 설정 참조 순서

## 질문

Claude Code의 VS Code Extension은 VS Code의 Settings에서 필요한 정보 (예: 모델 등)를 찾을 수 없을 때 최종적으로 `~/.claude/settings.json`이나 `~/.claude/settings.local.json`을 참조하나요?

## 답변

**Claude Code VS Code Extension은 VS Code의 자체 settings가 아니라, Claude Code 고유의 설정 파일 계층을 참조합니다.** 설정 참조 우선순위는 다음과 같습니다:

| 우선순위 | 경로 | 용도 |
|---------|------|------|
| 1 (높음) | `.claude/settings.local.json` (프로젝트) | 프로젝트별 개인 설정 (git 제외) |
| 2 | `.claude/settings.json` (프로젝트) | 프로젝트별 공유 설정 (git 포함) |
| 3 | `~/.claude/settings.local.json` | 사용자 전역 개인 설정 |
| 4 (낮음) | `~/.claude/settings.json` | 사용자 전역 공유 설정 |

## 실제 환경 확인 결과

현재 환경에서의 설정 파일 상태:

- `~/.claude/settings.json` — **존재하지 않음** (사용자 레벨 설정 없음)
- `~/.claude/settings.local.json` — **존재하지 않음** (사용자 로컬 설정 없음)
- `.claude/settings.json` — 프로젝트 레벨 설정 (권한만 정의)
- `.claude/settings.local.json` — 프로젝트 로컬 설정 (모델, 환경변수, Bedrock 설정 등)

### 프로젝트 레벨 설정 예시

**`.claude/settings.json`** (공유 가능):
```json
{
  "permissions": {
    "allow": [
      "Bash(journalctl:*)"
    ]
  }
}
```

**`.claude/settings.local.json`** (개인 로컬):
```json
{
  "permissions": {
    "allow": [
      "Bash(journalctl:*)"
    ]
  },
  "claudeCode": {
    "disableLoginPrompt": true,
    "selectedModel": "us.anthropic.claude-opus-4-6-v1"
  },
  "env": {
    "CLAUDE_CODE_USE_BEDROCK": "1",
    "AWS_REGION": "us-west-2",
    "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
    "OTEL_METRICS_EXPORTER": "otlp",
    "OTEL_LOGS_EXPORTER": "otlp",
    "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc",
    "OTEL_EXPORTER_OTLP_ENDPOINT": "http://<collector-endpoint>:4317",
    "OTEL_RESOURCE_ATTRIBUTES": "organization=aws-proserve,department=aws-proserve-korea,team.id=ci",
    "OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE": "cumulative"
  }
}
```

## 결론

VS Code Extension에서 모델 등의 정보를 찾을 수 없을 때 **최종적으로 `~/.claude/settings.json`이나 `~/.claude/settings.local.json`을 fallback으로 참조하는 것이 맞습니다.** 다만 프로젝트 레벨 설정이 존재하면 해당 설정이 우선 적용됩니다.
