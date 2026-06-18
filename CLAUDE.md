# CLAUDE.md

## Project Overview

**AX on Mastery** — Samsung SDS GenAI 플랫폼. AWS CDK 기반으로 Amazon Bedrock, SageMaker, 다중 벡터 스토어를 활용한 멀티엔진 RAG 및 Agentic AI 시스템.


## Key Commands

```bash
# 의존성 설치
npm ci

# CDK 부트스트랩 (최초 1회)
npm run bootstrap

# 빌드
npm run build

# 배포 (SageMaker 제외)
npm run deploy

# 배포 (SageMaker 포함)
npm run deploy:with-sagemaker

# 핫스왑 배포 (Lambda 변경 시 빠른 배포)
npm run hotswap

# 스택 삭제
npm run destroy

# 테스트
npm run test          # TypeScript (Jest)
npm run pytest        # Python
npm run test-all      # 전체
npm run integtest     # 통합 테스트

# 코드 품질
npm run lint          # TS 린트
npm run pylint        # Python 린트 (flake8)
npm run format        # TS 포맷
npm run pyformat      # Python 포맷 (black)
npm run format-lint-all  # 전체 포맷 + 린트
```

### Makefile Shortcuts

```bash
make ci               # 의존성 설치
make bootstrap        # CDK 부트스트랩
make build            # 빌드
make ds               # SageMaker 포함 배포
make test-opendart-agent  # OpenDART 에이전트 테스트
make start-neo4j      # Neo4j 컨테이너 시작
make stop-neo4j       # Neo4j 컨테이너 중지
```


## Deployment Rules

**IMPORTANT: 사용자가 명시적으로 요청할 때만 배포할 것.**

코드 커밋이나 구현 완료 후 자동으로 배포하지 않는다. "배포해주세요", "deploy" 등 명시적 지시를 기다릴 것.

### 배포 커맨드 자동 선택

`deployment-state.json`을 확인하여 적절한 배포 커맨드를 선택:

```bash
# deployment-state.json 확인
# { "withSagemaker": true }  → npm run build && npm run deploy:with-sagemaker
# { "withSagemaker": false } → npm run build && npm run deploy
```

잘못된 커맨드 사용 시 의도치 않은 리소스 삭제가 발생할 수 있으므로 반드시 확인할 것.


## Git Commit Rules

- **Co-Authored-By 구문을 절대 추가하지 말 것** — 커밋 메시지에 `Co-Authored-By` 트레일러를 포함하지 않는다.

## Coding Standards

- **모든 코드 주석은 한국어로 작성** — 상세 규칙은 `.claude/rules/coding-standards.md` 참조

## Source Location

- `src/` — 메인 소스 디렉토리 (canonical)
- `lib/`의 CDK 구성은 `src/`로 심볼릭 링크됨. **반드시 `src/`에서 작업할 것.**
- 각 모듈의 상세 구조와 symlink 매핑은 해당 디렉토리의 CLAUDE.md 참조
