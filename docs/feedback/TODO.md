# Feedback (Thumb Up/Down) 기능 분석 및 TODO

## 전체 흐름

```
[프론트엔드 👍👎] → [GraphQL mutation] → [Lambda 핸들러] → [S3 저장] → ❌ 후속 처리 없음
```

## 구현된 부분

| 단계 | 파일 | 설명 |
|------|------|------|
| **UI** | `src/frontend/react-app/src/components/chatbot/chat-message-feedback-buttons.tsx` | 챗 메시지에 👍/👎 버튼 |
| **API 클라이언트** | `src/frontend/react-app/src/common/api-client/user-feedback-client.ts` | `addUserFeedback` GraphQL mutation 호출 |
| **GraphQL 스키마** | `src/lambda/chatbot-api/schema/schema.graphql` | `UserFeedbackInput` / `addUserFeedback` mutation 정의 |
| **Lambda 핸들러** | `src/lambda/chatbot-api/functions/api-handler/routes/user_feedback.py` | 입력 검증 후 SDK 호출 |
| **SDK/저장** | `src/lambda/python-sdk/python/genai_core/user_feedback.py` | S3에 JSON 파일로 저장 |
| **S3 버킷** | `lib/chatbot-api/chatbot-s3-buckets/index.ts` | `user-feedback-bucket-{accountId}` |

## S3 저장 형식

- **키 패턴**: `user_feedback/year=YYYY/month=MM/{feedbackId}.json`
- **스토리지 클래스**: STANDARD_IA (비용 최적화)
- **데이터 내용**: sessionId, userId, prompt, completion, model, feedback(thumbs_up/thumbs_down), createdAt

## 후속 처리: 없음

S3에 저장된 피드백 데이터를 소비하는 후속 프로세스가 전혀 구현되어 있지 않음.

확인 사항:
- S3 이벤트 알림(Event Notification) 미설정
- 피드백 데이터를 읽는 Lambda 트리거 없음
- Step Functions / EventBridge 워크플로우 없음
- Athena/Glue 분석 파이프라인 없음
- 피드백 대시보드/모니터링 없음
- 모델 파인튜닝 파이프라인 없음

## 결론

현재는 **"수집만 하고 활용하지 않는"** 상태. S3에 year/month 파티셔닝된 JSON이 쌓이고 있지만, 이를 분석하거나 활용하는 파이프라인이 없음.

## TODO: 활용 가능한 후속 작업

- [ ] **Athena 쿼리** - S3 데이터를 SQL로 직접 분석 (파티셔닝이 이미 되어있어 바로 적용 가능)
- [ ] **CloudWatch 대시보드** - 피드백 비율 모니터링
- [ ] **모델 평가** - 모델별 만족도 비교 분석
- [ ] **RLHF/파인튜닝** - SageMaker를 통한 모델 개선 파이프라인
