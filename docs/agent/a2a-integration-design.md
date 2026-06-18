# A2A Direct 통신 모드 설계

## 목적

Agent Team에서 기존 MCP Gateway 경로 외에 A2A(Agent-to-Agent) 프로토콜 기반 직접 통신 모드를 선택할 수 있도록 한다. Proxy Lambda hop을 제거하여 latency를 1~3초 절감하고, 외부 agent 통합을 자연스럽게 지원한다.

## 현재 구조 (MCP Gateway 모드)

```
Supervisor → MCP Gateway (OAuth) → Proxy Lambda (guardrails) → AgentCore Runtime (SSE)
```

- MCP Gateway: OAuth 토큰 검증, tool 접근 제어
- Proxy Lambda: rate limit, circuit breaker, PII 스캔, 페이로드 검증, SSE 파싱
- 장점: 중앙 집중식 통제
- 단점: 2개 hop 추가 (latency 1~3초)

## 제안 구조 (A2A Direct 모드)

```
Supervisor → A2A Client (OAuth token) → AgentCore Runtime (JSON-RPC, port 9000)
```

- ax-on-mastery가 구독자에게 agent별 OAuth token 발급
- Supervisor가 A2A client로 subagent를 직접 호출
- 장점: latency 절감, 외부 agent 통합 용이
- 단점: guardrails는 각 agent 자체 책임

## 통신 모드 선택

팀 생성/수정 시 사용자가 선택:

| 모드 | 경로 | latency | 통제 |
|------|------|---------|------|
| MCP Gateway (기본) | Supervisor → Gateway → Proxy Lambda → Runtime | 높음 | 중앙 집중 |
| A2A Direct | Supervisor → A2A Client → Runtime | 낮음 | 분산 (agent 자체) |

## 구현 계획

### Phase 1: 인프라 준비

#### 1.1 하이브리드 통신 구조

팀 단위 모드 선택 대신, agent별로 통신 방식을 자동 결정:

```
팀 생성 시 agent 자동 분류:
- AgentCore agent (ARN 기반) → MCP Gateway tools (SigV4 인증, 기존 방식)
- 외부 agent (catalog:xxx) → A2A protocol tools (OAuth2 Bearer token)

하나의 supervisor agent가 두 종류의 tool을 동시에 사용
→ 사용자가 통신 모드를 선택할 필요 없음
→ 내부/외부 agent를 자유롭게 조합 가능
```

#### 1.2 Agent Card Registry 테이블

agent card 정보를 저장하는 테이블 신규 생성:

```
AgentCardRegistryTable:
  agentCardId: string (PK)        # Agent Card 고유 ID
  agentRuntimeArn: string         # AgentCore Runtime ARN
  a2aEndpoint: string             # A2A endpoint URL
  agentName: string
  description: string
  capabilities: list              # agent가 제공하는 skill 목록
  authScheme: "oauth2" | "sigv4"  # 인증 방식
  authConfig: map                 # OAuth discovery URL, client ID 등
  status: "ACTIVE" | "INACTIVE"
  registeredBy: string            # 등록한 사용자 ID
  createdAt: string
  updatedAt: string
```

#### 1.3 A2A Server 배포 지원

각 agent를 A2A server로도 배포할 수 있도록 지원:

- 현재: `BedrockAgentCoreApp` + `@app.entrypoint` (port 8080, SSE)
- A2A: `A2AServer` + FastAPI (port 9000, JSON-RPC)
- 하나의 agent가 두 프로토콜을 동시에 지원하거나, 배포 시 프로토콜 선택

AgentCore Runtime은 프로토콜별 포트가 다름:
- HTTP (기존): port 8080, path `/invocations`
- MCP: port 8000, path `/mcp`
- A2A: port 9000, path `/`

### Phase 2: 인증/인가 시스템 (ax-on-mastery as Identity Broker)

ax-on-mastery가 agent marketplace의 인증 중개자(Identity Broker) 역할을 수행한다.
외부 agent 통합이 A2A 모드의 핵심 목적이며, ax-on-mastery가 구독자와 agent 제공자 사이의 인증을 중개한다.

#### 2.0 인증 아키텍처 개요

```
┌─────────────────────────────────────────────────────────────────┐
│                    ax-on-mastery (Identity Broker)               │
│                                                                  │
│  Cognito User Pool                                               │
│  ├── Resource Server: "ax-agents"                                │
│  │   └── Scopes: "ax-agents/<agentCardId>.invoke" (agent별)     │
│  │                                                               │
│  ├── 구독 승인 시:                                                │
│  │   └── App Client 생성 (per-subscription)                      │
│  │       ├── client_id / client_secret 발급                      │
│  │       ├── allowed scope: "ax-agents/<agentCardId>.invoke"     │
│  │       └── grant type: client_credentials                      │
│  │                                                               │
│  └── Token Endpoint:                                             │
│      POST /oauth2/token (Cognito 기본 제공)                      │
│      → access_token (JWT, 1시간)                                 │
└─────────────────────────────────────────────────────────────────┘

인증 플로우:

1. Agent 제공자(A) → ax-on-mastery에 Agent Card 등록
2. 구독자(B) → 구독 신청 → Admin 승인
3. 승인 시 → Cognito App Client 생성 → client_id/secret 발급
4. Agent B → client_id/secret로 Cognito token endpoint 호출 → JWT 발급
5. Agent B → JWT를 Authorization: Bearer 헤더에 담아 Agent A 호출
6. Agent A → JWT를 Cognito JWKS로 자체 검증 (ax-on-mastery에 매번 요청 불필요)
   ├── signature 확인
   ├── scope에 자기 agentCardId가 있는지 확인
   └── 유효하면 응답
7. JWT 만료(1시간) 시 → Agent B가 같은 client_id/secret로 새 JWT 발급
```

#### 2.1 설계 근거

A2A 프로토콜 스펙(v1.0, Section 7)에 따르면:
- 인증은 A2A 프로토콜 외부(out-of-band)에서 처리
- Agent Card의 `securitySchemes`에 인증 요구사항을 선언
- 클라이언트가 credential을 획득한 후 HTTP 헤더로 전달
- OAuth 2.0 Client Credentials Grant가 machine-to-machine 통신에 권장

[출처: A2A Protocol Spec v1.0 Section 7.3](https://a2a-protocol.org/latest/specification/#73-client-authentication-process)

AWS AgentCore Runtime도 OAuth 2.0 Bearer Token과 SigV4를 지원하며,
JWT 기반 inbound authorization을 Cognito와 연동하는 패턴을 공식 문서에서 제공한다.

[출처: AWS AgentCore Inbound Auth](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-oauth.html)

Client Credentials Grant를 선택한 이유:
- agent-to-agent 통신은 사용자 개입 없는 machine-to-machine 통신
- refresh token이 불필요 (client_id/secret으로 언제든 새 token 발급)
- 구현이 단순 (authorization code flow 대비)
- A2A 프로토콜 스펙과 업계 best practice에서 권장하는 방식

[출처: A2A Authentication Best Practices](https://a2a.plus/docs/authentication)

#### 2.2 Agent Card 등록 플로우

```
1. Agent 제공자 → ax-on-mastery에 Agent Card 등록
   POST /api/agent-cards
   {
     "name": "math_agent",
     "version": "1.0.0",
     "description": "수학 문제 풀이 agent",
     "endpoint": {
       "url": "https://my-agent.example.com/a2a",
       "protocol": "A2A/1.0"
     },
     "skills": [{"id": "arithmetic", "name": "Arithmetic", ...}],
     "authentication": {
       "method": "OAuth2_ClientCredentials",
       "tokenEndpoint": null  // ax-on-mastery Cognito가 제공 (등록 시 불필요)
     }
   }

2. Admin 검토 → 승인 → status: ACTIVE
3. ax-on-mastery → Cognito Resource Server에 해당 agent scope 등록
   scope: "ax-agents/<agentCardId>.invoke"
```

#### 2.3 구독 승인 시 Credential 발급

```
1. 사용자 B → agent 구독 요청 (기존 subscribeToAgent 플로우)
2. Admin 승인
3. ax-on-mastery → Cognito App Client 생성 (per-subscription):
   - client_name: "sub-<subscriptionId>"
   - allowed_oauth_flows: ["client_credentials"]
   - allowed_oauth_scopes: ["ax-agents/<agentCardId>.invoke"]
   - generate_secret: true
4. client_id + client_secret를 Secrets Manager에 저장
   - secret name: "a2a/subscriptions/<subscriptionId>"
   - secret value: {"client_id": "...", "client_secret": "...", "token_endpoint": "..."}
5. 구독자에게 client_id/secret 전달 (UI에서 1회 표시 또는 다운로드)
```

#### 2.4 Token 발급 및 갱신

```
구독자의 Agent B가 외부 Agent A를 호출할 때:

1. Secrets Manager에서 client_id/secret 조회
2. Cognito token endpoint로 Client Credentials Grant 요청:
   POST https://cognito-idp.<region>.amazonaws.com/<pool-id>/oauth2/token
   Content-Type: application/x-www-form-urlencoded
   Authorization: Basic base64(client_id:client_secret)
   
   grant_type=client_credentials&scope=ax-agents/<agentCardId>.invoke

3. 응답: access_token (JWT, 1시간 유효)
4. Agent A 호출 시 Authorization: Bearer <access_token> 헤더 포함
5. 만료 시 동일 방식으로 새 token 발급 (refresh token 불필요)
```

#### 2.5 Agent A 측 Token 검증

Agent A(외부 agent)가 ax-on-mastery 발급 JWT를 검증하는 방법:

```
1. Agent Card 등록 시 ax-on-mastery가 JWKS URL 제공:
   https://cognito-idp.<region>.amazonaws.com/<pool-id>/.well-known/jwks.json

2. Agent A는 요청 수신 시:
   a. Authorization: Bearer <token> 헤더에서 JWT 추출
   b. JWKS endpoint에서 공개키 조회 (캐싱 권장)
   c. JWT signature 검증
   d. Claims 확인:
      - iss: Cognito User Pool URL과 일치
      - scope: "ax-agents/<자기 agentCardId>.invoke" 포함
      - exp: 만료되지 않음
   e. 유효하면 요청 처리, 아니면 401 반환

3. A2A 프로토콜 스펙에 따른 Agent Card securitySchemes 선언:
   {
     "securitySchemes": {
       "axOnMastery": {
         "oauth2SecurityScheme": {
           "flows": {
             "clientCredentials": {
               "tokenUrl": "https://cognito-idp.<region>.amazonaws.com/<pool-id>/oauth2/token",
               "scopes": {
                 "ax-agents/<agentCardId>.invoke": "Invoke this agent"
               }
             }
           }
         }
       }
     },
     "security": [{"axOnMastery": ["ax-agents/<agentCardId>.invoke"]}]
   }
```

#### 2.6 구독 취소/만료 처리

```
구독 revoke 시:
1. Cognito App Client 삭제 → 더 이상 token 발급 불가
2. Secrets Manager secret 삭제
3. 기존 발급된 JWT는 만료(1시간)까지 유효
   - 긴급 차단 필요 시: Cognito token revocation API 사용 가능
   - 또는 Agent A에 revocation list 전달 (선택적)
```

#### 2.7 구현 대상 파일

| 구분 | 파일 | 변경 내용 |
|------|------|-----------|
| CDK | `lib/agent-stack/index.ts` | Cognito Resource Server 설정 |
| Backend | `team_manager.py` → `approve_subscription` | Cognito App Client 생성, Secrets Manager 저장 |
| Backend | `team_manager.py` → `revoke_subscription` | Cognito App Client 삭제, Secret 삭제 |
| Backend | `_resolve_a2a_endpoints` | catalog에서 auth 정보 읽어 config에 포함 |
| Supervisor | `agent.py` → `_fetch_oauth2_token` | Secrets Manager에서 credential 읽어 token 발급 |
| Frontend | Agent Card 등록 UI | JWKS URL 자동 표시, 검증 가이드 제공 |

### Phase 3: Supervisor Agent 변경

#### 3.1 A2A Client Tool 구현

Supervisor agent에서 A2A client를 tool로 사용:

```python
from strands.agent.a2a_agent import A2AAgent

# A2A 모드: agent card에서 endpoint와 인증 정보를 가져와 직접 호출
a2a_agents = []
for card in agent_cards:
    a2a_agent = A2AAgent(
        agent_url=card["a2aEndpoint"],
        auth_token=card["oauth_token"],
    )
    a2a_agents.append(a2a_agent)

supervisor = Agent(
    model=bedrock_model,
    tools=a2a_agents,  # A2A agent가 tool로 등록됨
    system_prompt=system_prompt,
)
```

#### 3.2 하이브리드 Tool 구성

supervisor agent가 agent 유형에 따라 자동으로 tool을 구성:

```python
# 팀 생성 시 자동 분류 (team_manager.py)
internal_arns = [a for a in agent_arns if not a.startswith("catalog:")]
external_ids = [a for a in agent_arns if a.startswith("catalog:")]

# supervisor agent (agent.py) — 두 종류의 tool을 동시에 사용
gateway_tools = _filter_tools(selected_arns)  # MCP Gateway (AgentCore agents)
a2a_tools = _get_a2a_agents()                 # A2A (external agents)
tools = gateway_tools + a2a_tools             # 하이브리드
```

### Phase 4: Frontend UI 변경

#### 4.1 팀 생성/수정 화면

통신 모드 선택 UI 추가:

```
Agent Team 설정
├── Team Name: [입력]
├── System Prompt: [입력]
├── Communication Mode:
│   ○ MCP Gateway (기본) — 중앙 통제, guardrails 내장
│   ○ A2A Direct — 낮은 latency, 외부 agent 지원
├── Agents: [선택]
└── [생성]
```

#### 4.2 Agent Card 등록 화면

Agent 관리 > Agent Card 등록:

```
Agent Card 등록
├── Agent Runtime ARN: [입력]
├── A2A Endpoint: [자동 생성 또는 입력]
├── Agent Name: [입력]
├── Description: [입력]
├── Auth Scheme: [OAuth2 / SigV4]
├── Auth Config: [입력]
└── [등록]
```

## 변경 대상 파일

### CDK / 인프라
- `lib/agent-stack/index.ts` — AgentCardRegistry DynamoDB 테이블 추가
- `lib/chatbot-api/rest-api.ts` — agent card CRUD API 추가

### Backend API
- `src/lambda/chatbot-api/functions/api-handler/routes/agents.py` — agent card 관련 resolver 추가
- `src/lambda/python-sdk/python/genai_core/auth.py` — A2A token 발급 로직
- `infrastructure/terraform/modules/chatbot-api/functions/api-handler/services/team_manager.py` — 하이브리드 agent 분류 처리

### Supervisor Agent
- `lib/agent-stack/supervisor-agent/agent.py` — A2A client tool 분기 로직

### Frontend
- `src/frontend/react-app/src/components/` — 팀 생성 UI에 통신 모드 선택 추가
- GraphQL schema — agent card 타입 추가

### Subagent
- 각 agent에 A2A server 모드 추가 (기존 HTTP entrypoint와 병행)

## 마이그레이션 전략

1. 기존 팀: AgentCore agent만 포함, MCP Gateway로 동작, 변경 없음
2. 신규 팀: 내부/외부 agent를 자유롭게 조합 가능 (자동 분류)
3. 외부 agent 추가: catalog에서 구독한 외부 agent를 팀에 추가하면 supervisor 재배포
4. 점진적 전환: 외부 agent 통합을 충분히 테스트한 후 확대

## 참고 자료

- [A2A Protocol Specification](https://a2a-protocol.org/latest/specification/)
- [AgentCore Runtime A2A 배포 가이드](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-a2a.html)
- [A2A Protocol Contract](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-a2a-protocol-contract.html)
- [AWS 블로그: A2A Protocol Support in AgentCore Runtime](https://aws.amazon.com/blogs/machine-learning/introducing-agent-to-agent-protocol-support-in-amazon-bedrock-agentcore-runtime/)
- [Strands A2A Agent](https://strandsagents.com/docs/user-guide/concepts/multi-agent/agent-to-agent/)
