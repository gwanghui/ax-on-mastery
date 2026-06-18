#!/bin/bash

AWS_REGION="ap-northeast-2"
# TODO: CloudFormation에서 얻어오기
APPSYNC_APP_ID="g5fs37jypfgutpv4o3c636h53a"
COGNITO_USER_POOL_ID="ap-northeast-2_SXAeHKiMI"
COGNITO_APP_CLIENT_ID=$(aws cognito-idp list-user-pool-clients --user-pool-id ap-northeast-2_SXAeHKiMI --region $AWS_REGION --query 'UserPoolClients[0].ClientId' --output text)

AWS_REGION="ap-northeast-2"
STACK_NAME="AxOnMasteryStack"
GRAPHQL_API_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`ChatbotApiGraphqlApiId`].OutputValue' --output text)
COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' --output text)
COGNITO_APP_CLIENT_ID=$(aws cognito-idp list-user-pool-clients --user-pool-id $COGNITO_USER_POOL_ID --region $AWS_REGION --query 'UserPoolClients[0].ClientId' --output text)


# 워크스페이스 ID 설정
if [ -n "$1" ]; then
    WORKSPACE_ID="$1"
    echo "Using provided workspace ID: $WORKSPACE_ID"
else
    echo "❌ Error: Workspace ID is required as the first parameter"
    echo "Usage: $0 <workspace_id>"
    exit 1
fi

# 필수 변수 확인
if [[ -z "$AWS_REGION" || -z "$GRAPHQL_API_ID" || -z "$COGNITO_USER_POOL_ID" || -z "$COGNITO_APP_CLIENT_ID" ]]; then
    echo "❌ Error: One or more required environment variables are not set:"
    echo "- AWS_REGION: ${AWS_REGION:-'(not set)'}"
    echo "- GRAPHQL_API_ID: ${GRAPHQL_API_ID:-'(not set)'}"
    echo "- COGNITO_USER_POOL_ID: ${COGNITO_USER_POOL_ID:-'(not set)'}"
    echo "- COGNITO_APP_CLIENT_ID: ${COGNITO_APP_CLIENT_ID:-'(not set)'}"
		echo "🙋🏻‍♀️ Possibly limited or no access permissions to AWS environment."
    exit 1
fi

echo "✅ All required variables are set"
echo "📕 Using the following information:"
echo "- AWS_REGION=$AWS_REGION"
echo "- GRAPHQL_API_ID=$GRAPHQL_API_ID"
echo "- COGNITO_USER_POOL_ID=$COGNITO_USER_POOL_ID"
echo "- COGNITO_APP_CLIENT_ID=$COGNITO_APP_CLIENT_ID"
echo "- WORKSPACE_ID=$WORKSPACE_ID"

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
AUTH_RESPONSE=$(aws cognito-idp initiate-auth \
  --region $AWS_REGION \
  --auth-flow USER_PASSWORD_AUTH \
  --client-id $COGNITO_APP_CLIENT_ID \
  --auth-parameters USERNAME=$USERNAME,PASSWORD=$PASSWORD \
  --query 'AuthenticationResult.IdToken' \
  --output text)

if [ "$AUTH_RESPONSE" == "None" ] || [ -z "$AUTH_RESPONSE" ]; then
  echo "Failed to get JWT token. Please check your credentials."
  exit 1
fi

echo "JWT token obtained successfully: ${AUTH_RESPONSE}"

# AWS AppSync GraphQL URL 얻어오기
GRAPHQL_ENDPOINT_URI=$(aws appsync get-graphql-api --api-id $GRAPHQL_API_ID --region $AWS_REGION --query 'graphqlApi.uris.GRAPHQL' --output text)
echo "Using AWS AppSync GraphQL URL: $GRAPHQL_ENDPOINT_URI"

# Confirm
read -p "$(echo -e ${YELLOW})Proceed with deleting? (Y/n): $(echo -e ${NC})" PROCEED
PROCEED=${PROCEED:-Y}

if [[ ! "$PROCEED" =~ ^[Yy]$ ]]; then
    echo "Deleting workspace cancelled."
    exit 0
fi

# 삭제 확인
echo "⚠️  WARNING: This will permanently delete the workspace: $WORKSPACE_ID"
read -p "Are you sure you want to delete this workspace? (yes/no): " CONFIRM

if [ "$CONFIRM" != "yes" ]; then
    echo "Operation cancelled."
    exit 0
fi

# JWT 토큰을 사용하여 GraphQL API 호출
echo "Calling GraphQL API to delete workspace..."
RESPONSE=$(curl -s -X POST \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $AUTH_RESPONSE" \
  -d "{\"query\": \"mutation DeleteWorkspace(\$workspaceId: String!) { deleteWorkspace(workspaceId: \$workspaceId) }\",\"variables\": {\"workspaceId\": \"$WORKSPACE_ID\"}}" \
  $APPSYNC_ENDPOINT_URI)

echo "Response:"
echo $RESPONSE | jq '.' 2>/dev/null || echo $RESPONSE

# 응답 확인
HAS_ERRORS=$(echo $RESPONSE | jq -r '.errors // empty' 2>/dev/null)
HAS_DATA=$(echo $RESPONSE | jq -r '.data // empty' 2>/dev/null)

if [ -n "$HAS_ERRORS" ]; then
    echo "❌ Error occurred while deleting workspace:"
    echo $RESPONSE | jq '.errors' 2>/dev/null || echo $RESPONSE
    exit 1
elif [ -n "$HAS_DATA" ]; then
    echo "✅ Workspace deletion initiated successfully!"
    echo "Note: The deletion process may take some time to complete."
else
    echo "⚠️  Unexpected response format"
    echo $RESPONSE
    exit 1
fi
