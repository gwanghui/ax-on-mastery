#!/bin/bash

# 호출 예시
#./scripts/create-opensearch-workspace.sh --workspace-name "My-Workspace-기본로더"

AWS_REGION="ap-northeast-2"
STACK_NAME="AxOnMasteryStack"
GRAPHQL_API_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`ChatbotApiGraphqlApiId`].OutputValue' --output text)
COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' --output text)
COGNITO_APP_CLIENT_ID=$(aws cognito-idp list-user-pool-clients --user-pool-id $COGNITO_USER_POOL_ID --region $AWS_REGION --query 'UserPoolClients[0].ClientId' --output text)

# 위의 변수들이 유효한지 검증
if [ -z "$GRAPHQL_API_ID" ] || [ -z "$COGNITO_USER_POOL_ID" ] || [ -z "$COGNITO_APP_CLIENT_ID" ]; then
    echo "❌ Error: Failed to retrieve necessary configuration from CloudFormation stack."
    echo "Please ensure that the stack '$STACK_NAME' exists in region '$AWS_REGION' and has the required outputs."
    exit 1
fi

# 출력
echo "Using AWS_REGION: $AWS_REGION"
echo "Using STACK_NAME: $STACK_NAME"
echo "Using GRAPHQL_API_ID: $GRAPHQL_API_ID"
echo "Using COGNITO_USER_POOL_ID: $COGNITO_USER_POOL_ID"
echo "Using COGNITO_APP_CLIENT_ID: $COGNITO_APP_CLIENT_ID"

### 기본값 설정
# 적재 설정
WORKSPACE_NAME=""
PARSING_STRATEGY="default"
CHUNKING_STRATEGY="recursive"
EXTRACT_METADATA="false"
LANGUAGES="korean,english"
CHUNK_SIZE=""
CHUNK_OVERLAP=""
EMBEDDING_MODEL_PROVIDER="bedrock"
EMBEDDING_MODEL_SHORT_NAME="amazon.titan"

# 검색 설정
USE_CROSS_ENCODER="false"

# 자동화 설정
AUTO_APPROVE="false"

# 도움말 함수
show_help() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --workspace-name NAME                 Set workspace name (default: auto-generated)"
    echo "  --embedding-model-provider PROVIDER   Set embedding model provider (default: bedrock)"
    echo "  --embedding-model-short-name NAME     Set embedding model short name (default: amazon.titan)"
    echo "                                        Supported:"
    echo "                                          - amazon.titan"
    echo "                                          - cohere.multilingual-v3"
    echo "                                          - cohere.v4 (Cohere Embed v4 US)"
    echo "                                          - cohere.v4.global (Cohere Embed v4 Global)"
    echo "                                        Or use full name: us.cohere.embed-v4:0, etc."
    echo "  --languages LANG_LIST                 Comma-separated list of languages (default: korean,english)"
    echo "  --parsing-strategy STRATEGY           Set parsing strategy (default: default)"
    echo "                                        Supported: default, custom_pdf, ragx"
    echo "  --chunking-strategy STRATEGY          Set chunking strategy (default: recursive)"
    echo "                                        Note: Ignored when parsing-strategy is ragx"
    echo "  --extract-metadata                    Enable metadata extraction (default: false)"
    echo "  --chunk-size SIZE                     Set chunk size for text processing"
    echo "                                        Default: 1000 (standard), 4000 (ragx)"
    echo "  --chunk-overlap SIZE                  Set chunk overlap size"
    echo "                                        Default: 200 (standard), 300 (ragx)"
    echo "  --use-cross-encoder                   Enable cross encoder model (default: false)"
    echo "  --yes, -y                             Auto-approve workspace creation (useful for automation)"
    echo "  --help                                Show this help message"
    echo ""
    echo "Examples:"
    echo "  # Basic workspace with default settings"
    echo "  $0 --workspace-name \"My-Workspace\""
    echo ""
    echo "  # With Cohere Embed v4"
    echo "  $0 --workspace-name \"Cohere-v4-Workspace\" --embedding-model-short-name cohere.v4"
    echo ""
    echo "  # With cross encoder"
    echo "  $0 --workspace-name \"My-Workspace\" --use-cross-encoder"
    echo ""
    echo "  # Custom parsing with metadata extraction"
    echo "  $0 --workspace-name \"My-Workspace\" --parsing-strategy custom_pdf --extract-metadata"
    echo ""
    echo "  # Multiple languages"
    echo "  $0 --languages \"korean,english,japanese\""
    echo ""
    echo "  # RAG-X with auto-approve"
    echo "  $0 --workspace-name \"RAG-X-Workspace\" --parsing-strategy ragx --yes"
    echo ""
    echo "  # Custom chunk settings"
    echo "  $0 --workspace-name \"Custom-Workspace\" --parsing-strategy custom_pdf --chunk-size 200 --chunk-overlap 20 -y"
}

# 명령행 인수 파싱
while [[ $# -gt 0 ]]; do
    case $1 in
        --workspace-name)
            WORKSPACE_NAME="$2"
            shift 2
            ;;
        --embedding-model-provider)
            EMBEDDING_MODEL_PROVIDER="$2"
            shift 2
            ;;
        --embedding-model-short-name)
            EMBEDDING_MODEL_SHORT_NAME="$2"
            shift 2
            ;;
        --languages)
            LANGUAGES="$2"
            shift 2
            ;;
        --parsing-strategy)
            PARSING_STRATEGY="$2"
            shift 2
            ;;
        --chunking-strategy)
            CHUNKING_STRATEGY="$2"
            shift 2
            ;;
        --extract-metadata)
            EXTRACT_METADATA="true"
            shift
            ;;
        --chunk-size)
            CHUNK_SIZE="$2"
            shift 2
            ;;
        --chunk-overlap)
            CHUNK_OVERLAP="$2"
            shift 2
            ;;
        --use-cross-encoder)
            USE_CROSS_ENCODER="true"
            shift
            ;;
        --yes|-y)
            AUTO_APPROVE="true"
            shift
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

# parsing-strategy가 "ragx"일 때의 특별 처리
if [ "$PARSING_STRATEGY" = "ragx" ]; then
    # chunk-size가 지정되지 않았으면 4000으로 설정
    if [ -z "$CHUNK_SIZE" ]; then
        CHUNK_SIZE="4000"
    fi
    # chunk-overlap이 지정되지 않았으면 300으로 설정
    if [ -z "$CHUNK_OVERLAP" ]; then
        CHUNK_OVERLAP="300"
    fi
    # chunking-strategy는 ragx로 강제 설정 (입력값 무시)
    CHUNKING_STRATEGY="ragx"
else
    # parsing-strategy가 ragx가 아닐 때는 기본값 설정
    if [ -z "$CHUNK_SIZE" ]; then
        CHUNK_SIZE="1000"
    fi
    if [ -z "$CHUNK_OVERLAP" ]; then
        CHUNK_OVERLAP="200"
    fi
fi

# embedding model의 short name을 full name으로 변환하는 함수
get_embedding_model_full_name() {
    local short_name="$1"

    case "$short_name" in
        "amazon.titan")
            echo "amazon.titan-embed-text-v2:0"
            ;;
        "cohere.multilingual-v3")
            echo "cohere.embed-multilingual-v3"
            ;;
        "cohere.v4" | "cohere.embed-v4")
            # Cohere Embed v4 with US Inference Profile
            echo "us.cohere.embed-v4:0"
            ;;
        "cohere.v4.global" | "global.cohere.embed-v4")
            # Cohere Embed v4 with Global Inference Profile
            echo "global.cohere.embed-v4:0"
            ;;
        # If input already looks like a full model name or inference profile, return as-is
        amazon.titan-* | cohere.embed-* | us.* | global.* | eu.* | ap.*)
            echo "$short_name"
            ;;
        *)
            echo "❌ Error: Unsupported embedding model short name: $short_name"
            echo "Supported models:"
            echo "  - amazon.titan (Amazon Titan v2)"
            echo "  - cohere.multilingual-v3 (Cohere Multilingual v3)"
            echo "  - cohere.v4 or cohere.embed-v4 (Cohere Embed v4 US)"
            echo "  - cohere.v4.global or global.cohere.embed-v4 (Cohere Embed v4 Global)"
            echo "Or use full model name/inference profile directly:"
            echo "  - amazon.titan-embed-text-v2:0"
            echo "  - cohere.embed-multilingual-v3"
            echo "  - us.cohere.embed-v4:0"
            echo "  - global.cohere.embed-v4:0"
            exit 1
            ;;
    esac
}

# 언어 배열을 JSON 형식으로 변환하는 함수
convert_languages_to_json() {
    local lang_string="$1"
    local json_array="["

    # 콤마로 분리하여 배열로 변환
    IFS=',' read -ra LANG_ARRAY <<< "$lang_string"

    for i in "${!LANG_ARRAY[@]}"; do
        if [ $i -gt 0 ]; then
            json_array+=", "
        fi
        json_array+="\"${LANG_ARRAY[$i]}\""
    done

    json_array+="]"
    echo "$json_array"
}

# Cross encoder 설정을 조건부로 추가하는 함수
get_cross_encoder_config() {
    if [ "$USE_CROSS_ENCODER" = "true" ]; then
        echo '"crossEncoderModelProvider": "sagemaker", "crossEncoderModelName": "Dongjin-kr/ko-reranker",'
    fi
}

# 워크스페이스 이름이 설정되지 않은 경우 자동 생성
if [ -z "$WORKSPACE_NAME" ]; then
    WORKSPACE_NAME="My-Workspace-$(date +%Y%m%d-%H%M%S)"
    echo "Using generated workspace name: $WORKSPACE_NAME"
else
    echo "Using provided workspace name: $WORKSPACE_NAME"
fi

# Embedding model full name 생성
EMBEDDING_MODEL_FULL_NAME=$(get_embedding_model_full_name "$EMBEDDING_MODEL_SHORT_NAME")
# JSON 형식 언어 배열
LANGUAGES_JSON=$(convert_languages_to_json "$LANGUAGES")

echo "Using embedding model provider: $EMBEDDING_MODEL_PROVIDER"
echo "Using embedding model: $EMBEDDING_MODEL_FULL_NAME"
echo "Using languages: $LANGUAGES_JSON"
echo "Using parsing strategy: $PARSING_STRATEGY"
echo "Using chunking strategy: $CHUNKING_STRATEGY"
echo "Using metadata extraction: ${EXTRACT_METADATA}"
echo "Using chunk size: $CHUNK_SIZE"
echo "Using chunk overlap: $CHUNK_OVERLAP"
echo "Using cross encoder: $USE_CROSS_ENCODER"
CROSS_ENCODER_CONFIG=$(get_cross_encoder_config)
echo "Cross encoder config: $CROSS_ENCODER_CONFIG"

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

echo "JWT token obtained successfully: ${AUTH_RESPONSE:0:10}..."

# AWS AppSync GraphQL URL 얻어오기
GRAPHQL_ENDPOINT_URI=$(aws appsync get-graphql-api --api-id $GRAPHQL_API_ID --region $AWS_REGION --query 'graphqlApi.uris.GRAPHQL' --output text)
echo "Using AWS AppSync GraphQL URL: $GRAPHQL_ENDPOINT_URI"


# Confirm (skip in automation environments)
# Check if running in CI environment or non-interactive terminal or auto-approve flag is set
if [ "$AUTO_APPROVE" = "true" ] || [ -n "$CI" ] || [ ! -t 0 ]; then
    echo "Auto-approving workspace creation (automation mode detected)"
else
    read -p "$(echo -e ${YELLOW})Proceed with creating? (Y/n): $(echo -e ${NC})" PROCEED
    PROCEED=${PROCEED:-Y}

    if [[ ! "$PROCEED" =~ ^[Yy]$ ]]; then
        echo "Creating workspace cancelled."
        exit 0
    fi
fi

echo ""
echo -e "${GREEN}Creating a workspace with RESTful call to GraphQL endpoint...${NC}"
echo ""

# JWT 토큰을 사용하여 GraphQL API 호출
# (참고) useCustomLoaders는 false로 고정 -> Backward compatibility 유지 목적
echo "Calling GraphQL API..."
RESPONSE=$(curl -X POST \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $AUTH_RESPONSE" \
  -d @- \
  $GRAPHQL_ENDPOINT_URI << EOF
{
  "query": "mutation CreateOpenSearchWorkspace(\$input: CreateWorkspaceOpenSearchInput!) { createOpenSearchWorkspace(input: \$input) { id name engine status embeddingsModelProvider embeddingsModelName languages useCustomLoaders parsingStrategy extractMetadata chunkingStrategy advancedRag crossEncoderModelName hybridSearch createdAt updatedAt } }",
  "variables": {
    "input": {
      "name": "$WORKSPACE_NAME",
      "kind": "opensearch",
      "embeddingsModelProvider": "$EMBEDDING_MODEL_PROVIDER",
      "embeddingsModelName": "$EMBEDDING_MODEL_FULL_NAME",
      "languages": $LANGUAGES_JSON,
      "useCustomLoaders": false,
      "parsingStrategy": "$PARSING_STRATEGY",
      "extractMetadata": $EXTRACT_METADATA,
      "chunkingStrategy": "$CHUNKING_STRATEGY",
      "chunkingStrategyParameters": [
        {
          "key": "chunk_size",
          "value": "$CHUNK_SIZE"
        },
        {
          "key": "chunk_overlap",
          "value": "$CHUNK_OVERLAP"
        }
      ],
      "parsingStrategyParameters": [],
      "advancedRag": false,
      $CROSS_ENCODER_CONFIG
      "hybridSearch": true
    }
  }
}
EOF
)

echo "Response: $RESPONSE"

# jq를 사용하여 JSON 응답에서 id 추출
WORKSPACE_ID=$(echo "$RESPONSE" | jq -r '.data.createOpenSearchWorkspace.id // empty')

if [ -n "$WORKSPACE_ID" ] && [ "$WORKSPACE_ID" != "null" ]; then
    echo "✅ Workspace created successfully!"
    echo -e "WORKSPACE_ID: \n$WORKSPACE_ID"
else
    echo "❌ Failed to extract workspace ID from response"
    # 에러 메시지가 있는지 확인
    ERROR_MESSAGE=$(echo "$RESPONSE" | jq -r '.errors[0].message // empty')
    if [ -n "$ERROR_MESSAGE" ]; then
        echo "Error message: $ERROR_MESSAGE"
    fi
    exit 1
fi
