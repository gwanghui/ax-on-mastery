# OpenDART 재무 정보 조회 에이전트 - AgentCore 배포 가이드

한국 전자공시시스템(OpenDART) API를 사용하여 기업 재무 정보를 조회하는 LangGraph 기반 에이전트를 **Amazon Bedrock AgentCore**에 배포하는 가이드입니다.

---

## 📋 목차

1. [개요](#-개요)
2. [Amazon Bedrock AgentCore란?](#-amazon-bedrock-agentcore란)
3. [아키텍처](#-아키텍처)
4. [사전 요구사항](#-사전-요구사항)
5. [빠른 시작](#-빠른-시작)
6. [상세 배포 단계](#-상세-배포-단계)
7. [사용법](#-사용법)
8. [테스트](#-테스트)
9. [문제 해결](#-문제-해결)
10. [참고 자료](#-참고-자료)

---

## 🎯 개요

이 프로젝트는 기존 LangChain 체인 내에 포장되어 있던 OpenDART 에이전트를 독립적인 **AgentCore 에이전트**로 마이그레이션한 것입니다.

### 주요 기능

- **회사명 & 연도 자동 추출**: LLM을 사용하여 사용자 쿼리에서 정보 추출
- **DynamoDB 통합**: 기업 코드 조회
- **OpenDART API 호출**: 한국 금융감독원 전자공시 시스템 연동
- **지능형 요약**: Bedrock LLM으로 재무 데이터 요약
- **권한 관리**: 관리자 그룹 기반 접근 제어
- **LangGraph 워크플로우**: 시각화 가능한 상태 관리

### 기술 스택

- **Amazon Bedrock AgentCore**: 에이전트 런타임
- **LangGraph**: 워크플로우 오케스트레이션
- **Amazon Bedrock**: Claude 3.5 Sonnet (LLM)
- **Amazon DynamoDB**: 기업 정보 저장소
- **AWS Secrets Manager**: API 키 보안 관리
- **OpenDART API**: 재무 데이터 소스

---

## 🚀 Amazon Bedrock AgentCore란?

**Amazon Bedrock AgentCore**는 개발자가 5분 이내에 AI 에이전트를 구축하고 배포할 수 있는 서비스입니다.

### AgentCore vs Bedrock Agent

| 항목 | Bedrock Agent | **AgentCore** |
|------|---------------|---------------|
| **관리 방식** | AWS 완전 관리 | 개발자 직접 제어 |
| **코드 제어** | 제한적 | **완전한 제어** |
| **프레임워크 지원** | 제한적 | LangGraph, Strands, OpenAI SDK 등 |
| **배포 방법** | 콘솔/API | **CLI (agentcore)** |
| **유연성** | 낮음 | **높음** |
| **사용 사례** | 간단한 워크플로우 | **복잡한 에이전트 로직** |

이 프로젝트는 **AgentCore**를 사용합니다.

### AgentCore의 장점

- ✅ **빠른 배포**: `agentcore deploy` 한 번으로 배포
- ✅ **자동 설정**: IAM 역할, CloudWatch 로깅 자동 생성
- ✅ **로컬 개발**: `agentcore dev`로 로컬 테스트
- ✅ **프레임워크 자유**: LangGraph, LangChain 등 원하는 프레임워크 사용

---

## 🏗️ 아키텍처

### 전체 아키텍처

```
┌─────────────────┐
│   사용자 쿼리   │
│  "우리은행의    │
│  2024년 재무    │
│   정보 조회"    │
└────────┬────────┘
         │
         v
┌─────────────────────────────────────┐
│   AgentCore Runtime (Lambda)        │
│  ┌───────────────────────────────┐ │
│  │   agent.py (진입점)           │ │
│  │   - invoke() 함수 실행        │ │
│  └────────────┬──────────────────┘ │
│               │                     │
│               v                     │
│  ┌───────────────────────────────┐ │
│  │   LangGraph Workflow          │ │
│  │  ┌─────────────────────────┐ │ │
│  │  │ 1. process_input        │ │ │◄─── Bedrock (Claude 3.5)
│  │  │    - 회사명/연도 추출    │ │ │
│  │  └─────────────────────────┘ │ │
│  │  ┌─────────────────────────┐ │ │
│  │  │ 2. get_financial        │ │ │◄─── DynamoDB (기업 코드)
│  │  │    - DynamoDB 조회       │ │ │
│  │  │    - OpenDART API 호출  │ │ │◄─── OpenDART API
│  │  └─────────────────────────┘ │ │
│  │  ┌─────────────────────────┐ │ │
│  │  │ 3. summarize            │ │ │◄─── Bedrock (Claude 3.5)
│  │  │    - 재무 데이터 요약    │ │ │
│  │  └─────────────────────────┘ │ │
│  └───────────────────────────────┘ │
└─────────────────────────────────────┘
         │
         v
┌─────────────────┐
│   요약된 응답   │
└─────────────────┘
```

### LangGraph 워크플로우

```
[START] → process_input → get_financial → summarize → [END]
            │                 │              │
            v                 v              v
        Bedrock LLM      DynamoDB +      Bedrock LLM
       (정보 추출)      OpenDART API     (데이터 요약)
```

---

## ✅ 사전 요구사항

### 1. 소프트웨어

- **Python 3.10 이상**
  ```bash
  python3 --version  # 3.10+ 확인
  ```

- **AWS CLI 설정**
  ```bash
  aws configure
  aws sts get-caller-identity  # 자격 증명 확인
  ```

- **pip** (Python 패키지 관리자)

### 2. AWS 리소스

#### DynamoDB 테이블
테이블 이름: `corporation`

필수 필드:
- `corp_code` (String): 기업 코드
- `corp_name` (String): 기업 이름

필수 GSI (Global Secondary Index):
- 인덱스 이름: `byCorpName`
- 파티션 키: `corp_name`

#### Secrets Manager
시크릿 이름: `SharedApiKeysSecret9EA666ED-572OnP2nyPDs`

시크릿 값 형식:
```json
{
  "OPENDART_API_KEY": "your-actual-api-key"
}
```

OpenDART API 키 발급: https://opendart.fss.or.kr/

#### Bedrock 모델 액세스
- 리전: **us-west-2**
- 모델: **Claude 3.5 Sonnet (anthropic.claude-3-5-sonnet-20241022-v2:0)**

Bedrock 콘솔에서 모델 액세스 요청:
https://console.aws.amazon.com/bedrock/

### 3. IAM 권한

배포하는 사용자/역할에 필요한 권한:
- `bedrock:InvokeModel`
- `dynamodb:Query`, `dynamodb:GetItem`
- `secretsmanager:GetSecretValue`
- Lambda 및 IAM 역할 생성 권한

---

## 🚀 빠른 시작

### 1단계: AgentCore CLI 설치

```bash
pip install bedrock-agentcore-starter-toolkit
```

### 2단계: 프로젝트 디렉토리로 이동

```bash
cd tests/agentcore/OpenDART
```

### 3단계: 의존성 설치

```bash
pip install -r requirements.txt
```

### 4단계: 배포 스크립트 실행

```bash
./deploy.sh
```

또는 수동 배포:

```bash
agentcore deploy
```

### 5단계: 에이전트 호출

```bash
agentcore invoke '{"prompt": "우리은행의 2024년 재무 정보를 알려줘", "user_groups": ["admin"]}'
```

---

## 📖 상세 배포 단계

### 방법 1: 자동 배포 (권장)

```bash
# CLI 설치부터 자동으로 수행
./deploy.sh --install-cli

# 배포 후 자동 테스트
./deploy.sh --test
```

### 방법 2: 수동 배포

#### Step 1: CLI 설치
```bash
pip install bedrock-agentcore-starter-toolkit
```

#### Step 2: 의존성 설치
```bash
pip install -r requirements.txt
```

#### Step 3: AWS 자격 증명 확인
```bash
aws sts get-caller-identity
```

#### Step 4: 환경 변수 설정 (선택)
```bash
cp .env.example .env
# .env 파일 편집
```

#### Step 5: 배포
```bash
agentcore deploy
```

배포 과정:
1. Python 코드를 zip으로 패키징
2. AgentCore Runtime에 업로드
3. IAM 역할 자동 생성
4. CloudWatch 로그 그룹 생성
5. Lambda 함수 생성 및 설정

#### Step 6: 배포 확인
```bash
agentcore invoke '{"prompt": "테스트", "user_groups": ["admin"]}'
```

---

## 💻 사용법

### 기본 호출

```bash
agentcore invoke '{"prompt": "우리은행의 2024년 재무 정보를 알려줘", "user_groups": ["admin"]}'
```

### 다양한 쿼리 예제

```bash
# 전체 재무 정보 조회
agentcore invoke '{"prompt": "삼성전자의 2023년 재무제표를 보여줘", "user_groups": ["admin"]}'

# 특정 항목 조회
agentcore invoke '{"prompt": "SK하이닉스의 2024년 당기순이익은?", "user_groups": ["admin"]}'

# 연도 비교
agentcore invoke '{"prompt": "현대자동차의 2023년과 2024년 매출 비교", "user_groups": ["admin"]}'
```

### 권한 없는 사용자 테스트

```bash
agentcore invoke '{"prompt": "우리은행의 재무 정보", "user_groups": ["user"]}'
# 응답: "권한이 없습니다. 관리자 인증이 필요합니다."
```

### 요약 건너뛰기 (Raw 데이터)

```bash
agentcore invoke '{"prompt": "우리은행 2024", "user_groups": ["admin"], "skip_summary": true}'
```

### 로컬 개발 서버

```bash
# 로컬 개발 서버 시작
agentcore dev

# 별도 터미널에서 호출
agentcore invoke --dev '{"prompt": "테스트"}'
```

### Python에서 직접 호출

```python
from agent import invoke

result = invoke({
    "prompt": "우리은행의 2024년 재무 정보를 알려줘",
    "user_groups": ["admin"]
})

print(result["response"])
print(result["metadata"])
```

---

## 🧪 테스트

### 1. 로컬 테스트 (모킹)

```bash
python test_agent.py --mock
```

이 방법은 실제 AWS 리소스 없이 모킹된 응답으로 테스트합니다.

### 2. 로컬 테스트 (실제 AWS)

```bash
python test_agent.py
```

실제 DynamoDB, Bedrock, OpenDART API를 호출합니다.

### 3. 배포된 에이전트 테스트

```bash
agentcore invoke '{"prompt": "우리은행의 2024년 재무 정보를 알려줘", "user_groups": ["admin"]}'
```

### 4. 자동화된 테스트

```bash
./deploy.sh --test
```

---

## 🔧 문제 해결

### 1. AgentCore CLI 설치 오류

**증상**: `pip install bedrock-agentcore-starter-toolkit` 실패

**해결**:
```bash
# Python 3.10+ 확인
python3 --version

# pip 업그레이드
pip install --upgrade pip

# 재시도
pip install bedrock-agentcore-starter-toolkit
```

### 2. Bedrock 모델 액세스 오류

**증상**: `AccessDeniedException: Could not access model`

**해결**:
1. Bedrock 콘솔 접속: https://console.aws.amazon.com/bedrock/
2. **us-west-2** 리전 선택
3. "Model access" 메뉴에서 Claude 3.5 Sonnet 활성화

### 3. DynamoDB 테이블 없음

**증상**: `ResourceNotFoundException: Requested resource not found`

**해결**:
```bash
# 테이블 존재 확인
aws dynamodb describe-table --table-name corporation --region us-west-2

# GSI 확인
aws dynamodb describe-table --table-name corporation --region us-west-2 | jq '.Table.GlobalSecondaryIndexes'
```

GSI `byCorpName`이 없으면 생성:
```bash
aws dynamodb update-table \
  --table-name corporation \
  --attribute-definitions AttributeName=corp_name,AttributeType=S \
  --global-secondary-index-updates \
    "[{\"Create\":{\"IndexName\":\"byCorpName\",\"KeySchema\":[{\"AttributeName\":\"corp_name\",\"KeyType\":\"HASH\"}],\"Projection\":{\"ProjectionType\":\"ALL\"},\"ProvisionedThroughput\":{\"ReadCapacityUnits\":5,\"WriteCapacityUnits\":5}}}]" \
  --region us-west-2
```

### 4. Secrets Manager 시크릿 없음

**증상**: `ResourceNotFoundException: Secrets Manager can't find the specified secret`

**해결**:
```bash
# 시크릿 생성
aws secretsmanager create-secret \
  --name SharedApiKeysSecret9EA666ED-572OnP2nyPDs \
  --secret-string '{"OPENDART_API_KEY":"your-actual-api-key"}' \
  --region ap-northeast-2
```

### 5. IAM 권한 오류

**증상**: `AccessDeniedException`

**해결**:
AgentCore가 자동 생성한 IAM 역할에 권한 추가:

```bash
# Lambda 역할 확인
aws lambda get-function --function-name opendart-financial-agent --region us-west-2 | jq '.Configuration.Role'

# 정책 추가 (예: DynamoDB)
aws iam attach-role-policy \
  --role-name <role-name> \
  --policy-arn arn:aws:iam::aws:policy/AmazonDynamoDBReadOnlyAccess
```

### 6. Lambda 타임아웃

**증상**: `Task timed out after 3.00 seconds`

**해결**:
`agentcore.yaml`에서 `timeout` 값 증가 (이미 300초로 설정됨).

### 7. LangGraph 임포트 오류

**증상**: `ImportError: cannot import name 'StateGraph'`

**해결**:
```bash
# LangGraph 버전 확인
pip show langgraph

# 최신 버전으로 업그레이드
pip install --upgrade langgraph>=0.2.0
```

### 8. CloudWatch 로그 확인

```bash
# 로그 그룹 확인
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/opendart --region us-west-2

# 최근 로그 보기
aws logs tail /aws/lambda/opendart-financial-agent --follow --region us-west-2
```

---

## 📊 파일 구조

```
tests/agentcore/OpenDART/
├── 📄 README.md                         # 본 가이드 (전체 문서)
├── 📄 QUICKSTART.md                     # 5분 빠른 시작 가이드
├── 📄 DEPLOYMENT.md               # 배포 완료 요약 및 참고사항
│
├── 🐍 agent.py                          # AgentCore 진입점 (BedrockAgentCoreApp)
├── 🐍 opendart_workflow.py              # LangGraph 워크플로우
├── 🐍 tools.py                          # 도구 함수 (DynamoDB, OpenDART, Secrets)
│
├── ⚙️  .bedrock_agentcore.yaml          # AgentCore 설정 (필수, Git 무시)
├── ⚙️  .bedrock_agentcore.yaml.sample   # AgentCore 설정 샘플
├── ⚙️  .env.example                     # 환경 변수 템플릿
├── 📦 requirements.txt                  # Python 의존성
│
├── 🧪 test_agent.py                     # 로컬 단위 테스트
├── 🧪 test_invocation.py                # 배포된 에이전트 호출 테스트
│
├── 🚀 deploy.sh                         # 배포 헬퍼 스크립트
├── 🔐 add_permissions.sh                # IAM 권한 추가 스크립트
│
└── 🚫 .bedrock_agentcore/               # 로컬 캐시 (Git 무시)
```

### 주요 파일 설명

#### 📄 문서 파일

**`README.md`** (본 파일)
- 전체 가이드 문서
- 개요, 아키텍처, 배포 방법, 문제 해결 등

**`QUICKSTART.md`**
- 5분 빠른 시작 가이드
- 필수 단계만 간단히 설명

**`DEPLOYMENT.md`**
- 배포 완료 요약
- `.bedrock_agentcore.yaml` 설명
- 에이전트 이름 규칙
- 삭제 명령어 등

#### 🐍 Python 코드

**`agent.py`**
- AgentCore 진입점 (BedrockAgentCoreApp 통합)
- `@app.entrypoint` 데코레이터로 진입점 정의
- `invoke(payload)`: 메인 핸들러 함수
- `lambda_handler()`: Lambda 호환 핸들러

**`opendart_workflow.py`**
- LangGraph 워크플로우 정의
- `create_opendart_graph()`: 그래프 생성 함수
- 노드: `process_input`, `get_financial`, `summarize`
- Bedrock Converse API로 LLM 호출

**`tools.py`**
- `get_corp_code()`: DynamoDB 기업 코드 조회
- `call_dart_api()`: OpenDART API 호출
- `get_opendart_api_key()`: Secrets Manager에서 API 키 조회
- `check_authorization()`: 사용자 권한 검증

#### ⚙️ 설정 파일

**`.bedrock_agentcore.yaml`** (필수, Git 무시)
- AgentCore CLI가 요구하는 설정 파일
- 에이전트 이름, 진입점, AWS 리소스 정보
- 배포 후 자동으로 업데이트됨 (agent_id, agent_arn 등)
- ⚠️ **주의**: `.gitignore`에 추가되어 Git에 커밋되지 않음

**`.bedrock_agentcore.yaml.sample`**
- `.bedrock_agentcore.yaml`의 샘플 파일
- 참고용 템플릿

**`.env.example`**
- 로컬 개발용 환경 변수 템플릿
- 실제 사용 시 `.env`로 복사 후 값 입력

**`requirements.txt`**
- Python 의존성 패키지 목록
- bedrock-agentcore, langgraph, boto3 등

#### 🧪 테스트 파일

**`test_agent.py`**
- 로컬 단위 테스트 스크립트
- `--mock` 옵션: 모킹된 AWS 서비스 사용
- 기본: 실제 AWS 리소스 사용

**`test_invocation.py`**
- 배포된 에이전트를 boto3로 직접 호출
- AgentCore Runtime 테스트용

#### 🚀 스크립트

**`deploy.sh`**
- 배포 자동화 스크립트
- `--install-cli`: CLI 설치
- `--dev`: 로컬 개발 서버
- `--test`: 배포 후 테스트

**`add_permissions.sh`**
- IAM 권한 추가 스크립트
- Bedrock, DynamoDB, Secrets Manager 권한 자동 추가

---

## 🔐 보안 고려사항

### 1. API 키 관리
- ✅ **DO**: Secrets Manager 사용
- ❌ **DON'T**: 환경 변수나 코드에 직접 저장

### 2. 권한 최소화
- AgentCore IAM 역할에 필요한 최소 권한만 부여
- 리소스 ARN을 명시적으로 지정

### 3. 로깅
- CloudWatch Logs에 민감한 정보 로깅하지 않음
- API 키, 기업 코드 등은 마스킹

### 4. 접근 제어
- 관리자 그룹 검증 강화
- Amazon Verified Permissions 통합 고려

---

## 🚀 다음 단계

### 고급 기능 추가

1. **메모리 통합**
   - 대화 히스토리 유지
   - 컨텍스트 기반 응답

2. **Gateway 통합**
   - 외부 API 호출 보안 강화
   - API 키 관리 자동화

3. **멀티 회사 비교**
   - 여러 회사 재무 정보 동시 조회
   - 비교 분석 기능

4. **캐싱**
   - ElastiCache로 자주 조회되는 데이터 캐싱
   - 응답 속도 개선

5. **비동기 처리**
   - SQS를 통한 대량 조회
   - 장기 실행 작업 처리

### 모니터링 & 운영

1. **CloudWatch 대시보드**
   - Lambda 메트릭 시각화
   - 오류율, 지연 시간 모니터링

2. **X-Ray 추적**
   ```bash
   aws lambda update-function-configuration \
     --function-name opendart-financial-agent \
     --tracing-config Mode=Active \
     --region us-west-2
   ```

3. **알람 설정**
   - 오류율 임계값 초과 시 SNS 알림
   - Lambda 동시 실행 한도 모니터링

4. **비용 최적화**
   - Lambda 메모리 크기 최적화
   - Bedrock 모델 캐싱
   - DynamoDB 온디맨드 vs 프로비저닝 분석

---

## 📚 참고 자료

### 공식 문서

- [Amazon Bedrock AgentCore 개발자 가이드](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/)
- [AgentCore Starter Toolkit](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-get-started-toolkit.html)
- [LangGraph 공식 문서](https://langchain-ai.github.io/langgraph/)
- [Bedrock Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html)
- [OpenDART API 가이드](https://opendart.fss.or.kr/guide/main.do)

### GitHub 저장소

- [Amazon Bedrock AgentCore 샘플](https://github.com/awslabs/amazon-bedrock-agentcore-samples/)
- [LangGraph 예제](https://github.com/langchain-ai/langgraph/tree/main/examples)

### 관련 블로그

- [AWS Blog - Introducing Amazon Bedrock AgentCore](https://aws.amazon.com/blogs/machine-learning/)

---

## 📝 라이선스

이 프로젝트는 AxOnMastery 프로젝트의 일부입니다.

---

## 🤝 기여

문제가 발생하거나 개선 사항이 있으면 이슈를 생성하거나 PR을 제출해주세요.

---

## 📞 지원

질문이나 도움이 필요하면 다음을 참고하세요:
- AWS Support
- Bedrock AgentCore GitHub Issues
- 사내 Slack 채널

---

**마지막 업데이트**: 2026-01-12

**버전**: 1.0.0
