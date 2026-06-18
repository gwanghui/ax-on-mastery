# AppSync WebSocket 테스트 스크립트 사용 가이드

Cognito 인증을 통해 AppSync WebSocket에 접속하여 GraphQL 구독(subscription)과 뮤테이션(mutation)을 테스트하는 방법을 설명합니다.

## 사전 준비

### 필수 도구

- **AWS CLI**: CloudFormation/Cognito 조회 및 인증에 사용
- **wscat**: WebSocket 클라이언트 (`npm install -g wscat`)
- **jq**: JSON 처리 (`sudo apt install jq` 또는 `brew install jq`)
- **python3**: WebSocket 수신 메시지의 Unicode 디코딩에 사용

### 환경 변수

```bash
# Cognito 인증 정보 (미설정 시 스크립트 실행 중 입력 프롬프트 표시)
export COGNITO_USERNAME=user@example.com
export COGNITO_PASSWORD=yourpassword

# 선택 사항 (기본값 사용 가능)
export AWS_REGION=ap-northeast-2          # 기본값: ap-northeast-2
export STACK_NAME=AxOnMasteryStack        # 기본값: AxOnMasteryStack
```

## 스크립트 구성

| 스크립트 | 용도 |
|---------|------|
| `appsync-connect-websocket.sh` | WebSocket 구독 연결 (메시지 수신) |
| `appsync-send-query.sh` | GraphQL mutation으로 쿼리 전송 (메시지 발신) |

## 전체 흐름

```
터미널 1: WebSocket 구독 (수신 대기)     터미널 2: curl로 쿼리 전송
─────────────────────────────────     ──────────────────────────────
1. CloudFormation에서 엔드포인트 조회     1. CloudFormation에서 엔드포인트 조회
2. Cognito JWT 토큰 획득               2. Cognito JWT 토큰 획득
3. wscat으로 WebSocket 연결             3. curl로 sendQuery mutation 호출
4. connection_init 전송
5. subscription 등록
6. 메시지 수신 대기                     ──→  응답이 WebSocket으로 스트리밍됨
```

## Step 1: WebSocket 구독 연결 (터미널 1)

```bash
./scripts/appsync-connect-websocket.sh [SESSION_ID]
```

- `SESSION_ID`를 생략하면 `test-session-<timestamp>` 형태로 자동 생성됩니다.
- 스크립트가 자동으로 CloudFormation에서 엔드포인트 정보를 조회하고, Cognito에서 JWT 토큰을 획득한 뒤 wscat으로 WebSocket에 연결합니다.

### 연결 후 수동 조작

**1) 연결 초기화** - 다음 JSON을 입력합니다:

```json
{ "type": "connection_init" }
```

기대 응답: `{"type":"connection_ack"}`

**2) 구독 등록** - 스크립트가 출력하는 구독 페이로드를 복사하여 붙여넣습니다:

📌 아래에서 `SESSION_ID`, `JWT_TOKEN`, `API_HOST` 값을 실제 값으로 대체하여 스크립트가 표시해 줍니다.

```json
{ "id": "1", "type": "start", "payload": { "data": "{\"query\": \"subscription ReceiveMessages($sessionId: String) { receiveMessages(sessionId: $sessionId) { data sessionId userId __typename } }\", \"variables\": {\"sessionId\": \"SESSION_ID\"}}", "extensions": { "authorization": { "Authorization": "JWT_TOKEN", "host": "API_HOST" } } } }
```

> 스크립트가 실제 JWT 토큰, API Host, Session ID 값을 채워서 출력해줍니다.

기대 응답: `{"type":"start_ack","id":"1"}`

**3) 메시지 수신 대기** - 이후 해당 세션으로 전송된 메시지가 실시간으로 수신됩니다. 수신된 메시지의 Unicode는 자동으로 디코딩되어 한글/이모지가 정상 출력됩니다.

종료: `Ctrl+C`

## Step 2: 쿼리 전송 (터미널 2)

```bash
./scripts/appsync-send-query.sh [SESSION_ID] [OPTIONS]
```

### 기본 사용 예시

```bash
# 기본 세션(session-1234)으로 "안녕하세요" 전송
./scripts/appsync-send-query.sh

# 특정 세션에 메시지 전송
./scripts/appsync-send-query.sh my-session --text "안녕하세요"

# 워크스페이스와 모델 지정
./scripts/appsync-send-query.sh my-session \
  --text "What is AWS?" \
  --workspace-id "workspace-123" \
  --model-name "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
```

### 옵션 목록

| 옵션 | 기본값 | 설명 |
|------|--------|------|
| `--text TEXT` | `안녕하세요` | 전송할 메시지 |
| `--model-name NAME` | `us.anthropic.claude-sonnet-4-5-20250929-v1:0` | 모델 ID |
| `--provider PROVIDER` | `bedrock` | 모델 제공자 |
| `--workspace-id ID` | (없음) | RAG 워크스페이스 ID |
| `--max-tokens NUM` | `2000` | 최대 토큰 수 |
| `--temperature NUM` | `0.7` | Temperature |
| `--top-p NUM` | `0.9` | Top-P |
| `--streaming BOOL` | `true` | 스트리밍 활성화 |
| `--use-semantic-search BOOL` | `false` | 시맨틱 검색 사용 |
| `--help` | | 도움말 표시 |

### 내부 동작

스크립트는 내부적으로 다음과 같은 curl 요청을 수행합니다:

```bash
# 1. Cognito JWT 토큰 획득
JWT_TOKEN=$(aws cognito-idp initiate-auth \
  --auth-flow USER_PASSWORD_AUTH \
  --client-id $CLIENT_ID \
  --auth-parameters USERNAME=$USER,PASSWORD=$PASS \
  --query 'AuthenticationResult.IdToken' --output text)

# 2. curl로 AppSync GraphQL mutation 호출
curl -s -X POST "$APPSYNC_ENDPOINT" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -d '{"query": "mutation SendQuery($data: String) { sendQuery(data: $data) }", "variables": {"data": "..."}}'
```

## 통합 테스트 예시

```bash
# 터미널 1: WebSocket 구독 연결
export COGNITO_USERNAME=user@example.com
export COGNITO_PASSWORD=yourpassword
./scripts/appsync-connect-websocket.sh test-session-001

# (connection_init 및 subscription 등록 후)

# 터미널 2: 쿼리 전송
export COGNITO_USERNAME=user@example.com
export COGNITO_PASSWORD=yourpassword
./scripts/appsync-send-query.sh test-session-001 --text "서울의 날씨를 알려주세요"

# 터미널 1에서 스트리밍 응답 수신 확인
```

## 참고 사항

- 두 스크립트 모두 CloudFormation 스택 출력에서 AppSync 엔드포인트와 Cognito 설정을 자동으로 가져옵니다.
- JWT 토큰은 스크립트 실행 시마다 새로 발급됩니다. 토큰이 만료되면 스크립트를 다시 실행하세요.
- WebSocket 구독 스크립트는 수신 메시지의 Unicode 이스케이프(`\uXXXX`)를 자동으로 디코딩하여 한글과 이모지를 정상 출력합니다.
- `--help` 옵션으로 각 스크립트의 상세 사용법을 확인할 수 있습니다.
