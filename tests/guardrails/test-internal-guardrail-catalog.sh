#!/bin/bash

################################################################################
# test-internal-guardrail-catalog.sh
#
# 본 애플리케이션의 자체(internal) 가드레일 카탈로그 GraphQL API를 호출하여
# 정책/전략 메타데이터를 조회합니다. AppSync → REST 핸들러 → 가드레일 Lambda
# 체인을 E2E로 검증합니다.
#
# 사용법:
#   ./tests/guardrails/test-internal-guardrail-catalog.sh [OPTIONS]
#
# 옵션:
#   --strategies                      정책 대신 전략 목록을 조회 (기본값: 정책)
#   --discover-only                   CFN 출력값만 조회하고 인증/요청은 생략
#   --locale LOCALE                   API 호출 시 무시되지만 위치 표시용 (서버 측은 ko 고정)
#   --raw                             jq 후처리 없이 원본 JSON을 출력
#   --help                            도움말 표시
#
# 환경 변수:
#   AWS_REGION                        AWS 리전 (기본값: ap-northeast-2)
#   STACK_NAME                        CloudFormation 스택 이름 (기본값: AxOnMasteryStack)
#   COGNITO_USERNAME                  Cognito 사용자명 (설정 시 입력 프롬프트 스킵)
#   COGNITO_PASSWORD                  Cognito 비밀번호 (설정 시 입력 프롬프트 스킵)
#
# 예시:
#   ./tests/guardrails/test-internal-guardrail-catalog.sh --discover-only
#   COGNITO_USERNAME=admin@example.com COGNITO_PASSWORD=... \
#     ./tests/guardrails/test-internal-guardrail-catalog.sh
#   ./tests/guardrails/test-internal-guardrail-catalog.sh --strategies
#
# 사전 조건:
#   - 사용자가 cognito groups 중 하나(admin / workspace_manager / developer)에 속해 있어야 함
################################################################################

set -e

# 색상 코드 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

show_help() {
    sed -n '3,33p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
}

# 옵션 기본값
QUERY_TARGET="policies"   # policies | strategies
DISCOVER_ONLY="false"
RAW_OUTPUT="false"

while [[ $# -gt 0 ]]; do
    case $1 in
        --strategies)
            QUERY_TARGET="strategies"
            shift
            ;;
        --discover-only)
            DISCOVER_ONLY="true"
            shift
            ;;
        --locale)
            # 현재 서버 측 리졸버는 args를 무시하고 ko 고정으로 응답하지만, CLI 호환성을 위해 인자만 받습니다.
            shift 2
            ;;
        --raw)
            RAW_OUTPUT="true"
            shift
            ;;
        --help|-h)
            show_help
            ;;
        *)
            echo -e "${RED}❌ 알 수 없는 옵션: $1${NC}"
            echo "도움말: $0 --help"
            exit 1
            ;;
    esac
done

# AWS 설정
AWS_REGION="${AWS_REGION:-ap-northeast-2}"
STACK_NAME="${STACK_NAME:-AxOnMasteryStack}"

echo -e "${YELLOW}CloudFormation에서 스택 출력값을 조회 중...${NC}"
GRAPHQL_API_ID=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" --region "$AWS_REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`ChatbotApiGraphqlApiId`].OutputValue' \
    --output text)
COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" --region "$AWS_REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' \
    --output text)

if [ -z "$GRAPHQL_API_ID" ] || [ "$GRAPHQL_API_ID" == "None" ] \
   || [ -z "$COGNITO_USER_POOL_ID" ] || [ "$COGNITO_USER_POOL_ID" == "None" ]; then
    echo -e "${RED}❌ CFN 출력값 조회 실패. 스택 '$STACK_NAME' (region=$AWS_REGION) 가 존재하는지 확인하세요.${NC}"
    exit 1
fi

COGNITO_APP_CLIENT_ID=$(aws cognito-idp list-user-pool-clients \
    --user-pool-id "$COGNITO_USER_POOL_ID" --region "$AWS_REGION" \
    --query 'UserPoolClients[0].ClientId' --output text)

APPSYNC_ENDPOINT=$(aws appsync get-graphql-api \
    --api-id "$GRAPHQL_API_ID" --region "$AWS_REGION" \
    --query 'graphqlApi.uris.GRAPHQL' --output text)

echo -e "${GREEN}✅ 조회 완료${NC}"
echo "- AWS_REGION:           $AWS_REGION"
echo "- STACK_NAME:           $STACK_NAME"
echo "- GRAPHQL_API_ID:       $GRAPHQL_API_ID"
echo "- APPSYNC_ENDPOINT:     $APPSYNC_ENDPOINT"
echo "- COGNITO_USER_POOL_ID: $COGNITO_USER_POOL_ID"
echo "- COGNITO_APP_CLIENT_ID:$COGNITO_APP_CLIENT_ID"
echo ""

if [ "$DISCOVER_ONLY" == "true" ]; then
    echo -e "${BLUE}--discover-only 지정. 종료합니다.${NC}"
    exit 0
fi

# 사용자 자격 증명 — 환경 변수에서 읽거나 프롬프트
USERNAME="${COGNITO_USERNAME}"
PASSWORD="${COGNITO_PASSWORD}"

if [ -z "$USERNAME" ]; then
    read -p "Cognito Username: " USERNAME
fi

if [ -z "$PASSWORD" ]; then
    read -s -p "Cognito Password: " PASSWORD
    echo
fi

if [ -z "$USERNAME" ] || [ -z "$PASSWORD" ]; then
    echo -e "${RED}❌ Username/Password가 필요합니다. 환경 변수로 설정 가능합니다:${NC}"
    echo "    export COGNITO_USERNAME=..."
    echo "    export COGNITO_PASSWORD=..."
    exit 1
fi

# Cognito에서 ID 토큰 획득
echo -e "${YELLOW}Cognito에서 ID 토큰 획득 중...${NC}"
COGNITO_ID_TOKEN=$(aws cognito-idp initiate-auth \
    --region "$AWS_REGION" \
    --auth-flow USER_PASSWORD_AUTH \
    --client-id "$COGNITO_APP_CLIENT_ID" \
    --auth-parameters "USERNAME=$USERNAME,PASSWORD=$PASSWORD" \
    --query 'AuthenticationResult.IdToken' --output text)

if [ "$COGNITO_ID_TOKEN" == "None" ] || [ -z "$COGNITO_ID_TOKEN" ]; then
    echo -e "${RED}❌ ID 토큰 획득 실패. 자격 증명을 확인하세요.${NC}"
    exit 1
fi
echo -e "${GREEN}✅ ID 토큰 획득${NC}"

# 쿼리 선택
if [ "$QUERY_TARGET" == "strategies" ]; then
    GRAPHQL_QUERY='query ListInternalGuardrailStrategies {
  listInternalGuardrailStrategies {
    name
    display_name
    description
    priority
  }
}'
    QUERY_LABEL="listInternalGuardrailStrategies"
else
    GRAPHQL_QUERY='query ListInternalGuardrailPolicies {
  listInternalGuardrailPolicies {
    name
    display_name
    short_description
    sources
    uses_llm_as_a_judge
    judge_llm_name
  }
}'
    QUERY_LABEL="listInternalGuardrailPolicies"
fi

GRAPHQL_PAYLOAD=$(jq -n --arg query "$GRAPHQL_QUERY" '{query: $query}')

echo ""
echo -e "${BLUE}🚀 GraphQL 요청 전송: $QUERY_LABEL${NC}"
echo "    POST $APPSYNC_ENDPOINT"
echo ""

RESPONSE=$(curl -sS -X POST "$APPSYNC_ENDPOINT" \
    -H "Content-Type: application/json" \
    -H "Authorization: $COGNITO_ID_TOKEN" \
    -d "$GRAPHQL_PAYLOAD")

# 결과 출력
if [ "$RAW_OUTPUT" == "true" ]; then
    echo "$RESPONSE"
    exit 0
fi

# jq로 응답 정리. errors 필드가 있으면 빨간색으로 강조하고 비-0 종료.
if echo "$RESPONSE" | jq -e '.errors' >/dev/null 2>&1; then
    echo -e "${RED}❌ GraphQL 오류:${NC}"
    echo "$RESPONSE" | jq '.errors'

    # Lambda 실행 타임아웃은 가드레일 Lambda의 콜드 스타트(Presidio + spaCy 모델 로딩)로 발생할 수 있습니다.
    # 첫 호출에서 1분 이상 걸릴 수 있으며, 후속 호출은 빠르게 응답합니다.
    if echo "$RESPONSE" | jq -e '.errors[] | select(.errorType == "Lambda:ExecutionTimeoutException")' >/dev/null 2>&1; then
        echo ""
        echo -e "${YELLOW}💡 Lambda:ExecutionTimeoutException은 가드레일 Lambda의 콜드 스타트로 발생할 수 있습니다.${NC}"
        echo -e "${YELLOW}   (Presidio + spaCy en_core_web_lg ~400MB 모델 로딩에 시간이 소요됩니다.)${NC}"
        echo -e "${YELLOW}   1~2분 후 다시 시도하면 응답이 정상적으로 반환됩니다.${NC}"
    fi
    exit 1
fi

echo -e "${GREEN}✅ 응답 수신${NC}"
echo "$RESPONSE" | jq ".data.${QUERY_LABEL}"
