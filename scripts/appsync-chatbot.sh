#!/bin/bash

################################################################################
# appsync-chatbot.sh
#
# AppSync WebSocket 구독 + GraphQL sendQuery mutation을 통합한 대화형 챗봇 스크립트
#
# WebSocket으로 응답을 실시간 수신하면서, 대화형으로 쿼리를 전송합니다.
#
# 사용법:
#   ./scripts/appsync-chatbot.sh [SESSION_ID] [OPTIONS]
#
# 옵션:
#   --prefix PREFIX                   CloudFormation 스택 접두사 (기본값: "")
#   --text TEXT                       첫 번째 메시지 텍스트 (기본값: 없음, 대화형 입력)
#   --model-name NAME                 모델 이름 (기본값: us.anthropic.claude-sonnet-4-5-20250929-v1:0)
#   --provider PROVIDER               모델 제공자 (기본값: bedrock)
#   --workspace-id ID                 워크스페이스 ID (선택사항)
#   --max-tokens NUM                  최대 토큰 수 (기본값: 2000)
#   --temperature NUM                 Temperature (기본값: 0.7)
#   --top-p NUM                       Top-P (기본값: 0.9)
#   --streaming BOOL                  스트리밍 (기본값: true)
#   --use-semantic-search BOOL        시맨틱 검색 (기본값: false)
#   --refresh-config                  캐시를 무시하고 AWS에서 설정을 다시 가져옴
#   --help                            도움말 표시
#
# 환경 변수:
#   AWS_REGION                        AWS 리전 (기본값: ap-northeast-2)
#   STACK_NAME                        CloudFormation 스택 이름 (기본값: AxOnMasteryStack)
#   COGNITO_USERNAME                  Cognito 사용자명 (설정 시 입력 프롬프트 스킵)
#   COGNITO_PASSWORD                  Cognito 비밀번호 (설정 시 입력 프롬프트 스킵)
#
# 필수 도구:
#   wscat, jq, python3, curl, aws cli
#
# 예시:
#   ./scripts/appsync-chatbot.sh
#   ./scripts/appsync-chatbot.sh my-session --text "안녕하세요"
#   ./scripts/appsync-chatbot.sh --prefix myproject --model-name "us.anthropic.claude-3-7-sonnet-20250219-v1:0"
################################################################################
#
# 구현: Shell(AWS 인증) + Node.js(WebSocket/쿼리/대화 처리)
# Shell에서 AWS 인증을 처리한 후, Node.js 스크립트(appsync-chatbot.js)를
# exec로 호출합니다. Node.js 단일 이벤트 루프에서 WebSocket 수신 + HTTP 전송 +
# 대화형 입력을 모두 처리합니다.
#
################################################################################

set -e

# 색상 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
DIM='\033[2m'
NC='\033[0m'

show_help() {
    echo "Usage: $0 [SESSION_ID] [OPTIONS]"
    echo ""
    echo "Positional Arguments:"
    echo "  SESSION_ID                        Session ID (default: auto-generated)"
    echo ""
    echo "Options:"
    echo "  --prefix PREFIX                   CloudFormation stack prefix (default: \"\")"
    echo "  --text TEXT                       Initial text message to send"
    echo "  --model-name NAME                 Model name (default: us.anthropic.claude-sonnet-4-5-20250929-v1:0)"
    echo "  --provider PROVIDER               Model provider (default: bedrock)"
    echo "  --workspace-id ID                 Workspace ID (optional)"
    echo "  --max-tokens NUM                  Max tokens (default: 2000)"
    echo "  --temperature NUM                 Temperature (default: 0.7)"
    echo "  --top-p NUM                       Top-P (default: 0.9)"
    echo "  --streaming BOOL                  Enable streaming (default: true)"
    echo "  --use-semantic-search BOOL        Use semantic search (default: false)"
    echo "  --context-document-limit NUM      Context document limit (default: 3)"
    echo "  --refresh-config                  Force refresh config from AWS (ignore cache)"
    echo "  --help                            Show this help message"
    echo ""
    echo "Environment Variables:"
    echo "  AWS_REGION                        AWS region (default: ap-northeast-2)"
    echo "  STACK_NAME                        CloudFormation stack name (default: AxOnMasteryStack)"
    echo "  COGNITO_USERNAME                  Cognito username (skip prompt if set)"
    echo "  COGNITO_PASSWORD                  Cognito password (skip prompt if set)"
    echo ""
    echo "Examples:"
    echo "  $0"
    echo "  $0 my-session --text \"안녕하세요\""
    echo "  $0 --prefix myproject --model-name \"us.anthropic.claude-3-7-sonnet-20250219-v1:0\""
}

# 기본값 설정
PREFIX=""
TEXT=""
SESSION_ID="session-$(date +%s)"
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
CONTEXT_DOCUMENT_LIMIT="3"

# 첫 번째 인수가 옵션이 아니면 SESSION_ID로 사용
if [[ $# -gt 0 && ! "$1" =~ ^-- ]]; then
    SESSION_ID="$1"
    shift
fi

# 명령행 인수 파싱
while [[ $# -gt 0 ]]; do
    case $1 in
        --prefix)          PREFIX="$2"; shift 2 ;;
        --text)            TEXT="$2"; shift 2 ;;
        --model-name)      MODEL_NAME="$2"; shift 2 ;;
        --provider)        PROVIDER="$2"; shift 2 ;;
        --workspace-id)    WORKSPACE_ID="$2"; shift 2 ;;
        --max-tokens)      MAX_TOKENS="$2"; shift 2 ;;
        --temperature)     TEMPERATURE="$2"; shift 2 ;;
        --top-p)           TOP_P="$2"; shift 2 ;;
        --streaming)       STREAMING="$2"; shift 2 ;;
        --use-semantic-search) USE_SEMANTIC_SEARCH="$2"; shift 2 ;;
        --context-document-limit) CONTEXT_DOCUMENT_LIMIT="$2"; shift 2 ;;
        --refresh-config)  REFRESH_CONFIG="true"; shift ;;
        --help)            show_help; exit 0 ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            show_help
            exit 1
            ;;
    esac
done

# 필수 도구 확인
for cmd in wscat jq python3 curl aws; do
    if ! command -v $cmd &> /dev/null; then
        echo -e "${RED}Error: '$cmd' is required but not found.${NC}"
        exit 1
    fi
done

# AWS 설정
AWS_REGION="${AWS_REGION:-ap-northeast-2}"
STACK_NAME="${PREFIX}${STACK_NAME:-AxOnMasteryStack}"

# 캐시 파일 경로 (스크립트와 같은 디렉토리에 저장)
SCRIPT_DIR_FOR_CACHE="$(cd "$(dirname "$0")" && pwd)"
CONFIG_CACHE_FILE="${SCRIPT_DIR_FOR_CACHE}/.appsync-chatbot-config.cache"

# --refresh-config 옵션 확인 (인수 파싱 전에 이미 제거되었으므로 환경변수로 처리)
REFRESH_CONFIG="${REFRESH_CONFIG:-false}"

load_config_from_cache() {
    if [ -f "$CONFIG_CACHE_FILE" ] && [ "$REFRESH_CONFIG" != "true" ]; then
        # 캐시 파일에서 스택 이름이 현재와 일치하는지 확인
        CACHED_STACK_NAME=$(grep '^STACK_NAME=' "$CONFIG_CACHE_FILE" | cut -d'=' -f2-)
        CACHED_REGION=$(grep '^AWS_REGION=' "$CONFIG_CACHE_FILE" | cut -d'=' -f2-)
        if [ "$CACHED_STACK_NAME" = "$STACK_NAME" ] && [ "$CACHED_REGION" = "$AWS_REGION" ]; then
            echo -e "${GREEN}Loading configuration from cache (${CONFIG_CACHE_FILE})${NC}"
            echo -e "${DIM}  Use REFRESH_CONFIG=true to force refresh from AWS${NC}"
            source "$CONFIG_CACHE_FILE"
            return 0
        else
            echo -e "${YELLOW}Cache invalidated (stack name or region changed)${NC}"
            return 1
        fi
    fi
    return 1
}

fetch_and_cache_config() {
    echo -e "${YELLOW}Getting configuration from CloudFormation...${NC}"

    # CloudFormation에서 정보 가져오기
    GRAPHQL_API_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`ChatbotApiGraphqlApiId`].OutputValue' --output text)
    COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' --output text)
    COGNITO_APP_CLIENT_ID=$(aws cognito-idp list-user-pool-clients --user-pool-id $COGNITO_USER_POOL_ID --region $AWS_REGION --query 'UserPoolClients[0].ClientId' --output text)

    if [ -z "$GRAPHQL_API_ID" ] || [ -z "$COGNITO_USER_POOL_ID" ] || [ -z "$COGNITO_APP_CLIENT_ID" ]; then
        echo -e "${RED}Error: Failed to retrieve configuration from CloudFormation stack '$STACK_NAME'.${NC}"
        exit 1
    fi

    # GraphQL / Realtime 엔드포인트
    GRAPHQL_ENDPOINT=$(aws appsync get-graphql-api --api-id $GRAPHQL_API_ID --region $AWS_REGION --query 'graphqlApi.uris.GRAPHQL' --output text)
    REALTIME_ENDPOINT=$(echo "$GRAPHQL_ENDPOINT" | sed 's/https:\/\//wss:\/\//g' | sed 's/appsync-api/appsync-realtime-api/g')
    API_HOST=$(echo "$GRAPHQL_ENDPOINT" | sed 's/https:\/\///g' | sed 's/\/graphql//g')

    # 캐시 파일에 저장
    cat > "$CONFIG_CACHE_FILE" <<CACHE_EOF
# Auto-generated by appsync-chatbot.sh - DO NOT EDIT
# Generated at: $(date -u '+%Y-%m-%dT%H:%M:%SZ')
STACK_NAME=$STACK_NAME
AWS_REGION=$AWS_REGION
GRAPHQL_API_ID=$GRAPHQL_API_ID
COGNITO_USER_POOL_ID=$COGNITO_USER_POOL_ID
COGNITO_APP_CLIENT_ID=$COGNITO_APP_CLIENT_ID
GRAPHQL_ENDPOINT=$GRAPHQL_ENDPOINT
REALTIME_ENDPOINT=$REALTIME_ENDPOINT
API_HOST=$API_HOST
CACHE_EOF
    echo -e "${GREEN}Configuration cached to ${CONFIG_CACHE_FILE}${NC}"
}

# 캐시에서 로드 시도, 실패 시 AWS에서 가져와 캐시
if ! load_config_from_cache; then
    fetch_and_cache_config
fi

echo -e "${GREEN}Configuration loaded${NC}"
echo -e "  GraphQL endpoint : $GRAPHQL_ENDPOINT"
echo -e "  Realtime endpoint: $REALTIME_ENDPOINT"
echo ""

# 인증
USERNAME="${COGNITO_USERNAME}"
PASSWORD="${COGNITO_PASSWORD}"

if [ -z "$USERNAME" ]; then
    read -p "Cognito Username: " USERNAME
fi
if [ -z "$PASSWORD" ]; then
    read -s -p "Password: " PASSWORD
    echo
fi

if [ -z "$USERNAME" ] || [ -z "$PASSWORD" ]; then
    echo -e "${RED}Error: Username and password are required.${NC}"
    exit 1
fi

echo -e "${YELLOW}Getting JWT token...${NC}"
JWT_TOKEN=$(aws cognito-idp initiate-auth \
  --region $AWS_REGION \
  --auth-flow USER_PASSWORD_AUTH \
  --client-id $COGNITO_APP_CLIENT_ID \
  --auth-parameters USERNAME=$USERNAME,PASSWORD=$PASSWORD \
  --query 'AuthenticationResult.IdToken' \
  --output text)

if [ "$JWT_TOKEN" == "None" ] || [ -z "$JWT_TOKEN" ]; then
    echo -e "${RED}Failed to get JWT token. Check your credentials.${NC}"
    exit 1
fi

echo -e "${GREEN}JWT token obtained${NC}"
echo ""

# ============================================================
# Node.js 챗봇 실행
# ============================================================
# 환경변수로 설정을 전달하고 Node.js 스크립트를 exec로 실행합니다.
# Node.js는 단일 이벤트 루프에서 WebSocket 수신 + HTTP 전송 + 대화형 입력을
# 모두 처리하므로 Shell의 백그라운드/PTY/버퍼링 문제가 없습니다.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

export CHATBOT_REALTIME_ENDPOINT="$REALTIME_ENDPOINT"
export CHATBOT_API_HOST="$API_HOST"
export CHATBOT_JWT_TOKEN="$JWT_TOKEN"
export CHATBOT_GRAPHQL_ENDPOINT="$GRAPHQL_ENDPOINT"
export CHATBOT_SESSION_ID="$SESSION_ID"
export CHATBOT_MODEL_NAME="$MODEL_NAME"
export CHATBOT_PROVIDER="$PROVIDER"
export CHATBOT_MODEL_INTERFACE="$MODEL_INTERFACE"
export CHATBOT_WORKSPACE_ID="$WORKSPACE_ID"
export CHATBOT_STREAMING="$STREAMING"
export CHATBOT_MAX_TOKENS="$MAX_TOKENS"
export CHATBOT_TEMPERATURE="$TEMPERATURE"
export CHATBOT_TOP_P="$TOP_P"
export CHATBOT_USE_SEMANTIC_SEARCH="$USE_SEMANTIC_SEARCH"
export CHATBOT_APPLY_GUARDRAILS="$APPLY_GUARDRAILS"
export CHATBOT_CONTEXT_DOCUMENT_LIMIT="$CONTEXT_DOCUMENT_LIMIT"
export CHATBOT_INITIAL_TEXT="$TEXT"

exec node "$SCRIPT_DIR/appsync-chatbot.js"
