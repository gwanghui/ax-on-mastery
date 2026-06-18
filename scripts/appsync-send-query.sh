#!/bin/bash

################################################################################
# send-query.sh
#
# AppSync GraphQL sendQuery mutation을 curl로 호출하는 스크립트
#
# 사용법:
#   ./scripts/send-query.sh [OPTIONS]
#
# 옵션:
#   --text TEXT                       전송할 텍스트 메시지 (기본값: "안녕하세요")
#   --model-name NAME                 사용할 모델 이름
#   --provider PROVIDER               모델 제공자 (기본값: bedrock)
#   --workspace-id ID                 워크스페이스 ID (선택사항)
#   --session-id ID                   세션 ID (자동 생성 가능)
#   --max-tokens NUM                  최대 토큰 수 (기본값: 2000)
#   --temperature NUM                 Temperature 값 (기본값: 0.7)
#   --help                            도움말 표시
#
# 환경 변수:
#   AWS_REGION                        AWS 리전 (기본값: ap-northeast-2)
#   STACK_NAME                        CloudFormation 스택 이름 (기본값: AxOnMasteryStack)
#   COGNITO_USERNAME                  Cognito 사용자명 (설정 시 입력 프롬프트 스킵)
#   COGNITO_PASSWORD                  Cognito 비밀번호 (설정 시 입력 프롬프트 스킵)
#
# 예시:
#   ./scripts/send-query.sh --text "안녕하세요"
#   ./scripts/send-query.sh --text "What is AWS?" --workspace-id "workspace-123"
#   export COGNITO_USERNAME=user@example.com
#   export COGNITO_PASSWORD=mypassword
#   ./scripts/send-query.sh --text "Hello"
################################################################################

set -e

# 색상 코드 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 도움말 함수
show_help() {
    echo "Usage: $0 [SESSION_ID] [OPTIONS]"
    echo ""
    echo "Positional Arguments:"
    echo "  SESSION_ID                        Session ID (default: session-1234)"
    echo ""
    echo "Options:"
    echo "  --text TEXT                       Set text message to send (default: 안녕하세요)"
    echo "  --model-name NAME                 Set model name (default: us.anthropic.claude-3-7-sonnet-20250219-v1:0)"
    echo "  --provider PROVIDER               Set model provider (default: bedrock)"
    echo "  --workspace-id ID                 Set workspace ID (optional)"
    echo "  --max-tokens NUM                  Set max tokens (default: 2000)"
    echo "  --temperature NUM                 Set temperature (default: 0.7)"
    echo "  --top-p NUM                       Set top-p (default: 0.9)"
    echo "  --streaming BOOL                  Enable streaming (default: true)"
    echo "  --use-semantic-search BOOL        Use semantic search (default: false)"
    echo "  --help                            Show this help message"
    echo ""
    echo "Environment Variables:"
    echo "  AWS_REGION                        AWS region (default: ap-northeast-2)"
    echo "  STACK_NAME                        CloudFormation stack name (default: AxOnMasteryStack)"
    echo "  COGNITO_USERNAME                  Cognito username (skip prompt if set)"
    echo "  COGNITO_PASSWORD                  Cognito password (skip prompt if set)"
    echo ""
    echo "Examples:"
    echo "  $0                                               # Uses default session-1234"
    echo "  $0 my-session-id                                # Uses my-session-id"
    echo "  $0 my-session --text \"안녕하세요\""
    echo "  $0 abc123 --text \"What is AWS?\" --workspace-id \"workspace-123\""
    echo "  $0 test-session --text \"Explain AI\" --max-tokens 4000 --temperature 0.5"
    echo ""
    echo "  export COGNITO_USERNAME=user@example.com"
    echo "  export COGNITO_PASSWORD=mypassword"
    echo "  $0 my-session --text \"Hello\""
}

# 기본값 설정
PREFIX=""
TEXT="안녕하세요"
SESSION_ID="session-1234"
MODEL_NAME="us.anthropic.claude-sonnet-4-5-20250929-v1:0"
PROVIDER="bedrock"
MODEL_INTERFACE="langchain"
WORKSPACE_ID=""
STREAMING="true"
MAX_TOKENS="4096"
TEMPERATURE="0.7"
TOP_P="0.9"
USE_SEMANTIC_SEARCH="false"
APPLY_GUARDRAILS="false"
CONTEXT_DOCUMENT_LIMIT="10"

# 첫 번째 인수가 옵션이 아니면 SESSION_ID로 사용
if [[ $# -gt 0 && ! "$1" =~ ^-- ]]; then
    SESSION_ID="$1"
    shift
fi

# 명령행 인수 파싱
while [[ $# -gt 0 ]]; do
    case $1 in
        --prefix)
            PREFIX="$2"
            shift 2
            ;;
        --text)
            TEXT="$2"
            shift 2
            ;;
        --model-name)
            MODEL_NAME="$2"
            shift 2
            ;;
        --provider)
            PROVIDER="$2"
            shift 2
            ;;
        --workspace-id)
            WORKSPACE_ID="$2"
            shift 2
            ;;
        --max-tokens)
            MAX_TOKENS="$2"
            shift 2
            ;;
        --temperature)
            TEMPERATURE="$2"
            shift 2
            ;;
        --top-p)
            TOP_P="$2"
            shift 2
            ;;
        --streaming)
            STREAMING="$2"
            shift 2
            ;;
        --use-semantic-search)
            USE_SEMANTIC_SEARCH="$2"
            shift 2
            ;;
        --help)
            show_help
            exit 0
            ;;
        *)
            echo "❌ Error: Unknown option $1"
            show_help
            exit 1
            ;;
    esac
done


# AWS 설정
AWS_REGION="${AWS_REGION:-ap-northeast-2}"
STACK_NAME="${PREFIX}${STACK_NAME:-AxOnMasteryStack}"

# CloudFormation 스택에서 필요한 정보 가져오기
echo -e "${YELLOW}Getting configuration from CloudFormation...${NC}"
GRAPHQL_API_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`ChatbotApiGraphqlApiId`].OutputValue' --output text)
COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' --output text)
COGNITO_APP_CLIENT_ID=$(aws cognito-idp list-user-pool-clients --user-pool-id $COGNITO_USER_POOL_ID --region $AWS_REGION --query 'UserPoolClients[0].ClientId' --output text)

# 위의 변수들이 유효한지 검증
if [ -z "$GRAPHQL_API_ID" ] || [ -z "$COGNITO_USER_POOL_ID" ] || [ -z "$COGNITO_APP_CLIENT_ID" ]; then
    echo "❌ Error: Failed to retrieve necessary configuration from CloudFormation stack."
    echo "Please ensure that the stack '$STACK_NAME' exists in region '$AWS_REGION' and has the required outputs."
    exit 1
fi

# AWS AppSync GraphQL URL 얻어오기
APPSYNC_ENDPOINT=$(aws appsync get-graphql-api --api-id $GRAPHQL_API_ID --region $AWS_REGION --query 'graphqlApi.uris.GRAPHQL' --output text)

# 출력
echo "✅ Configuration retrieved successfully:"
echo "- AWS_REGION: $AWS_REGION"
echo "- STACK_NAME: $STACK_NAME"
echo "- GRAPHQL_API_ID: $GRAPHQL_API_ID"
echo "- COGNITO_USER_POOL_ID: $COGNITO_USER_POOL_ID"
echo "- COGNITO_APP_CLIENT_ID: $COGNITO_APP_CLIENT_ID"
echo "- APPSYNC_ENDPOINT: $APPSYNC_ENDPOINT"
echo ""


# 사용자 입력 받기
# 환경변수에서 인증 정보 읽기 또는 사용자 입력 받기
USERNAME="${COGNITO_USERNAME}"
PASSWORD="${COGNITO_PASSWORD}"

if [ -z "$USERNAME" ]; then
    read -p "Cognito Username: " USERNAME
fi

if [ -z "$PASSWORD" ]; then
    read -s -p "Password: " PASSWORD
    echo
fi

# 입력값 검증
if [ -z "$USERNAME" ] || [ -z "$PASSWORD" ]; then
    echo "❌ Error: Username and password are required"
    echo "You can set them as environment variables:"
    echo "export COGNITO_USERNAME=your_username"
    echo "export COGNITO_PASSWORD=your_password"
    exit 1
fi

# Cognito에서 JWT 토큰 획득
echo "Getting JWT token from Cognito..."
COGNITO_ID_TOKEN=$(aws cognito-idp initiate-auth \
  --region $AWS_REGION \
  --auth-flow USER_PASSWORD_AUTH \
  --client-id $COGNITO_APP_CLIENT_ID \
  --auth-parameters USERNAME=$USERNAME,PASSWORD=$PASSWORD \
  --query 'AuthenticationResult.IdToken' \
  --output text)

if [ "$COGNITO_ID_TOKEN" == "None" ] || [ -z "$COGNITO_ID_TOKEN" ]; then
  echo "❌ Failed to get JWT token. Please check your credentials."
  exit 1
fi

echo "✅ JWT token obtained successfully"
echo ""

# GraphQL Mutation 쿼리
GRAPHQL_QUERY='mutation SendQuery($data: String) {
  sendQuery(data: $data)
}'

# CTRL+C 처리
trap 'echo -e "\n${YELLOW}종료합니다.${NC}"; exit 0' INT

# 쿼리 전송 함수
send_query() {
  local CURRENT_TEXT="$1"

  # Request 객체 생성
  local REQUEST=$(cat <<REQEOF
{
  "action": "run",
  "modelInterface": "$MODEL_INTERFACE",
  "data": {
    "mode": "chain",
    "text": "$CURRENT_TEXT",
    "images": [],
    "documents": [],
    "videos": [],
    "modelName": "$MODEL_NAME",
    "provider": "$PROVIDER",
    "sessionId": "$SESSION_ID",
    "workspaceId": $([ -n "$WORKSPACE_ID" ] && echo "\"$WORKSPACE_ID\"" || echo "null"),
    "useSemanticSearch": $USE_SEMANTIC_SEARCH,
    "applyGuardrailsIfConfigured": $APPLY_GUARDRAILS,
    "contextDocumentLimit": $CONTEXT_DOCUMENT_LIMIT,
    "modelKwargs": {
      "streaming": $STREAMING,
      "maxTokens": $MAX_TOKENS,
      "temperature": $TEMPERATURE,
      "topP": $TOP_P
    }
  }
}
REQEOF
  )

  # GraphQL 요청 바디 생성
  local GRAPHQL_PAYLOAD=$(jq -n \
    --arg query "$GRAPHQL_QUERY" \
    --arg data "$REQUEST" \
    '{
      query: $query,
      variables: {
        data: $data
      }
    }'
  )

  echo -e "${BLUE}GraphQL 요청 전송 중...${NC}"
  echo -e "${YELLOW}텍스트:${NC} $CURRENT_TEXT"
  echo ""

  local RESPONSE=$(curl -s -X POST "$APPSYNC_ENDPOINT" \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $COGNITO_ID_TOKEN" \
    -d "$GRAPHQL_PAYLOAD")

  echo -e "${GREEN}응답:${NC}"
  echo "$RESPONSE" | jq .

  # 에러 체크
  if echo "$RESPONSE" | jq -e '.errors' > /dev/null 2>&1; then
      echo ""
      echo -e "${RED}오류 발생!${NC}"
      echo "$RESPONSE" | jq '.errors'
  fi
  echo ""
}

echo -e "${BLUE}==================================================${NC}"
echo -e "${BLUE}AppSync GraphQL sendQuery (interactive mode)${NC}"
echo -e "${BLUE}==================================================${NC}"
echo ""
echo -e "${YELLOW}엔드포인트:${NC} $APPSYNC_ENDPOINT"
echo -e "${YELLOW}세션 ID:${NC} $SESSION_ID"
echo -e "${YELLOW}모델:${NC} $MODEL_NAME"
echo ""
echo -e "${YELLOW}CTRL+C를 눌러 종료합니다.${NC}"
echo -e "${YELLOW}빈 입력 시 Enter를 누르면 이전 텍스트를 재전송합니다.${NC}"
echo ""

# 첫 번째 쿼리: 명령행에서 지정한 텍스트로 전송
send_query "$TEXT"

# 이후 반복: 사용자 입력을 받아 전송
while true; do
  echo -e "${BLUE}--------------------------------------------------${NC}"
  read -r -p "입력 (Enter=재전송, CTRL+C=종료): " USER_INPUT
  if [ -n "$USER_INPUT" ]; then
    TEXT="$USER_INPUT"
  fi
  send_query "$TEXT"
done

