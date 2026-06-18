# Chatbot API — CDK Infrastructure

AppSync GraphQL API + 실시간 메시징 백엔드. Cognito + IAM 이중 인증.

## Construct 구조

| 파일 | 역할 |
|------|------|
| `index.ts` | 메인 구성 — AppSync API, DynamoDB, S3, WAF, Lambda 리졸버 |
| `rest-api.ts` | GraphQL Query/Mutation Lambda 리졸버 (Python, 1024MB, 10분) |
| `appsync-ws.ts` | sendQuery + outgoing-message 실시간 리졸버 |
| `websocket-api.ts` | SNS 토픽 + SQS 큐 (KMS 암호화, DLQ 3회 재시도) |
| `chatbot-dynamodb-tables/` | Sessions 테이블 (GSI: byUserId), Corporation 테이블 |
| `application-dynamodb-tables/` | Applications 설정 테이블 |
| `chatbot-s3-buckets/` | Files (전송 가속), Feedback, Logs 버킷 |

## Symlinks

- `functions/` → `src/lambda/chatbot-api/functions/`
- `schema/` → `src/lambda/chatbot-api/schema/`

## 실시간 메시징 파이프라인

```
sendQuery mutation → SNS 토픽 (direction 필터)
  → 모델 처리 (비동기)
  → SNS 응답 (direction=out) → SQS → outgoing-message Lambda
  → AppSync publishResponse mutation → WebSocket 구독자
```

## AWS Services

AppSync, DynamoDB, S3, Lambda, SNS, SQS, Cognito, WAFv2 (100 req/IP/10분), X-Ray (선택)

## Key Patterns

- **WAF Rate Limiting**: IP 기반 100 req/10분 (설정 가능), VPC 내부 IP 허용 목록
- **프로비저닝된 동시성**: Lambda 별칭으로 콜드스타트 최적화
- **AppSync 인증**: Cognito (사용자) + IAM (서비스 간), 역할 기반 접근 (admin/workspace_manager/developer/user)
- **SNS 구독 필터**: `direction` 필드로 메시지 라우팅 분리
