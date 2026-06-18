# 워크스페이스를 `REST API`로 생성하기

## 개요

`create-opensearch-workspace.sh` 스크립트는 AWS AppSync GraphQL API를 통해 OpenSearch 워크스페이스를 생성하는 자동화 도구입니다. 이 문서는 스크립트의 인증 프로세스와 REST API 호출 과정을 설명합니다.

## 주요 프로세스

### 1. AWS 리소스 정보 수집

스크립트는 먼저 CloudFormation 스택에서 필요한 AWS 리소스 정보를 가져옵니다:

```bash
AWS_REGION="ap-northeast-2"
STACK_NAME="AxOnMasteryStack"

# CloudFormation 스택에서 GraphQL API ID 가져오기
GRAPHQL_API_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`ChatbotApiGraphqlApiId`].OutputValue' --output text)

# Cognito User Pool ID 가져오기
COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $AWS_REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' --output text)

# Cognito App Client ID 가져오기
COGNITO_APP_CLIENT_ID=$(aws cognito-idp list-user-pool-clients --user-pool-id $COGNITO_USER_POOL_ID --region $AWS_REGION --query 'UserPoolClients[0].ClientId' --output text)
```

### 2. 인증 프로세스

#### 2.1 사용자 인증 정보 입력

사용자는 다음 두 가지 방법으로 인증 정보를 제공할 수 있습니다:

1. **환경 변수 사용**:
   ```bash
   export COGNITO_USERNAME=your_username
   export COGNITO_PASSWORD=your_password
   ```

2. **대화형 입력**: 환경 변수가 설정되지 않은 경우 스크립트가 프롬프트로 요청합니다.

#### 2.2 JWT 토큰 획득

AWS Cognito의 `USER_PASSWORD_AUTH` 플로우를 사용하여 JWT ID 토큰을 획득합니다:

```bash
AUTH_RESPONSE=$(aws cognito-idp initiate-auth \
  --region $AWS_REGION \
  --auth-flow USER_PASSWORD_AUTH \
  --client-id $COGNITO_APP_CLIENT_ID \
  --auth-parameters USERNAME=$USERNAME,PASSWORD=$PASSWORD \
  --query 'AuthenticationResult.IdToken' \
  --output text)
```

**주요 포인트**:
- `initiate-auth` 명령으로 Cognito 인증 시작
- `USER_PASSWORD_AUTH` 플로우 사용 (사용자명/비밀번호 기반)
- 응답에서 `IdToken` 추출 → 이 토큰이 GraphQL API 인증에 사용됨

### 3. GraphQL API 엔드포인트 조회

AppSync GraphQL API의 엔드포인트 URL을 가져옵니다:

```bash
GRAPHQL_ENDPOINT_URI=$(aws appsync get-graphql-api \
  --api-id $GRAPHQL_API_ID \
  --region $AWS_REGION \
  --query 'graphqlApi.uris.GRAPHQL' \
  --output text)
```

### 4. REST API 호출 (GraphQL Mutation)

#### 4.1 요청 구조

`curl` 명령을 사용하여 GraphQL API에 POST 요청을 보냅니다:

호출 예시:

```bash
# 호출 예시
./scripts/create-opensearch-workspace.sh --workspace-name "My-Workspace-기본로더"
```

```bash
RESPONSE=$(curl -X POST \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $AUTH_RESPONSE" \
  -d @- \
  $GRAPHQL_ENDPOINT_URI << EOF
{
  "query": "mutation CreateOpenSearchWorkspace(\$input: CreateWorkspaceOpenSearchInput!) { createOpenSearchWorkspace(input: \$input) { id name engine status embeddingsModelProvider embeddingsModelName languages useCustomLoaders extractMetadata chunkingStrategy advancedRag crossEncoderModelName hybridSearch createdAt updatedAt } }",
  "variables": {
    "input": {
      "name": "$WORKSPACE_NAME",
      "kind": "opensearch",
      "embeddingsModelProvider": "$EMBEDDING_MODEL_PROVIDER",
      "embeddingsModelName": "$EMBEDDING_MODEL_FULL_NAME",
      "languages": $LANGUAGES_JSON,
      "useCustomLoaders": $USE_CUSTOM_LOADERS,
      "extractMetadata": $EXTRACT_METADATA,
      "chunkingStrategy": "recursive",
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
      "parsingStrategy": "default",
      "parsingStrategyParameters": [],
      "advancedRag": false,
      $CROSS_ENCODER_CONFIG
      "hybridSearch": true
    }
  }
}
EOF
)
```

**핵심 요소**:

1. **HTTP 헤더**:
   - `Content-Type: application/json` → JSON 데이터 전송
   - `Authorization: Bearer $AUTH_RESPONSE` → JWT 토큰으로 인증

2. **요청 본문**:
   - `query`: GraphQL mutation 정의
   - `variables`: mutation에 전달할 파라미터

#### 4.2 GraphQL Mutation 파라미터

워크스페이스 생성 시 전달되는 주요 파라미터:

| 파라미터 | 설명 | 기본값 |
|---------|------|--------|
| `name` | 워크스페이스 이름 | 자동 생성 (타임스탬프 포함) |
| `embeddingsModelProvider` | 임베딩 모델 제공자 | `bedrock` |
| `embeddingsModelName` | 임베딩 모델 전체 이름 | `amazon.titan-embed-text-v2:0` |
| `languages` | 지원 언어 배열 | `["korean", "english"]` |
| `useCustomLoaders` | 커스텀 로더 사용 여부 | `false` |
| `extractMetadata` | 메타데이터 추출 여부 | `false` |
| `chunkingStrategy` | 청킹 전략 | `recursive` |
| `chunkSize` | 청크 크기 | `1000` |
| `chunkOverlap` | 청크 오버랩 | `200` |
| `parsingStrategy` | 파싱 전략 | `default` |
| `advancedRag` | 고급 RAG 사용 여부 | `false` |
| `hybridSearch` | 하이브리드 검색 사용 여부 | `true` |
| `crossEncoderModelProvider` | 크로스 인코더 제공자 (선택) | - |
| `crossEncoderModelName` | 크로스 인코더 모델명 (선택) | - |

파라미터 페이로드 예시 (JSON):
```json
{
  "query": "mutation CreateOpenSearchWorkspace($input: CreateWorkspaceOpenSearchInput!) { createOpenSearchWorkspace(input: $input) { id name engine status embeddingsModelProvider embeddingsModelName languages useCustomLoaders extractMetadata chunkingStrategy advancedRag crossEncoderModelName hybridSearch createdAt updatedAt } }",
  "variables": {
    "input": {
      "name": "My-Workspace-기본로더",
      "kind": "opensearch",
      "embeddingsModelProvider": "bedrock",
      "embeddingsModelName": "amazon.titan-embed-text-v2:0",
      "languages": ["korean", "english"],
      "useCustomLoaders": false,
      "extractMetadata": false,
      "chunkingStrategy": "recursive",
      "chunkingStrategyParameters": [
        {
          "key": "chunk_size",
          "value": "1000"
        },
        {
          "key": "chunk_overlap",
          "value": "200"
        }
      ],
      "parsingStrategy": "default",
      "parsingStrategyParameters": [],
      "advancedRag": false,
      "hybridSearch": true
    }
  }
}
```

### 5. 응답 처리

#### 5.1 성공 응답

GraphQL API가 성공적으로 워크스페이스를 생성하면 다음과 같은 응답을 반환합니다:

```json
{
  "data": {
    "createOpenSearchWorkspace": {
      "id": "workspace-id-here",
      "name": "My-Workspace",
      "engine": "opensearch",
      "status": "READY",
      ...
    }
  }
}
```

스크립트는 `jq`를 사용하여 워크스페이스 ID를 추출합니다:

```bash
WORKSPACE_ID=$(echo "$RESPONSE" | jq -r '.data.createOpenSearchWorkspace.id // empty')
```

#### 5.2 에러 처리

에러 발생 시 응답에서 에러 메시지를 추출하여 표시합니다:

```bash
ERROR_MESSAGE=$(echo "$RESPONSE" | jq -r '.errors[0].message // empty')
```

## 사용 예시

### 기본 사용법

```bash
./scripts/create-opensearch-workspace.sh --workspace-name "My-Workspace"
```

### 고급 옵션 사용

```bash
./scripts/create-opensearch-workspace.sh \
  --workspace-name "DAY4과제-한글" \
  --embedding-model-provider "bedrock" \
  --embedding-model-short-name "cohere.multilingual-v3" \
  --languages "korean,english" \
  --use-custom-loaders \
  --chunk-size 200 \
  --chunk-overlap 20 \
  --use-cross-encoder
```

## 인증 플로우 다이어그램

```
┌─────────────┐
│   스크립트   │
└──────┬──────┘
       │
       ├─① CloudFormation에서 리소스 정보 조회
       │   (GRAPHQL_API_ID, COGNITO_USER_POOL_ID, etc.)
       │
       ├─② 사용자 인증 정보 입력
       │   (USERNAME, PASSWORD)
       │
       ├─③ Cognito initiate-auth 호출
       │   → JWT IdToken 획득
       │
       ├─④ AppSync GraphQL 엔드포인트 조회
       │
       ├─⑤ GraphQL API 호출
       │   Header: Authorization: Bearer <JWT_TOKEN>
       │   Body: mutation + variables
       │
       └─⑥ 응답 처리
           └─ Workspace ID 추출 및 표시
```

## 필요한 권한

스크립트를 실행하는 AWS 사용자/역할은 다음 권한이 필요합니다:

1. **CloudFormation**: `DescribeStacks` - 스택 정보 조회
2. **Cognito**: `InitiateAuth` - 사용자 인증
3. **Cognito**: `ListUserPoolClients` - 클라이언트 ID 조회
4. **AppSync**: `GetGraphqlApi` - API 엔드포인트 조회

## 트러블슈팅

### JWT 토큰 획득 실패

- Cognito User Pool에 사용자가 존재하는지 확인
- 비밀번호가 올바른지 확인
- App Client에서 `USER_PASSWORD_AUTH` 플로우가 활성화되어 있는지 확인

### GraphQL API 호출 실패

- JWT 토큰이 유효한지 확인
- AppSync API에서 Cognito User Pool이 올바르게 구성되어 있는지 확인
- 네트워크 연결 상태 확인

### 응답에서 Workspace ID 추출 실패

- `jq`가 설치되어 있는지 확인: `brew install jq` (macOS)
- GraphQL 응답에 에러가 있는지 확인

