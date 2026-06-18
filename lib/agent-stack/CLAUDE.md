# Agent Stack

Bedrock AgentCore 기반 멀티에이전트 오케스트레이션 플랫폼. CDK Nested Stack으로 구현 (CloudFormation 500 리소스 제한 대응).

## Architecture

### 크로스 리전
- **Primary (ap-northeast-2)**: Lambda, DynamoDB, S3 아티팩트, Supervisor Agent
- **AgentCore (us-west-2)**: AgentCore Runtime, ECR — AWS Bedrock 제약으로 고정

### 배포 파이프라인 (Step Functions)
```
Validate ZIP → Create Infrastructure (IAM, ECR)
  → [Direct Code | Container] → Copy to us-west-2 → Build Package
  → Deploy to AgentCore → Check Status (polling)
  → Save Metadata → Register Gateway Target → Notify (SNS)
```

### Custom Resource 패턴
- `onEvent` Lambda: 비동기 워크플로우 시작
- `isComplete` Lambda: 30초 간격 폴링, 10분 타임아웃

## Directory Structure

| 디렉토리 | 역할 |
|----------|------|
| `functions/` | Lambda 함수 (→ `src/lambda/agent-deployer/functions/` symlink) |
| `buildspecs/` | CodeBuild 빌드 사양 (direct-code, container) |
| `agentic-rag/` | 경량 RAG 라이브러리 (rag_lite, genai_core 대비 70-75% 콜드스타트 개선) |
| `supervisor-agent/` | Supervisor Agent 소스 (Gateway MCP 오케스트레이션) |

## Lambda Functions (19개)

**배포 파이프라인:**
- `validate-agent-zip` — ZIP 구조 검증, 엔트리포인트 탐지
- `create-agent-infrastructure` — IAM 역할, ECR 레포 생성 (us-west-2)
- `copy-to-us-west-2` — S3 크로스 리전 복사
- `build-agent-package` — CodeBuild로 패키지 빌드
- `prepare-dockerfile` — 컨테이너 배포용 Dockerfile 생성
- `deploy-to-agentcore` — AgentCore Runtime 생성/배포
- `check-agentcore-status` — Runtime 상태 폴링
- `save-agent-metadata` — AGENTS_TABLE 메타데이터 저장
- `register-agent` — Gateway Target 등록
- `notify-deployment-status` — SNS 배포 알림

**오케스트레이션:**
- `proxy-lambda` — Gateway 도구 호출을 AgentCore Runtime으로 라우팅 (GSI byAgentName)
- `team-proxy-lambda` — 팀별 에이전트 라우팅 (동적 생성)

**인프라 관리:**
- `manage-gateway` — Gateway 라이프사이클 (Custom Resource)
- `deploy-supervisor-agent` — Supervisor Agent 배포 (onEvent + isComplete)
- `health-check-agents` — 에이전트 헬스 모니터링
- `configure-s3-bucket` — us-west-2 S3 버킷 설정 (Custom Resource)
- `cleanup-agent-resources` — IAM 역할, ECR 레포 삭제
- `cleanup-agent-teams` — 팀 리소스 정리
- `agentic-rag-asset` — rag_lite CDK S3 Asset 패키징

## DynamoDB Tables

**AGENTS_TABLE** (핵심):
- PK: `agentId`
- GSI1: `byUserId` + `createdAt`
- GSI2: `byAgentName` — proxy-lambda 라우팅에 사용
- GSI3: `byUserIdAndAgentName` — 중복 체크

기타: AGENT_TEAMS_TABLE, AGENT_CATALOG_TABLE, AGENT_SUBSCRIPTIONS_TABLE

## Gotchas

- **Gateway name 변환**: agent_name의 `_` → `-` 변환됨 (`register-agent` Lambda line 90)
- **team_supervisor_ prefix**: 이 이름의 에이전트는 Gateway 등록 스킵 (런타임 ARN 직접 호출)
- **VPC 안**: validate-agent-zip, create-agent-infrastructure, prepare-dockerfile, save-agent-metadata
- **VPC 밖**: copy-to-us-west-2, build-agent-package, deploy-to-agentcore, check-agentcore-status (인터넷 필요)
- **rag_lite vs genai_core**: rag_lite는 540 LOC 경량 구현, 직접 OpenSearch KNN 쿼리 사용 (LangChain 미사용)
- **CodeBuild 사용 이유**: Lambda 패키지가 aarch64 플랫폼용 Python 의존성 해석 필요
- **Nested Stack**: 부모 스택에서 1개 리소스로 카운트, ~30개 public property 노출
- **타임아웃**: validate(5m) → create-infra(10m) → deploy(15m) → proxy(10m) 점진적 증가
