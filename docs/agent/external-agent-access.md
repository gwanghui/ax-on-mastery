# AX On Mastery — 외부 시스템의 Agent 호출 가이드

## 개요

AX On Mastery에 등록된 Agent를 외부 시스템(다른 AI Agent, 백엔드 서비스, 자동화 파이프라인 등)에서 호출할 수 있습니다.

핵심 원칙:
- 인증/인가는 AX On Mastery가 중앙 관리
- 실제 트래픽은 외부 시스템이 Agent를 직접 호출 (AX On Mastery 경유 안 함)
- 구독이 해지되면 새로운 접속 자격증명 발급이 차단됨

## 아키텍처

```
┌─────────────────┐     ① Cognito 인증      ┌──────────────────┐
│                 │ ──────────────────────→ │  AWS Cognito     │
│  외부 시스템     │ ←────────────────────── │  (User Pool)     │
│  (Agent/서비스)  │     Access Token        └──────────────────┘
│                 │
│                 │     ② Agent 접속 정보 요청 (Access Token)
│                 │ ──────────────────────→ ┌──────────────────┐
│                 │                         │  AX On Mastery   │
│                 │ ←────────────────────── │  (AppSync API)   │
│                 │     endpoint + 인증방식  │                  │
│                 │                         │  - 구독 확인      │
│                 │                         │  - 접속 정보 반환  │
│                 │                         └──────────────────┘
│                 │
│                 │     ③ Agent 직접 호출
│                 │ ──────────────────────→ ┌──────────────────┐
│                 │ ←────────────────────── │  Agent           │
└─────────────────┘     응답               │  (AgentCore/외부) │
                                           └──────────────────┘
```

## 사전 준비

### 1. Cognito User 생성

외부 시스템용 Cognito user를 생성합니다. AX On Mastery의 admin이 수행합니다.

```bash
# User 생성
aws cognito-idp admin-create-user \
  --user-pool-id ap-northeast-2_XXXXXXX \
  --username external-system-a@company.com \
  --user-attributes Name=email,Value=external-system-a@company.com \
  --temporary-password "TempPass123!" \
  --region ap-northeast-2

# user 그룹에 추가
aws cognito-idp admin-add-user-to-group \
  --user-pool-id ap-northeast-2_XXXXXXX \
  --username external-system-a@company.com \
  --group-name user \
  --region ap-northeast-2
```

### 2. Agent 구독 승인

외부 시스템 user가 AX On Mastery UI에 로그인하여 원하는 Agent에 구독 신청하거나,
admin이 Management 탭에서 직접 구독을 부여합니다.

구독이 ACTIVE 상태여야 Agent 접속 정보를 받을 수 있습니다.

## 호출 흐름

### Step 1: Cognito 인증 (Access Token 발급)

```python
import boto3

cognito = boto3.client("cognito-idp", region_name="ap-northeast-2")

# 최초 로그인 (임시 비밀번호 → 새 비밀번호 설정 필요)
# 이후에는 새 비밀번호로 로그인
response = cognito.initiate_auth(
    ClientId="YOUR_APP_CLIENT_ID",   # AX On Mastery Cognito App Client ID
    AuthFlow="USER_PASSWORD_AUTH",
    AuthParameters={
        "USERNAME": "external-system-a@company.com",
        "PASSWORD": "YourPassword123!",
    },
)

access_token = response["AuthenticationResult"]["AccessToken"]
# 유효기간: 기본 1시간
# 만료 시 RefreshToken으로 갱신 가능
```

> Access Token은 기본 1시간 후 만료됩니다.
> `RefreshToken`을 사용하면 재로그인 없이 갱신할 수 있습니다.

### Step 2: Agent 접속 정보 조회

Access Token으로 AX On Mastery의 GraphQL API를 호출합니다.

```python
import requests

APPSYNC_URL = "https://xxxxx.appsync-api.ap-northeast-2.amazonaws.com/graphql"

query = """
query GetAgentAccessInfo($agentCardId: ID!) {
  getAgentAccessInfo(agentCardId: $agentCardId) {
    agentName
    agentCardId
    deploymentType
    endpoint
    protocol
    authentication {
      method
      region
    }
  }
}
"""

response = requests.post(
    APPSYNC_URL,
    json={"query": query, "variables": {"agentCardId": "YOUR_AGENT_CARD_ID"}},
    headers={"Authorization": access_token},
)

agent_info = response.json()["data"]["getAgentAccessInfo"]
print(agent_info)
```

응답 예시 (AgentCore Runtime agent):
```json
{
  "agentName": "translator_agent",
  "agentCardId": "abc-123-def",
  "deploymentType": "agentcore",
  "endpoint": "arn:aws:bedrock-agentcore:us-west-2:015074556834:runtime/translator_agent-xxx",
  "protocol": "MCP/1.0",
  "authentication": {
    "method": "sigv4",
    "region": "us-west-2",
    "credentials": {
      "accessKeyId": "ASIA...",
      "secretAccessKey": "xxx...",
      "sessionToken": "FwoGZX...",
      "expiration": "2026-03-23T07:15:00+00:00"
    }
  }
}
```

> AgentCore agent의 경우 15분짜리 임시 AWS 자격증명이 함께 발급됩니다.
> 이 자격증명으로만 agent를 호출할 수 있으며, 만료 후 다시 요청해야 합니다.
> 구독이 해지되면 새 자격증명 발급이 거부됩니다.

응답 예시 (외부 agent):
```json
{
  "agentName": "my-external-nlp",
  "agentCardId": "xyz-456",
  "deploymentType": "external",
  "endpoint": "https://api.example.com/agent",
  "protocol": "REST/HTTP",
  "authentication": {
    "method": "api_key"
  }
}
```

> 구독이 ACTIVE가 아니면 에러가 반환됩니다.
> admin이 구독을 해지하면 이 API 호출이 실패합니다.

### Step 3: Agent 직접 호출

`deploymentType`과 `authentication.method`에 따라 호출 방식이 다릅니다.

#### AgentCore Runtime Agent (SigV4 인증)

AgentCore에 배포된 agent는 AWS SigV4 서명이 필요합니다.
`getAgentAccessInfo`가 발급한 임시 자격증명을 사용합니다.

```python
import boto3
import json
import uuid

# getAgentAccessInfo에서 받은 임시 자격증명 사용
creds = agent_info["authentication"]["credentials"]

agentcore = boto3.client(
    "bedrock-agentcore",
    region_name=agent_info["authentication"]["region"],  # us-west-2
    aws_access_key_id=creds["accessKeyId"],
    aws_secret_access_key=creds["secretAccessKey"],
    aws_session_token=creds["sessionToken"],
)

response = agentcore.invoke_agent_runtime(
    agentRuntimeArn=agent_info["endpoint"],
    runtimeSessionId=str(uuid.uuid4()),  # 33자 이상
    payload=json.dumps({"prompt": "Hello를 한국어로 번역해줘"}).encode("utf-8"),
)

# 응답 파싱 (streaming)
for chunk in response.get("response", []):
    if isinstance(chunk, bytes):
        print(chunk.decode("utf-8"), end="")
```

> 임시 자격증명은 15분 후 만료됩니다.
> 만료 시 `getAgentAccessInfo`를 다시 호출하면 구독 확인 후 새 자격증명이 발급됩니다.
> 외부 시스템의 자체 IAM role에는 `InvokeAgentRuntime` 권한이 필요 없습니다.

#### Agent Team (SigV4 인증)

Agent Team도 AgentCore Runtime으로 배포되므로 동일한 방식입니다.
endpoint가 supervisor agent의 Runtime ARN입니다.

```python
response = agentcore.invoke_agent_runtime(
    agentRuntimeArn=agent_info["endpoint"],  # supervisor runtime ARN
    runtimeSessionId=str(uuid.uuid4()),
    payload=json.dumps({
        "prompt": "이 문서를 분석하고 번역해줘",
        "session_id": "my-session-001",
    }).encode("utf-8"),
)
```

#### 외부 Agent (HTTP 호출)

외부 agent는 등록 시 설정한 인증 방식에 따라 호출합니다.

```python
import requests

headers = {"Content-Type": "application/json"}

# 인증 방식에 따라 header 추가
auth_method = agent_info["authentication"]["method"]
if auth_method == "api_key":
    headers["X-API-Key"] = "YOUR_API_KEY"
elif auth_method == "bearer_token":
    headers["Authorization"] = "Bearer YOUR_TOKEN"

response = requests.post(
    agent_info["endpoint"],
    json={"prompt": "Analyze this text"},
    headers=headers,
    timeout=120,
)

result = response.json()
print(result)
```

> 외부 agent의 API Key나 Bearer Token은 AX On Mastery가 관리하지 않습니다.
> 해당 agent 운영자에게 별도로 발급받아야 합니다.

## 보안 모델

### 인증 (Authentication)

| 단계 | 방식 | 설명 |
|---|---|---|
| AX On Mastery API 호출 | Cognito Access Token | 외부 시스템이 누구인지 확인 |
| AgentCore agent 호출 | AWS SigV4 | IAM role 기반 AWS API 인증 |
| 외부 agent 호출 | API Key / OAuth / None | agent별 자체 인증 |

### 인가 (Authorization)

| 수준 | 방식 | 설명 |
|---|---|---|
| Discovery | 구독 상태 확인 | `getAgentAccessInfo`는 ACTIVE 구독이 있을 때만 접속 정보 반환 |
| Invocation (AgentCore) | IAM Policy | Runtime ARN에 대한 `InvokeAgentRuntime` 권한 필요 |
| Invocation (외부) | agent 자체 인증 | AX On Mastery 관할 밖 |

### 접근 제어 시나리오

| 시나리오 | 결과 |
|---|---|
| 구독 ACTIVE + IAM 권한 있음 | ✅ 호출 가능 |
| 구독 ACTIVE + IAM 권한 없음 | ❌ AgentCore가 거부 (AccessDenied) |
| 구독 해지 + IAM 권한 있음 | ⚠️ `getAgentAccessInfo` 실패, 하지만 ARN을 알면 직접 호출 가능 |
| 구독 해지 + IAM 권한 없음 | ❌ 호출 불가 |

### 구독 해지 시 접근 차단

구독이 해지되면:
1. `getAgentAccessInfo` API가 에러를 반환하여 새로운 접속 정보 발급이 차단됩니다.
2. AgentCore agent의 경우, 향후 STS 임시 자격증명 발급 방식을 도입하면 자격증명 만료 후 호출이 완전히 차단됩니다.
3. 외부 agent의 경우, 해당 agent 운영자가 API Key를 폐기해야 완전히 차단됩니다.

> 사내 플랫폼에서는 Discovery 레벨 제어만으로도 충분합니다.
> 악의적 사용보다는 실수 방지가 목적이기 때문입니다.

## Agent 유형별 비교

| | AgentCore | Agent Team | 외부 Agent |
|---|---|---|---|
| 배포 위치 | AWS AgentCore Runtime | AWS AgentCore Runtime | 외부 서버 |
| 호출 프로토콜 | SigV4 + InvokeAgentRuntime | SigV4 + InvokeAgentRuntime | HTTP POST |
| 인증 | IAM (SigV4) | IAM (SigV4) | API Key / OAuth / None |
| 접근 제어 | IAM Policy + 구독 | IAM Policy + 구독 | 구독 (Discovery만) |
| 트래픽 경로 | 외부 → AgentCore 직접 | 외부 → AgentCore 직접 | 외부 → 외부 agent 직접 |

## 참고: AgentCore Resource-Based Policy

AgentCore Runtime은 Resource-Based Policy를 지원합니다.
특정 IAM role에만 agent 호출을 허용하는 세밀한 접근 제어가 가능합니다.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "AWS": "arn:aws:iam::123456789012:role/ExternalSystemRole"
    },
    "Action": "bedrock-agentcore:InvokeAgentRuntime",
    "Resource": "arn:aws:bedrock-agentcore:us-west-2:015074556834:runtime/AGENT_ID"
  }]
}
```

이 정책을 agent runtime에 직접 부착하면, 지정된 IAM role만 해당 agent를 호출할 수 있습니다.
구독 해지 시 이 정책에서 해당 role을 제거하면 완전한 접근 차단이 가능합니다.

[출처: AWS 공식 문서 — Resource-based policies for Amazon Bedrock AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/resource-based-policies.html)

## 향후 개선 계획

1. ~~**STS 임시 자격증명 발급**~~: ✅ 구현 완료. `getAgentAccessInfo`에서 15분짜리 임시 AWS credentials를 발급. 구독 해지 시 자격증명 만료로 자동 차단.

2. **M2M 인증 (Client Credentials Grant)**: 사람 계정이 아닌 시스템 전용 자격증명으로 인증. 외부 파트너사 연동 시 필요.

3. **Gateway Interceptor**: agent 호출 시점에 실시간으로 구독 상태를 확인하는 Lambda interceptor. 가장 확실한 접근 제어이지만 구현 복잡도가 높음.
