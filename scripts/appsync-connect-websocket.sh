#!/bin/bash

set -e

# 색상 정의
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

show_help() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Positional Arguments:"
    echo "  SESSION_ID                        Session ID (default: session-1234)"
    echo ""
    echo "Options:"
    echo "  --prefix PREFIX                   Set resource prefix to uniquely identify CloudFormation stack (default: \"\" empty string)"
    echo
    echo ""
    echo "Example:"
    echo "  $0 --prefix myproject"
    echo ""
}

# 기본값 설정
SESSION_ID="test-session-$(date +%s)"
PREFIX=""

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
        --help)
            show_help
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            show_help
            exit 1
            ;;
    esac
done

# Set prefix as the prefix argument, if not set then default to empty string
prefix=$PREFIX

# AWS 설정
AWS_REGION="${AWS_REGION:-ap-northeast-2}"
STACK_NAME="${PREFIX}${STACK_NAME:-AxOnMasteryStack}"

echo -e "${YELLOW}Getting configuration from CloudFormation...${NC}"

# CloudFormation에서 정보 가져오기
GRAPHQL_API_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`ChatbotApiGraphqlApiId`].OutputValue' --output text)
COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' --output text)
COGNITO_APP_CLIENT_ID=$(aws cognito-idp list-user-pool-clients --user-pool-id $COGNITO_USER_POOL_ID --region $AWS_REGION --query 'UserPoolClients[0].ClientId' --output text)

# GraphQL 엔드포인트
GRAPHQL_ENDPOINT=$(aws appsync get-graphql-api --api-id $GRAPHQL_API_ID --region $AWS_REGION --query 'graphqlApi.uris.GRAPHQL' --output text)
REALTIME_ENDPOINT=$(echo "$GRAPHQL_ENDPOINT" | sed 's/https:\/\//wss:\/\//g' | sed 's/appsync-api/appsync-realtime-api/g')
REALTIME_HOST=$(echo "$REALTIME_ENDPOINT" | sed 's/wss:\/\///g' | sed 's/\/graphql//g')

echo -e "${GREEN}✅ Configuration loaded${NC}"
echo "GraphQL endpoint: $GRAPHQL_ENDPOINT"
echo "Realtime endpoint: $REALTIME_ENDPOINT"
echo "Realtime host: $REALTIME_HOST"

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

# JWT 토큰 획득
echo -e "${YELLOW}Getting JWT token...${NC}"
JWT_TOKEN=$(aws cognito-idp initiate-auth \
  --region $AWS_REGION \
  --auth-flow USER_PASSWORD_AUTH \
  --client-id $COGNITO_APP_CLIENT_ID \
  --auth-parameters USERNAME=$USERNAME,PASSWORD=$PASSWORD \
  --query 'AuthenticationResult.IdToken' \
  --output text)

if [ "$JWT_TOKEN" == "None" ] || [ -z "$JWT_TOKEN" ]; then
    echo -e "${RED}❌ Failed to get JWT token${NC}"
    exit 1
fi

echo -e "${GREEN}✅ JWT token obtained${NC}"

# API Host 추출 (realtime 접속 시 헤더에 사용)
API_HOST=$(echo "$GRAPHQL_ENDPOINT" | sed 's/https:\/\///g' | sed 's/\/graphql//g')
echo -e "${GREEN}API Host: $API_HOST${NC}"

# Subscribe 페이로드 구성
SUBSCRIBE_PAYLOAD=$(cat <<EOFPAYLOAD
{ "id": "1", "type": "start", "payload": { "data": "{\"query\": \"subscription ReceiveMessages(\$sessionId: String) { receiveMessages(sessionId: \$sessionId) { data sessionId userId __typename } }\", \"variables\": {\"sessionId\": \"$SESSION_ID\"}}", "extensions": { "authorization": { "Authorization": "$JWT_TOKEN", "host": "$API_HOST" } } } }
EOFPAYLOAD
)

echo ""
echo -e "${YELLOW}===========================================${NC}"
echo -e "${YELLOW}WebSocket Connection Instructions${NC}"
echo -e "${YELLOW}===========================================${NC}"
echo ""
echo -e "${GREEN}Step 1: Connecting to WebSocket...${NC}"
echo ""
echo -e "Once connected, you will see 'Connected (press CTRL+C to quit)'"
echo ""
echo -e "${GREEN}Step 2: Connection initialization payload will be sent automatically${NC}"
echo -e "Payload: ${YELLOW}{ \"type\": \"connection_init\" }${NC}"
echo -e "Expected response: ${GREEN}{\"type\":\"connection_ack\"}${NC}"
echo ""
echo -e "${GREEN}Step 3: Subscribe payload will be sent automatically${NC}"
echo -e "Payload: ${YELLOW}"
echo "$SUBSCRIBE_PAYLOAD"
echo -e "${NC}"
echo -e "Expected response: ${GREEN}{\"type\":\"start_ack\",\"id\":\"1\"}${NC}"
echo ""
echo -e "${GREEN}Step 4: Wait for messages${NC}"
echo -e "You should now receive messages when they are sent to session: ${YELLOW}$SESSION_ID${NC}"
echo ""
echo -e "${YELLOW}===========================================${NC}"
echo -e "${YELLOW}Connecting to WebSocket using realtime endpoint ${REALTIME_ENDPOINT} ...${NC}"
echo -e "${YELLOW}API_HOST ${API_HOST} ...${NC}"
echo -e "${YELLOW}Press CTRL+C to quit${NC}"
echo -e "${YELLOW}===========================================${NC}"
echo ""

# wscat으로 WebSocket 연결 (Unicode 디코딩을 위해 python3로 파이프)
# connection_init 및 subscribe 페이로드를 자동 전송 후, cat으로 stdin을 계속 전달
{ sleep 1; echo '{ "type": "connection_init" }'; sleep 2; echo "$SUBSCRIBE_PAYLOAD"; cat; } \
  | wscat -c "$REALTIME_ENDPOINT" \
  -s "graphql-ws" \
  -H "host: $API_HOST" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  | python3 -c "
import sys, json

def decode_deep(obj):
    if isinstance(obj, str):
        try:
            return decode_deep(json.loads(obj))
        except (json.JSONDecodeError, TypeError):
            return obj
    elif isinstance(obj, dict):
        return {k: decode_deep(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [decode_deep(v) for v in obj]
    return obj

for line in sys.stdin:
    line = line.rstrip()
    # wscat은 파이프 시 '< ' 접두사를 생략할 수 있음
    prefix = ''
    raw = line
    if line.startswith('< '):
        prefix = '< '
        raw = line[2:]
    try:
        obj = decode_deep(json.loads(raw))
        print(prefix + json.dumps(obj, ensure_ascii=False))
    except (json.JSONDecodeError, TypeError):
        print(line)
" 2>&1
