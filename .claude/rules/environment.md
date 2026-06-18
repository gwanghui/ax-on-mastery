---
paths:
  - ".env*"
  - "bin/config*"
  - "deployment-state.json"
---

## Environment Setup

`.env.sample`을 `.env`로 복사 후 설정:
- `AWS_REGION` / `AWS_DEFAULT_REGION`: AWS 리전 (기본: ap-northeast-2)
- `OPENAI_API_KEY`: OpenAI API 키 (OpenAI 모델 사용 시)
- `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`: Neo4j 설정 (Graph RAG 사용 시)
- `LANGSMITH_*`: LangSmith 트레이싱 설정 (선택)

## Config Variants (bin/)

- `config.json` — 현재 활성 설정
- `config-init-minimal.json` — 최소 배포 (초기 세팅용)
- `config-sagemaker.json` — SageMaker 포함 전체 배포
- `config-no-sagemaker.json` — SageMaker 제외 배포
- `config-private-website.json` — 프라이빗 웹사이트 배포

활성 설정 변경 시 `bin/config.json`을 교체.