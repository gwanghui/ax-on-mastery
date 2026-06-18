#!/bin/bash

set -e

# 색상 코드 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

show_help() {
    echo "사용법: $0 [옵션]"
    echo ""
    echo "옵션:"
    echo "  --prefix PREFIX                   CloudFormation 스택을 식별하기 위한 리소스 접두사 설정 (기본값: \"\" 빈 문자열)"
    echo "  --input-file INPUT_FILE           환경 변수를 저장할 파일 경로 설정 (기본값: .env)"
    echo "  --help                            이 도움말 메시지 표시"
    echo ""
    echo "예제:"
    echo "  $0 --prefix myproject --input-file .env"
    echo "  $0 --input-file .env.production"
    echo ""
}

# 기본값 설정
PREFIX=""
INPUT_FILE=".env"

# 명령행 인수 파싱
while [[ $# -gt 0 ]]; do
    case $1 in
        --prefix)
            PREFIX="$2"
            shift 2
            ;;
        --input-file)
            INPUT_FILE="$2"
            shift 2
            ;;
        --help)
            show_help
            exit 0
            ;;
        *)
            echo -e "${RED}알 수 없는 옵션: $1${NC}"
            show_help
            exit 1
            ;;
    esac
done

# Set prefix as the prefix argument, if not set then default to empty string
prefix=$PREFIX

# Set input file as the input argument, if not set then default to ".env"
input_file=$INPUT_FILE

# AWS CloudFormation 스택에서 값들을 읽어오기
STACK_NAME="${prefix}AxOnMasteryStack"
REGION="ap-northeast-2"

echo -e "${BLUE}==========================================${NC}"
echo -e "${YELLOW}CloudFormation 스택에서 환경 변수 가져오는 중...${NC}"
echo -e "${BLUE}스택: ${GREEN}$STACK_NAME${NC}"
echo -e "${BLUE}리전: ${GREEN}$REGION${NC}"
echo -e "${BLUE}출력: ${GREEN}$input_file${NC}"
echo -e "${BLUE}==========================================${NC}"
echo ""

# CloudFormation 스택에서 값들을 읽어와서 환경 변수로 설정
echo -e "${YELLOW}[1/13]${NC} User Pool ID 가져오는 중..."
export AUTHENTICATION_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' --output text)

echo -e "${YELLOW}[2/13]${NC} User Pool Web Client ID 가져오는 중..."
export AUTHENTICATION_USER_POOL_WEB_CLIENT_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolWebClientId`].OutputValue' --output text)

echo -e "${YELLOW}[3/13]${NC} Config Parameter Name 가져오는 중..."
export CONFIG_PARAMETER_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`SharedConfigParameterName`].OutputValue' --output text)

echo -e "${YELLOW}[4/13]${NC} Workspaces Table Name 가져오는 중..."
export WORKSPACES_TABLE_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`WorkspacesTableName`].OutputValue' --output text)

echo -e "${YELLOW}[5/13]${NC} Documents Table Name 가져오는 중..."
export DOCUMENTS_TABLE_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`DocumentsTableName`].OutputValue' --output text)

export DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME=by_compound_key_idx
export DOCUMENTS_BY_STATUS_INDEX=by_status_idx

echo -e "${YELLOW}[6/13]${NC} Sessions Table Name 가져오는 중..."
export SESSIONS_TABLE_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`SessionsTableName`].OutputValue' --output text)

echo -e "${YELLOW}[7/13]${NC} API Keys Secrets ARN 가져오는 중..."
export API_KEYS_SECRETS_ARN=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`ApiKeySecretsArn`].OutputValue' --output text)

echo -e "${YELLOW}[8/13]${NC} SageMaker RAG Models Endpoint 가져오는 중..."
export SAGEMAKER_RAG_MODELS_ENDPOINT=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`SageMakerRagModelsEndpoint`].OutputValue' --output text)

echo -e "${YELLOW}[9/13]${NC} Upload Bucket Name 가져오는 중..."
export UPLOAD_BUCKET_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`DataImportUploadBucketName`].OutputValue' --output text)

echo -e "${YELLOW}[10/13]${NC} Processing Bucket Name 가져오는 중..."
export PROCESSING_BUCKET_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`DataImportProcessingBucketName`].OutputValue' --output text)

echo -e "${YELLOW}[11/13]${NC} OpenSearch Collection Endpoint 가져오는 중..."
export OPEN_SEARCH_COLLECTION_ENDPOINT=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`OpenSearchCollectionEndpoint`].OutputValue' --output text)

echo -e "${YELLOW}[12/13]${NC} User Interface Domain Name 가져오는 중..."
export USER_INTERFACE_DOMAIN_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`UserInterfaceDomainName`].OutputValue' --output text)

echo -e "${YELLOW}[13/13]${NC} Chatbot API GraphQL API URL 가져오는 중..."
export CHATBOT_API_GRAPHQL_API_URL=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`ChatbotApiGraphqlAPIURL`].OutputValue' --output text)

echo ""
echo -e "${GREEN}✓ CloudFormation 스택에서 모든 환경 변수를 성공적으로 가져왔습니다.${NC}"
echo ""

# Update environment variables in the .env file idempotently
echo -e "${BLUE}==========================================${NC}"
echo -e "${YELLOW}.env 파일 업데이트 중...${NC}"
echo -e "${BLUE}==========================================${NC}"
echo ""

# Create a temporary file
temp_file=$(mktemp)

# Check if the markers exist in the file
if [ -f "${input_file}" ]; then
  if grep -q "# Environment variables appended by setenv.sh" "${input_file}"; then
    echo -e "${YELLOW}기존 환경 변수 섹션을 찾았습니다. 업데이트 중...${NC}"

    # Extract content before the marker and remove trailing blank lines
    sed '/# Environment variables appended by setenv.sh/,$d' "${input_file}" > "${temp_file}.tmp"

    # Remove trailing blank lines (portable: works on both macOS and Linux)
    awk '/^[[:space:]]*$/{blank++; next} {for(i=0;i<blank;i++) print ""; blank=0; print}' "${temp_file}.tmp" > "${temp_file}"

    # Add the new environment variables section
    {
      echo ""
      echo "# Environment variables appended by setenv.sh"
      echo "AUTHENTICATION_USER_POOL_ID=\"${AUTHENTICATION_USER_POOL_ID}\""
      echo "AUTHENTICATION_USER_POOL_WEB_CLIENT_ID=\"${AUTHENTICATION_USER_POOL_WEB_CLIENT_ID}\""
      echo "CONFIG_PARAMETER_NAME=\"${CONFIG_PARAMETER_NAME}\""
      echo "WORKSPACES_TABLE_NAME=\"${WORKSPACES_TABLE_NAME}\""
      echo "DOCUMENTS_TABLE_NAME=\"${DOCUMENTS_TABLE_NAME}\""
      echo "DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME=\"${DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME}\""
      echo "DOCUMENTS_BY_STATUS_INDEX=\"${DOCUMENTS_BY_STATUS_INDEX}\""
      echo "SESSIONS_TABLE_NAME=\"${SESSIONS_TABLE_NAME}\""
      echo "API_KEYS_SECRETS_ARN=\"${API_KEYS_SECRETS_ARN}\""
      echo "SAGEMAKER_RAG_MODELS_ENDPOINT=\"${SAGEMAKER_RAG_MODELS_ENDPOINT}\""
      echo "UPLOAD_BUCKET_NAME=\"${UPLOAD_BUCKET_NAME}\""
      echo "PROCESSING_BUCKET_NAME=\"${PROCESSING_BUCKET_NAME}\""
      echo "OPEN_SEARCH_COLLECTION_ENDPOINT=\"${OPEN_SEARCH_COLLECTION_ENDPOINT}\""
      echo "OPEN_SEARCH_REGION=\"${REGION}\""
      echo "WORKSPACES_TABLE_REGION=\"${REGION}\""
      echo "WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME=\"by_object_type_idx\""
      echo "USER_INTERFACE_DOMAIN_NAME=\"${USER_INTERFACE_DOMAIN_NAME}\""
      echo "CHATBOT_API_GRAPHQL_API_URL=\"${CHATBOT_API_GRAPHQL_API_URL}\""
      echo "# End of environment variables appended by setenv.sh"
    } >> "${temp_file}"

    # Extract content after the end marker (excluding the marker line itself)
    sed -n '/# End of environment variables appended by setenv.sh/,$p' "${input_file}" | tail -n +2 >> "${temp_file}"

    # Replace the original file with the temporary file
    mv "${temp_file}" "${input_file}"
    echo ""
    echo -e "${GREEN}✓ ${input_file} 파일이 성공적으로 업데이트되었습니다.${NC}"
  else
    # Markers don't exist, append the section
    echo -e "${YELLOW}환경 변수 섹션이 없습니다. 새로 추가 중...${NC}"
    {
      echo ""
      echo "# Environment variables appended by setenv.sh"
      echo "AUTHENTICATION_USER_POOL_ID=\"${AUTHENTICATION_USER_POOL_ID}\""
      echo "AUTHENTICATION_USER_POOL_WEB_CLIENT_ID=\"${AUTHENTICATION_USER_POOL_WEB_CLIENT_ID}\""
      echo "CONFIG_PARAMETER_NAME=\"${CONFIG_PARAMETER_NAME}\""
      echo "WORKSPACES_TABLE_NAME=\"${WORKSPACES_TABLE_NAME}\""
      echo "DOCUMENTS_TABLE_NAME=\"${DOCUMENTS_TABLE_NAME}\""
      echo "DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME=\"${DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME}\""
      echo "DOCUMENTS_BY_STATUS_INDEX=\"${DOCUMENTS_BY_STATUS_INDEX}\""
      echo "SESSIONS_TABLE_NAME=\"${SESSIONS_TABLE_NAME}\""
      echo "API_KEYS_SECRETS_ARN=\"${API_KEYS_SECRETS_ARN}\""
      echo "SAGEMAKER_RAG_MODELS_ENDPOINT=\"${SAGEMAKER_RAG_MODELS_ENDPOINT}\""
      echo "UPLOAD_BUCKET_NAME=\"${UPLOAD_BUCKET_NAME}\""
      echo "PROCESSING_BUCKET_NAME=\"${PROCESSING_BUCKET_NAME}\""
      echo "OPEN_SEARCH_COLLECTION_ENDPOINT=\"${OPEN_SEARCH_COLLECTION_ENDPOINT}\""
      echo "OPEN_SEARCH_REGION=\"${REGION}\""
      echo "WORKSPACES_TABLE_REGION=\"${REGION}\""
      echo "WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME=\"by_object_type_idx\""
      echo "USER_INTERFACE_DOMAIN_NAME=\"${USER_INTERFACE_DOMAIN_NAME}\""
      echo "CHATBOT_API_GRAPHQL_API_URL=\"${CHATBOT_API_GRAPHQL_API_URL}\""
      echo "# End of environment variables appended by setenv.sh"
      echo ""
    } >> "${input_file}"
    rm -f "${temp_file}"
    echo ""
    echo -e "${GREEN}✓ ${input_file} 파일에 환경 변수가 성공적으로 추가되었습니다.${NC}"
  fi
else
  # File doesn't exist, create it with the section
  echo -e "${YELLOW}${input_file} 파일이 없습니다. 새로 생성 중...${NC}"
  {
    echo "# Environment variables appended by setenv.sh"
    echo "AUTHENTICATION_USER_POOL_ID=\"${AUTHENTICATION_USER_POOL_ID}\""
    echo "AUTHENTICATION_USER_POOL_WEB_CLIENT_ID=\"${AUTHENTICATION_USER_POOL_WEB_CLIENT_ID}\""
    echo "CONFIG_PARAMETER_NAME=\"${CONFIG_PARAMETER_NAME}\""
    echo "WORKSPACES_TABLE_NAME=\"${WORKSPACES_TABLE_NAME}\""
    echo "DOCUMENTS_TABLE_NAME=\"${DOCUMENTS_TABLE_NAME}\""
    echo "DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME=\"${DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME}\""
    echo "DOCUMENTS_BY_STATUS_INDEX=\"${DOCUMENTS_BY_STATUS_INDEX}\""
    echo "SESSIONS_TABLE_NAME=\"${SESSIONS_TABLE_NAME}\""
    echo "API_KEYS_SECRETS_ARN=\"${API_KEYS_SECRETS_ARN}\""
    echo "SAGEMAKER_RAG_MODELS_ENDPOINT=\"${SAGEMAKER_RAG_MODELS_ENDPOINT}\""
    echo "UPLOAD_BUCKET_NAME=\"${UPLOAD_BUCKET_NAME}\""
    echo "PROCESSING_BUCKET_NAME=\"${PROCESSING_BUCKET_NAME}\""
    echo "OPEN_SEARCH_COLLECTION_ENDPOINT=\"${OPEN_SEARCH_COLLECTION_ENDPOINT}\""
    echo "OPEN_SEARCH_REGION=\"${REGION}\""
    echo "WORKSPACES_TABLE_REGION=\"${REGION}\""
    echo "WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME=\"by_object_type_idx\""
    echo "USER_INTERFACE_DOMAIN_NAME=\"${USER_INTERFACE_DOMAIN_NAME}\""
    echo "CHATBOT_API_GRAPHQL_API_URL=\"${CHATBOT_API_GRAPHQL_API_URL}\""
    echo "# End of environment variables appended by setenv.sh"
  } > "${input_file}"
  echo ""
  echo -e "${GREEN}✓ ${input_file} 파일이 성공적으로 생성되었습니다.${NC}"
fi

echo ""
echo -e "${BLUE}==========================================${NC}"
echo -e "${GREEN}모든 작업이 완료되었습니다!${NC}"
echo -e "${BLUE}==========================================${NC}"
