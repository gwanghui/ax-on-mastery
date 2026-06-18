# Gateway Adapter 개선 사항 (TODO)

## 1. Boto3 기반으로 리팩토링 (우선순위: 중)

### 현재 구현의 한계
- HTTP requests 라이브러리로 직접 호출
- AWS 바이너리 이벤트 스트림 프로토콜을 수동으로 파싱
- Bifrost 공식 문서 예제와 다른 방식

### Boto3 방식의 장점
1. **Bifrost 공식 문서와 일치**: 모든 예제가 boto3 기반
2. **안정성**: AWS SDK가 바이너리 프로토콜 파싱 처리
3. **유지보수**: 표준 패턴 사용으로 코드 이해 용이

### 구현 방법

```python
import boto3

# Gateway client 초기화
client = boto3.client(
    'bedrock-runtime',
    endpoint_url=gateway_url + '/bedrock',
    aws_access_key_id='dummy',  # Bifrost API Key는 별도 헤더로
    aws_secret_access_key='dummy',
    region_name='us-east-1'
)

# Bifrost API Key 헤더 추가 필요 (boto3 request hook 사용)
# 참고: https://docs.getbifrost.ai/integrations/bedrock-sdk/overview

# 스트리밍 호출
response = client.converse_stream(
    modelId=model_id,
    messages=[{"role": "user", "content": [{"text": prompt}]}],
    inferenceConfig={"temperature": 0.7, "maxTokens": 1000}
)

# 응답 처리 (Bifrost 문서 예제와 동일)
for chunk in response["stream"]:
    if "contentBlockDelta" in chunk:
        text = chunk["contentBlockDelta"]["delta"]["text"]
        yield text
```

### 변경 필요 파일
- `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/gateway_client.py`
- `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/gateway_llm.py`
- `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/bedrock.py`

### 참고 문서
- Bifrost Bedrock 통합: https://docs.getbifrost.ai/integrations/bedrock-sdk/overview
- boto3 Bedrock Runtime: https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/bedrock-runtime.html

## 2. Final 청크 전달 문제 조사 (우선순위: 높)

### 증상
- 클라이언트 프론트엔드가 스트리밍 종료 신호를 받지 못함
- messageStop 이벤트는 로그에서 확인되나 프론트엔드로 전달 안 됨

### 조사 필요 사항
1. **다른 adapter와 비교 테스트**
   - Bedrock adapter의 스트리밍 종료 동작 확인
   - OpenAI adapter의 스트리밍 종료 동작 확인
   - Gateway adapter와 차이점 파악

2. **WebSocket 메시지 구조 확인**
   - `src/lambda/chatbot-api/` WebSocket 핸들러 코드 분석
   - LangChain callback handler의 final 메시지 전송 로직 확인
   - 프론트엔드가 기대하는 final 청크 형식 파악

3. **LangChain 스트리밍 동작 이해**
   - `conversation.stream()` generator가 종료될 때 자동으로 final 신호를 보내는지 확인
   - callback_handler를 통한 명시적 final 메시지 전송 필요 여부 확인

### 디버깅 방법
1. 다른 모델(bedrock.claude-3-sonnet)과 gateway 모델 동시 테스트
2. 브라우저 DevTools에서 WebSocket 메시지 비교
3. Lambda 로그에서 callback_handler 호출 추적

### 가능한 해결책
- `gateway_llm.py`에서 messageStop 감지 시 명시적 final 청크 생성
- callback_handler를 통한 스트림 종료 신호 전송
- 프론트엔드에서 연결 타임아웃으로 종료 감지 (임시 방편)

## 3. 성능 최적화 (우선순위: 낮)

### 로깅 레벨 조정
- 현재 각 라인마다 INFO 레벨 로그 생성
- 프로덕션에서는 DEBUG로 변경하여 로그 볼륨 감소

```python
# gateway_llm.py
logger.debug(f"Received line #{line_count}")  # INFO -> DEBUG
```

### 바이너리 파싱 효율화
- 현재: Latin-1 디코딩 후 JSON 찾기
- 개선: bytes에서 직접 JSON 범위 찾기 (디코딩 1회만)

## 4. 에러 처리 개선 (우선순위: 중)

### 현재 문제
- 바이너리 파싱 실패 시 조용히 None 반환
- 사용자에게 구체적인 오류 메시지 없음

### 개선 방안
- 연속 파싱 실패 시 경고 메시지 표시
- Bifrost Gateway 오류 응답 구조화하여 사용자 친화적 메시지 생성
- 재시도 로직 추가 (transient errors)

## 5. 테스트 추가 (우선순위: 중)

### Unit Tests
- `test_bedrock_provider.py`: 바이너리 이벤트 스트림 파싱 테스트
- `test_gateway_client.py`: HTTP 요청/응답 테스트

### Integration Tests
- Gateway adapter end-to-end 스트리밍 테스트
- 한글/특수문자 인코딩 테스트
- 에러 시나리오 테스트

## 우선순위 요약

1. **높음**: Final 청크 전달 문제 조사 및 해결
2. **중음**: Boto3 기반 리팩토링 검토 (장기적 안정성)
3. **중음**: 에러 처리 개선
4. **중음**: 테스트 추가
5. **낮음**: 성능 최적화
