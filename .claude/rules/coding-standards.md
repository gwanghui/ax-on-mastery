---
paths:
  - "src/**"
  - "lib/**"
---

## Coding Standards

- **모든 코드 주석은 한국어로 작성** — 간결하고 명확한 경어체
- **Python**: black (포맷), flake8 (린트)
- **TypeScript**: prettier (포맷), eslint (린트)
- **CDK**: cdk-nag AWS Solutions Checks 적용 — 보안 위반 시 synth 실패