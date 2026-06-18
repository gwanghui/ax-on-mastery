# OpenDART AgentCore 최종 배포 완료

## ✅ 배포 성공!

**Agent ARN**: `arn:aws:bedrock-agentcore:us-west-2:058384207838:runtime/opendart_agent-bNqyFW5D5X`

**Agent Name**: `opendart_agent` (snake_case)

**배포 시간**: 2026-01-12

---

## 📋 주요 설정 파일

### 1. `.bedrock_agentcore.yaml`

이 파일은 **AgentCore CLI가 에이전트를 관리하기 위해 필요한 설정 파일**입니다.

#### 역할
- **에이전트 메타데이터**: 이름, 진입점, 배포 타입 등
- **AWS 리소스 정보**: IAM 역할, S3 버킷, Agent ARN 등 (배포 후 자동 업데이트)
- **CLI 동작 제어**: `agentcore deploy`, `agentcore invoke` 등의 명령어가 이 파일을 참조

#### 생성 방법
1. **자동 생성**: `agentcore create` 명령어 사용 (권장)
2. **수동 생성**: 템플릿을 기반으로 직접 작성 (이 프로젝트에서 사용)

### 2. `.bedrock_agentcore/` 디렉토리

배포 시 자동으로 생성되는 **로컬 캐시 디렉토리**입니다.

#### 내용
- 배포된 각 에이전트의 캐시 데이터
- 의존성 패키지 빌드 결과
- 임시 파일

#### `.gitignore` 추가 필요
```gitignore
# AgentCore
.agentcore/
.bedrock_agentcore/  ⭐ 추가됨
agentcore_cache/
```

**이유**:
- 로컬 빌드 캐시이므로 버전 관리 불필요
- 각 개발자 환경마다 다를 수 있음
- 재생성 가능

---

## 🔧 이름 규칙 (Naming Convention)

### AWS AgentCore 이름 규칙

공식 문서에 따르면:
> Valid characters are **a-z, A-Z, 0-9 and _ (underscore)**. The name can have up to **40 characters**.

### 권장 사항
- ✅ **snake_case**: `opendart_agent` (권장)
- ✅ **camelCase**: `opendartAgent` (허용)
- ❌ **kebab-case**: `opendart-agent` (하이픈 사용 불가)

**우리의 선택**: `opendart_agent` (snake_case, Python 컨벤션에 맞춤)

---

## 🗑️ 에이전트 삭제 명령어

### 기존 에이전트 삭제

```bash
# 확인 없이 강제 삭제
agentcore destroy --agent <agent_name> --force

# Dry-run (실제 삭제 없이 미리보기)
agentcore destroy --agent <agent_name> --dry-run

# ECR 리포지토리도 함께 삭제
agentcore destroy --agent <agent_name> --force --delete-ecr-repo
```

### 우리가 수행한 작업

```bash
# CamelCase로 배포했던 에이전트 삭제
agentcore destroy --agent openDartAgent --force

# 출력:
# ✅ Successfully destroyed resources for agent 'openDartAgent'
# - AgentCore agent runtime
# - S3 deployment artifacts
# - Agent configuration
```

---

## 🚀 최종 배포 결과

### 자동 생성된 AWS 리소스

| 리소스 | 값 |
|--------|-----|
| **Agent ARN** | `arn:aws:bedrock-agentcore:us-west-2:058384207838:runtime/opendart_agent-bNqyFW5D5X` |
| **Agent ID** | `opendart_agent-bNqyFW5D5X` |
| **Agent Name** | `opendart_agent` |
| **IAM Role** | `AmazonBedrockAgentCoreSDKRuntime-us-west-2-61a66464ac` |
| **S3 Bucket** | `bedrock-agentcore-codebuild-sources-058384207838-us-west-2` |
| **CloudWatch Logs** | `/aws/bedrock-agentcore/runtimes/opendart_agent-bNqyFW5D5X-DEFAULT` |
| **Region** | us-west-2 |

### IAM 권한 (유지됨)

기존에 추가한 IAM 정책이 그대로 유지되었습니다:
- ✅ `BedrockInvokeModelPolicy` - Bedrock Claude 모델 호출
- ✅ `DynamoDBQueryPolicy` - DynamoDB corporation 테이블 조회
- ✅ `SecretsManagerGetValuePolicy` - OpenDART API 키 조회

---

## 📝 테스트 방법

### 1. 에이전트 상태 확인

```bash
export PATH="$HOME/.local/bin:$PATH"
agentcore status
```

### 2. 에이전트 호출 (관리자 권한)

```bash
agentcore invoke '{"prompt": "우리은행의 2024년 재무 정보를 알려줘", "user_groups": ["admin"]}'
```

### 3. CloudWatch 로그 확인

```bash
aws logs tail /aws/bedrock-agentcore/runtimes/opendart_agent-bNqyFW5D5X-DEFAULT \
  --log-stream-name-prefix "2026/01/12/[runtime-logs" \
  --follow
```

### 4. Observability 대시보드

https://console.aws.amazon.com/cloudwatch/home?region=us-west-2#gen-ai-observability/agent-core

---

## 📦 최종 파일 구조

```
tests/agentcore/OpenDART/
├── 📄 README.md                         # 전체 가이드
├── 📄 QUICKSTART.md                     # 5분 빠른 시작
├── 📄 DEPLOYMENT.md               # 본 문서 (배포 완료 요약)
│
├── 🐍 agent.py                          # AgentCore 진입점 ✅
├── 🐍 opendart_workflow.py              # LangGraph 워크플로우
├── 🐍 tools.py                          # 도구 함수
│
├── ⚙️  .bedrock_agentcore.yaml          # AgentCore 설정 ⭐ snake_case
├── ⚙️  .bedrock_agentcore.yaml.sample   # 설정 샘플 (참고용)
├── ⚙️  .env.example                     # 환경 변수 템플릿
├── 📦 requirements.txt                  # Python 의존성
│
├── 🧪 test_agent.py                     # 로컬 테스트
├── 🧪 test_invocation.py                # 배포된 에이전트 테스트
│
├── 🚀 deploy.sh                         # 배포 스크립트
├── 🔐 add_permissions.sh                # IAM 권한 추가
│
├── 🚫 .bedrock_agentcore/               # 로컬 캐시 (Git 무시)
└── 🚫 .gitignore                        # 🔄 업데이트됨
```

---

## 🔄 배포 과정 요약

### 1차 시도 - camelCase (실패)
```
openDartAgent ❌ → ValidationException (정규식 패턴 오류)
```

### 2차 시도 - camelCase (성공 후 삭제)
```
openDartAgent ✅ → 배포 성공
              🗑️ → 사용자 요청으로 삭제 (snake_case 선호)
```

### 3차 시도 - snake_case (최종 성공)
```
opendart_agent ✅ → 배포 성공
               ✅ → Python 컨벤션에 맞음
               ✅ → AWS 이름 규칙 준수
```

---

## 🎯 핵심 교훈

### 1. `.bedrock_agentcore.yaml` 필수
- `agentcore deploy` 실행 시 반드시 필요
- 프로젝트 루트에 위치해야 함
- 배포 후 자동으로 업데이트됨 (agent_id, agent_arn 등)

### 2. `.bedrock_agentcore/` 디렉토리
- 배포 시 자동 생성되는 로컬 캐시
- `.gitignore`에 추가 필수
- 재생성 가능하므로 버전 관리 불필요

### 3. 이름 규칙 준수
- 하이픈(`-`) 사용 불가
- 언더스코어(`_`) 사용 가능
- snake_case 권장 (Python 프로젝트)

### 4. IAM 권한 재사용
- 동일한 IAM 역할을 여러 에이전트가 공유 가능
- 에이전트 삭제 시 다른 에이전트가 사용 중이면 IAM 역할 보존

---

## 📚 추가 명령어

### 에이전트 목록 확인
```bash
agentcore configure list
```

### 특정 에이전트 상태 확인
```bash
agentcore status --agent opendart_agent
```

### 런타임 세션 종료
```bash
agentcore stop-session --agent opendart_agent
```

---

## 🎉 다음 단계

1. **프로덕션 배포**
   - 환경 변수 외부화 (Parameter Store)
   - 모니터링 알람 설정
   - 비용 최적화

2. **기능 확장**
   - Memory 통합 (대화 컨텍스트)
   - Gateway 통합 (보안 강화)
   - 멀티 회사 비교 분석

3. **CI/CD 통합**
   - GitHub Actions 워크플로우
   - 자동 테스트 & 배포

---

## 📞 참고 자료

- [Bedrock AgentCore 문서](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/)
- [AgentCore CLI 가이드](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-get-started-toolkit.html)
- [Agent 이름 규칙](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_CreateAgentRuntime.html)

---

**작성자**: Sanghyoun Kim
**마지막 업데이트**: 2026-01-12
**Agent ARN**: `arn:aws:bedrock-agentcore:us-west-2:058384207838:runtime/opendart_agent-bNqyFW5D5X`
