## 기술 스택

- **인프라**: AWS CDK (TypeScript), Terraform (병행)
- **백엔드**: Lambda (Python 57%, TS 11%), ECS 배치잡
- **프론트엔드**: React + Vite + Amplify (TSX 32%)
- **AI/ML**: Bedrock, SageMaker, LangChain, OpenAI
- **벡터 DB**: Aurora pgvector, OpenSearch, Bedrock KB, Kendra
- **API**: AppSync (GraphQL)
- **인증**: Cognito
- **보안**: cdk-nag (AWS Solutions Checks), Verified Permissions

## CDK 모듈 구조 (lib/)

- `ax-on-mastery-stack.ts` — 메인 스택 정의 (대형 파일)
- `agent-stack/` — AgentCore 에이전트 배포/오케스트레이션 (최대 모듈, 14 서브모듈)
- `chatbot-api/` — GraphQL API + Lambda 리졸버
- `rag-engines/` — RAG 파이프라인 (Aurora, OpenSearch, Kendra)
- `model-interfaces/` — LLM 어댑터 (LangChain, Bedrock Agent, Idefics)
- `user-interface/` — React 프론트엔드 배포
- `authentication/` — Cognito 인증
- `guardrails/` — 콘텐츠 안전/필터링
- `sagemaker-model/` — SageMaker 모델 배포
- `observability/` — 모니터링/로깅
- `shared/` — 공유 유틸리티 (17 서브모듈, 배치잡 Dockerfile 포함)
- `ai-gateway/`, `security-addons/`, `monitoring/`, `agentcore/`, `layer/`, `models/`

## Other Directories

- `scripts/` — 빌드/배포/유틸리티 스크립트 (75+개)
- `docs/` — VitePress 기반 프로젝트 문서
- `infrastructure/terraform/` — Terraform IaC (CDK와 병행)
- `iterations/` — 프로젝트 이터레이션 문서