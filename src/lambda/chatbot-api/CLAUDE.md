# Chatbot API — Lambda Handlers

GraphQL 리졸버 핸들러 + 실시간 메시지 처리.

## Directory Structure

```
functions/
├── api-handler/           — 메인 GraphQL 리졸버 (Python)
│   ├── index.py           — AppSyncResolver 라우팅
│   ├── routes/            — 도메인별 라우터 (20+개)
│   ├── common/            — validation.py (Pydantic), constant.py (역할, 정규식)
│   └── services/          — team_manager.py, agent_card_schema.py
├── resolvers/             — AppSync JS 리졸버
│   ├── send-query-lambda-resolver/  — sendQuery 뮤테이션 (Python)
│   └── outgoing-message-appsync/    — SQS 컨슈머 (Node.js/TS)
schema/
└── schema.graphql         — GraphQL 스키마 정의 (50+ Query, 40+ Mutation, 1 Subscription)
```

## Route 목록 (api-handler/routes/)

workspaces, documents, sessions, models, agents, applications, rag, embeddings, cross_encoders, semantic_search, kendra, bedrock_kb, roles, user_feedback, chunks, branding, health

## Key Patterns

- **Lambda Powertools**: `@tracer.capture_method`, `@logger.inject_lambda_context`, `AppSyncResolver`
- **Pydantic 검증**: `SAFE_STR_REGEX = r"^[\w\u0020-\u9fff-_.:/]*$"` (유니코드 지원)
- **역할 기반 접근**: `@permissions.approved_roles(ADMIN_ROLE, DEVELOPER_ROLE, ...)`
- **Router 패턴**: 각 route 모듈이 Router 인스턴스 → 메인 앱에 include

## 실시간 처리

- **send-query-resolver**: 요청 검증 → 앱 설정 로드 → SNS 발행 (2048MB)
- **outgoing-message**: SQS BatchProcessor → AppSync publishResponse (Node.js)
  - 비관리자는 메타데이터 필터링 (프롬프트, 문서 제거)
  - sequence_number로 메시지 정렬

## Environment Variables (주요)

- `CONFIG_PARAMETER_NAME`, `MODELS_PARAMETER_NAME` — SSM 파라미터
- `SESSIONS_TABLE_NAME`, `APPLICATIONS_TABLE_NAME` — DynamoDB
- `UPLOAD_BUCKET_NAME`, `CHATBOT_FILES_BUCKET_NAME`, `PROCESSING_BUCKET_NAME`
- `AURORA_DB_HOST/PORT/USER`, `OPEN_SEARCH_COLLECTION_ENDPOINT`
- 워크플로우 ARN: DELETE_WORKSPACE, FILE_IMPORT, WEBSITE_CRAWLING 등
- `COGNITO_USER_POOL_ID`, `BEDROCK_REGION`, `BEDROCK_AGENT_*`

## GraphQL 스키마 핵심

- **인증**: `@aws_cognito_user_pools` + `@aws_iam`, Introspection 비활성화
- **에이전트 상태**: DRAFT → CREATING → DEPLOYING → ACTIVE / FAILED
- **배포 타입**: direct_code, container
- **에이전트 마켓플레이스**: catalog, subscriptions, approval 워크플로우
