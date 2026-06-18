# OpenDART Agent를 Amazon Bedrock Agent로 배포하기

이 가이드는 현재 LangChain 기반으로 구현된 OpenDART Agent를 Amazon Bedrock Agent로 마이그레이션하는 상세한 단계를 제공합니다.

## 목차

1. [아키텍처 개요](#아키텍처-개요)
2. [현재 구현 분석](#현재-구현-분석)
3. [Bedrock Agent 아키텍처](#bedrock-agent-아키텍처)
4. [단계별 배포 가이드](#단계별-배포-가이드)
5. [테스트 및 검증](#테스트-및-검증)
6. [문제 해결](#문제-해결)

---

## 아키텍처 개요

### 현재 구조 (LangChain 기반)

```
사용자 질의
    ↓
LangChain 래퍼 (BedrockChatAdapter)
    ↓
LangGraph 워크플로우
    ├─ process_user_input (회사명/연도 추출)
    ├─ get_financial_data (DynamoDB + OpenDART API 조회)
    └─ summarize_data (재무 정보 요약)
    ↓
응답 반환
```

### 목표 구조 (Bedrock Agent)

```
사용자 질의
    ↓
Amazon Bedrock Agent (Foundation Model)
    ↓
Action Group (Lambda Function)
    ├─ get_corp_code (DynamoDB 기업 코드 조회)
    └─ get_financial_data (OpenDART API 호출)
    ↓
Agent가 자연어로 응답 생성
```

---

## 현재 구현 분석

### 주요 기능

1. **사용자 입력 처리** (`process_user_input`)
   - LLM을 사용하여 회사명과 연도 추출
   - DynamoDB에서 기업 코드 조회
   - 권한 검증 (Amazon Verified Permissions)

2. **재무 데이터 조회** (`get_financial_data`)
   - OpenDART API 호출 (fnlttSinglAcnt.json)
   - 재무상태표, 손익계산서, 현금흐름표 데이터 수집

3. **데이터 요약** (`summarize_data`)
   - LLM을 사용하여 재무 데이터 요약
   - 사용자 친화적 응답 생성

### 제거 가능한 부분

- `BedrockChatAdapter` 부모 클래스 → Bedrock Agent가 채팅 관리
- `genai_core` 모듈 의존성 → Lambda Function만 필요
- LangGraph 워크플로우 → Bedrock Agent의 오케스트레이션으로 대체
- `process_user_input`의 LLM 호출 → Agent의 Foundation Model이 처리

---

## Bedrock Agent 아키텍처

### 핵심 컴포넌트

1. **Agent**: 사용자 대화를 관리하고 Foundation Model 호출
2. **Foundation Model**: Claude 3 Sonnet 등 (회사명/연도 추출, 응답 생성)
3. **Action Group**: Lambda Function과 연동하여 특정 작업 수행
4. **Knowledge Base**: (선택사항) 기업 정보 검색

### Action Group 정의

두 개의 주요 액션이 필요합니다:

```yaml
actions:
  - get_corp_code:
      description: "회사 이름으로 기업 코드를 조회합니다"
      parameters:
        - corp_name: "조회할 회사 이름 (예: 우리은행)"

  - get_financial_data:
      description: "기업 코드와 연도로 OpenDART에서 재무 정보를 조회합니다"
      parameters:
        - corp_code: "기업 코드 (8자리)"
        - bsns_year: "회계 연도 (예: 2024)"
```

---

## 단계별 배포 가이드

### 1단계: 사전 준비

#### 필수 리소스 확인

- [ ] DynamoDB 테이블: `corporation` (GSI: `byCorpName`)
- [ ] AWS Secrets Manager: `OPENDART_API_KEY`
- [ ] IAM 권한: Lambda 실행 역할
- [ ] us-west-2 리전 사용 (Bedrock Agent 지원)

#### AWS CLI 설정

```bash
aws configure set region us-west-2
aws sts get-caller-identity  # 계정 확인
```

---

### 2단계: Lambda Function 생성

#### 2.1 Lambda 코드 준비

파일: `lambda_function.py` (이 디렉토리 참조)

주요 변경사항:
- LangChain/genai_core 의존성 제거
- boto3만 사용
- Action Group 응답 형식으로 변환

#### 2.2 배포 패키지 생성

```bash
cd /home/ubuntu/ax-on-mastery/tests/agentcore/OpenDART

# 의존성 설치
pip install requests -t ./package/

# Lambda 함수 복사
cp lambda_function.py ./package/

# ZIP 파일 생성
cd package
zip -r ../opendart-agent-lambda.zip .
cd ..
```

#### 2.3 Lambda Function 배포

```bash
# Lambda 실행 역할 생성 (또는 기존 역할 사용)
aws iam create-role \
  --role-name OpenDARTAgentLambdaRole \
  --assume-role-policy-document file://lambda-trust-policy.json

# Lambda Function 생성
aws lambda create-function \
  --function-name opendart-agent-handler \
  --runtime python3.12 \
  --role arn:aws:iam::ACCOUNT_ID:role/OpenDARTAgentLambdaRole \
  --handler lambda_function.lambda_handler \
  --zip-file fileb://opendart-agent-lambda.zip \
  --timeout 60 \
  --memory-size 512 \
  --environment Variables="{OPENDART_API_KEY_SECRET_NAME=OPENDART_API_KEY}"
```

---

### 3단계: Action Group OpenAPI 스키마 작성

파일: `action-group-schema.json` (이 디렉토리 참조)

OpenAPI 3.0 형식으로 Lambda 함수의 API를 정의합니다.

---

### 4단계: Bedrock Agent 생성

#### 4.1 Agent 생성

```bash
aws bedrock-agent create-agent \
  --agent-name "OpenDARTFinancialAgent" \
  --agent-resource-role-arn "arn:aws:iam::ACCOUNT_ID:role/BedrockAgentServiceRole" \
  --foundation-model "anthropic.claude-3-sonnet-20240229-v1:0" \
  --instruction file://agent-instructions.txt \
  --region us-west-2
```

**agent-instructions.txt 내용** (이 디렉토리 참조):

```
당신은 한국 기업의 재무 정보를 제공하는 전문 금융 에이전트입니다.

역할:
- 사용자가 요청한 기업의 재무제표 정보를 OpenDART API를 통해 조회
- 재무상태표, 손익계산서, 현금흐름표 등의 정보를 사용자 친화적으로 설명
- 관리자 권한이 있는 사용자만 접근 가능

워크플로우:
1. 사용자 질의에서 회사명과 연도를 파악
2. get_corp_code 액션으로 기업 코드 조회
3. get_financial_data 액션으로 재무 정보 조회
4. 재무 데이터를 요약하여 명확하게 설명

보안:
- 관리자 그룹에 속한 사용자만 접근 허용
- 권한이 없는 경우: "권한이 없습니다. 관리자 인증이 필요합니다." 응답
```

#### 4.2 Action Group 추가

```bash
# Agent ID 확인 (이전 단계 출력에서)
AGENT_ID="YOUR_AGENT_ID"

aws bedrock-agent create-agent-action-group \
  --agent-id $AGENT_ID \
  --agent-version DRAFT \
  --action-group-name "OpenDARTActions" \
  --action-group-executor lambda="arn:aws:lambda:us-west-2:ACCOUNT_ID:function:opendart-agent-handler" \
  --api-schema file://action-group-schema.json
```

#### 4.3 Agent 준비 (Prepare)

```bash
aws bedrock-agent prepare-agent \
  --agent-id $AGENT_ID
```

#### 4.4 Alias 생성

```bash
aws bedrock-agent create-agent-alias \
  --agent-id $AGENT_ID \
  --agent-alias-name "production" \
  --description "Production version of OpenDART Agent"
```

---

### 5단계: 권한 설정

#### 5.1 Lambda 실행 역할에 필요한 권한 추가

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:Query",
        "dynamodb:GetItem"
      ],
      "Resource": [
        "arn:aws:dynamodb:*:*:table/corporation",
        "arn:aws:dynamodb:*:*:table/corporation/index/byCorpName"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue"
      ],
      "Resource": "arn:aws:secretsmanager:*:*:secret:OPENDART_API_KEY-*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:*"
    }
  ]
}
```

#### 5.2 Bedrock Agent가 Lambda를 호출할 수 있도록 권한 추가

```bash
aws lambda add-permission \
  --function-name opendart-agent-handler \
  --statement-id bedrock-agent-invoke \
  --action lambda:InvokeFunction \
  --principal bedrock.amazonaws.com \
  --source-arn "arn:aws:bedrock:us-west-2:ACCOUNT_ID:agent/$AGENT_ID"
```

---

### 6단계: CDK로 배포 (선택사항)

CDK TypeScript 코드: `cdk-stack.ts` (이 디렉토리 참조)

```bash
cd /home/ubuntu/ax-on-mastery
npm run cdk deploy OpenDARTAgentStack
```

---

## 테스트 및 검증

### CLI 테스트

테스트 스크립트: `test_agent.py` (이 디렉토리 참조)

```bash
python test_agent.py \
  --agent-id "YOUR_AGENT_ID" \
  --agent-alias-id "YOUR_ALIAS_ID" \
  --prompt "우리은행의 2024년 재무 정보를 알려줘"
```

### 예상 결과

```
사용자: 우리은행의 2024년 재무 정보를 알려줘

Agent 사고 과정:
1. 사용자가 "우리은행"과 "2024년" 정보를 요청
2. get_corp_code 액션으로 "우리은행" 조회 → corp_code: 00123456
3. get_financial_data 액션으로 재무 데이터 조회
4. 응답 생성

최종 응답:
우리은행의 2024년 재무 정보를 요약해드리겠습니다.

**매출 및 손익 현황**
- 당기순이익: 1,234억원
- 영업이익: 2,345억원
...
```

---

## 주요 차이점 정리

| 항목 | LangChain 구현 | Bedrock Agent 구현 |
|------|----------------|-------------------|
| 오케스트레이션 | LangGraph | Bedrock Agent |
| LLM 호출 | 직접 호출 (genai_core) | Agent가 자동 처리 |
| 대화 관리 | 수동 구현 | Agent가 자동 관리 |
| 스트리밍 | 수동 구현 | Agent 내장 지원 |
| 권한 관리 | AVP 수동 호출 | Agent Instructions + Lambda |
| 배포 복잡도 | 높음 (많은 의존성) | 낮음 (Lambda + Agent) |
| 비용 | LangChain + LLM 호출 | Agent + Lambda |

---

## 장단점 분석

### Bedrock Agent의 장점

1. **간소화된 아키텍처**: LangGraph, genai_core 등 제거
2. **자동 대화 관리**: 컨텍스트, 히스토리 자동 처리
3. **스트리밍 지원**: 내장 스트리밍 기능
4. **관리형 서비스**: 스케일링, 모니터링 자동화
5. **AWS 통합**: CloudWatch, X-Ray 등과 자연스러운 통합

### 고려사항

1. **제한된 커스터마이징**: LangGraph보다 유연성 낮음
2. **리전 제약**: us-west-2 등 특정 리전만 지원
3. **비용**: Agent 호출 비용 + Lambda 비용
4. **학습 곡선**: 새로운 Bedrock Agent 개념 이해 필요

---

## 문제 해결

### 문제 1: Lambda 타임아웃

**증상**: OpenDART API 호출 시간 초과

**해결**:
```bash
aws lambda update-function-configuration \
  --function-name opendart-agent-handler \
  --timeout 120
```

### 문제 2: DynamoDB 접근 거부

**증상**: `AccessDeniedException` 에러

**해결**: Lambda 실행 역할에 DynamoDB 권한 추가 (5.1 참조)

### 문제 3: Agent가 Action을 호출하지 않음

**증상**: Agent가 답변만 하고 Lambda를 호출하지 않음

**해결**:
1. Agent Instructions 명확화 (액션 사용 시점 명시)
2. OpenAPI 스키마의 description 개선
3. Agent를 다시 Prepare

---

## 다음 단계

1. **프로덕션 배포 체크리스트**
   - [ ] Lambda 함수 모니터링 설정 (CloudWatch Alarms)
   - [ ] Agent 버전 관리 전략 수립
   - [ ] 비용 알림 설정
   - [ ] 에러 핸들링 강화

2. **기능 확장**
   - [ ] Knowledge Base 추가 (기업 정보 검색)
   - [ ] 멀티턴 대화 지원
   - [ ] 재무 데이터 비교 분석 기능
   - [ ] 차트/그래프 생성

3. **보안 강화**
   - [ ] Amazon Verified Permissions 통합
   - [ ] API Gateway + Cognito 인증
   - [ ] 감사 로그 강화

---

## 참고 자료

- [Amazon Bedrock Agents 공식 문서](https://docs.aws.amazon.com/bedrock/latest/userguide/agents.html)
- [Bedrock Agent Action Groups](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-action-create.html)
- [OpenDART API 문서](https://opendart.fss.or.kr/guide/main.do)
- [AWS Lambda Python](https://docs.aws.amazon.com/lambda/latest/dg/lambda-python.html)

---

## 문의 및 지원

이슈 발생 시 프로젝트 GitHub Issues에 문의해주세요.
