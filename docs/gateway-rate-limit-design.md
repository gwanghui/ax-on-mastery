# Gateway Rate Limit/Throttling 에러 처리 설계

## 1. 요구사항

### 1.1 핵심 요구사항
- Bifrost Gateway를 통한 호출에서 Rate Limit 또는 Throttling 발생 시
- 클라이언트에게 **"허용된 호출 횟수나 비용을 초과하였습니다."** 메시지 전달
- 다른 adapter는 영향 받지 않음 (Gateway adapter만 적용)

### 1.2 감지해야 할 케이스
1. **HTTP 429 (Too Many Requests)**: 표준 Rate Limit 상태 코드
2. **HTTP 503 (Service Unavailable)**: Throttling으로 인한 일시적 불가
3. **응답 바디의 에러 코드**:
   - `ThrottlingException`
   - `TooManyRequestsException`
   - `RateLimitExceeded`
   - `QuotaExceeded`

## 2. 현재 구조 분석

### 2.1 현재 에러 처리 흐름
```
gateway_client.py:_make_request_with_retry()
  ↓
response.status_code >= 400
  ↓
_handle_error_response()
  ↓
error_messages[429] = "요청이 너무 많습니다. 잠시 후 다시 시도해주세요."
  ↓
GatewayProviderError 발생
```

### 2.2 현재 재시도 로직
```python
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((requests.Timeout, requests.ConnectionError)),
    reraise=True
)
```
- 현재는 Timeout과 ConnectionError만 재시도
- **429는 재시도하지 않음 (올바른 동작)**

## 3. 설계 방안

### 3.1 새로운 Exception 클래스 추가

**파일**: `exceptions.py`

```python
class GatewayRateLimitError(GatewayError):
    """
    Rate Limit 또는 Throttling 에러.

    허용된 호출 횟수나 비용을 초과한 경우 발생.
    재시도하지 않고 즉시 클라이언트에게 전달.
    """

    def __init__(self, status_code: int, message: str, details: str = None):
        self.status_code = status_code
        self.details = details  # 원본 에러 상세 정보
        super().__init__(message)
```

**이유**:
- 일반 `GatewayProviderError`와 구분하여 특별 처리 가능
- 상위 레이어에서 Rate Limit 에러임을 명확히 인지
- 재시도 정책 분리 가능

### 3.2 Rate Limit 감지 로직

**파일**: `gateway_client.py`

```python
def _is_rate_limit_error(self, response: requests.Response) -> bool:
    """
    Rate Limit 또는 Throttling 에러 여부 판단.

    Args:
        response: HTTP 응답 객체

    Returns:
        Rate Limit 에러인 경우 True
    """
    # HTTP 상태 코드 체크
    if response.status_code in (429, 503):
        return True

    # 응답 바디에서 에러 타입 확인
    try:
        body = response.json()
        error_type = body.get("error", {}).get("type", "")
        error_code = body.get("error", {}).get("code", "")
        error_message = body.get("message", "").lower()

        # 알려진 Throttling/Rate Limit 에러 패턴
        throttling_patterns = [
            "throttlingexception",
            "toomanyrequestsexception",
            "ratelimitexceeded",
            "quotaexceeded",
            "rate limit",
            "throttle",
            "quota"
        ]

        for pattern in throttling_patterns:
            if pattern in error_type.lower() or \
               pattern in error_code.lower() or \
               pattern in error_message:
                return True

    except (ValueError, AttributeError):
        # JSON 파싱 실패 시 상태 코드만으로 판단
        pass

    return False
```

### 3.3 에러 처리 로직 개선

**파일**: `gateway_client.py:_handle_error_response()`

**변경 전**:
```python
def _handle_error_response(self, response: requests.Response):
    error_messages = {
        429: "요청이 너무 많습니다. 잠시 후 다시 시도해주세요.",
        ...
    }
    message = error_messages.get(status_code, ...)
    raise GatewayProviderError(...)
```

**변경 후**:
```python
def _handle_error_response(self, response: requests.Response):
    status_code = response.status_code

    # Rate Limit/Throttling 우선 체크
    if self._is_rate_limit_error(response):
        logger.warning(
            f"Gateway rate limit exceeded: {status_code} - {response.text}"
        )
        raise GatewayRateLimitError(
            status_code=status_code,
            message="허용된 호출 횟수나 비용을 초과하였습니다.",
            details=response.text
        )

    # 기존 에러 처리
    error_messages = {
        403: "이 모델에 대한 접근 권한이 없습니다.",
        404: "요청한 모델을 찾을 수 없습니다.",
        500: "모델 서비스에 일시적인 문제가 발생했습니다.",
    }

    message = error_messages.get(
        status_code,
        f"Gateway error: {response.text}"
    )
    logger.error(f"Gateway error: {status_code} - {response.text}")

    raise GatewayProviderError(
        status_code=status_code,
        message=message,
        provider="gateway"
    )
```

### 3.4 상위 레이어 에러 전파

**파일**: `adapter.py` (Gateway Adapter)

현재 구조상 `GatewayRateLimitError`는 자동으로 상위로 전파되어 최종적으로 클라이언트에게 전달됩니다:

```
gateway_client.invoke_bedrock_converse_stream()
  → GatewayRateLimitError 발생
  ↓
gateway_llm._stream()
  → 예외 그대로 전파
  ↓
adapter.handle()
  → LangChain callback handler로 전달
  ↓
WebSocket API
  → 클라이언트에게 에러 메시지 전송
```

**추가 작업 불필요**: 예외 메시지가 자동으로 클라이언트로 전달됨.

## 4. 구현 범위

### 4.1 수정할 파일

1. **`exceptions.py`**
   - `GatewayRateLimitError` 클래스 추가

2. **`gateway_client.py`**
   - `_is_rate_limit_error()` 메서드 추가
   - `_handle_error_response()` 로직 개선

### 4.2 수정하지 않을 부분

- ✅ **재시도 로직**: 현재 429는 재시도하지 않음 (의도한 동작)
- ✅ **상위 레이어**: 예외 전파 구조 그대로 유지
- ✅ **다른 adapter**: Gateway adapter만 영향

## 5. 테스트 시나리오

### 5.1 Rate Limit 에러 발생
```
입력: HTTP 429 응답
출력: "허용된 호출 횟수나 비용을 초과하였습니다."
동작: 재시도 없이 즉시 클라이언트에게 전달
```

### 5.2 Throttling Exception (응답 바디)
```
입력: HTTP 503 + body: {"error": {"type": "ThrottlingException"}}
출력: "허용된 호출 횟수나 비용을 초과하였습니다."
동작: 재시도 없이 즉시 클라이언트에게 전달
```

### 5.3 일반 에러 (영향 없음)
```
입력: HTTP 500 (Internal Server Error)
출력: "모델 서비스에 일시적인 문제가 발생했습니다."
동작: 기존과 동일
```

### 5.4 다른 Adapter (영향 없음)
```
Bedrock/OpenAI/SageMaker adapter: 변경 없음
Rate Limit 발생 시 기존 에러 처리 그대로 동작
```

## 6. 로깅 전략

### 6.1 Rate Limit 감지 시
```python
logger.warning(
    f"Gateway rate limit exceeded: "
    f"status_code={status_code}, "
    f"provider={provider}, "
    f"model={model_id}, "
    f"details={response.text}"
)
```

### 6.2 CloudWatch 메트릭 (선택사항)
- 향후 Rate Limit 발생 빈도 모니터링을 위해 메트릭 추가 가능
- 현재 구현에서는 로깅만 수행

## 7. 장점

1. **명확한 사용자 메시지**: 일반적인 "요청이 너무 많습니다" 대신 "허용된 호출 횟수나 비용을 초과" 명시
2. **재시도 방지**: Rate Limit은 재시도해도 실패하므로 불필요한 트래픽 방지
3. **격리된 변경**: Gateway adapter만 영향, 기존 코드 안정성 유지
4. **확장 가능**: 향후 다른 Provider의 Rate Limit 패턴 추가 용이
5. **디버깅 용이**: 전용 Exception으로 Rate Limit 에러 추적 간편

## 8. 제약사항

1. **응답 바디 형식 의존**: Bifrost Gateway의 에러 응답 형식에 따라 감지 로직 조정 필요
2. **HTTP 503 오용 가능성**: 503은 Throttling 외에도 사용되므로 응답 바디 확인 필수
3. **다국어 지원**: 현재는 한국어 메시지만 제공 (향후 i18n 고려)

## 9. 구현 순서

1. **Step 1**: `exceptions.py`에 `GatewayRateLimitError` 추가
2. **Step 2**: `gateway_client.py`에 `_is_rate_limit_error()` 메서드 추가
3. **Step 3**: `_handle_error_response()` 로직 개선
4. **Step 4**: 로깅 추가
5. **Step 5**: 커밋 및 테스트

## 10. 예상 결과

### Before (현재)
```
사용자 요청 → Gateway 429 → "요청이 너무 많습니다. 잠시 후 다시 시도해주세요."
```

### After (개선)
```
사용자 요청 → Gateway 429 → "허용된 호출 횟수나 비용을 초과하였습니다."
사용자 요청 → Gateway 503 (ThrottlingException) → "허용된 호출 횟수나 비용을 초과하였습니다."
```
