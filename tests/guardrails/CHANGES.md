# Lambda Handler 개선사항

## 주요 변경사항

### 1. guardrail_async_validate 함수 개선

**이전:**
```python
async def guardrail_async_validate(guardrail, text: str):
    validation_result = await guardrail.async_validate(text)
    return validation_result
```

**개선 후:**
```python
async def guardrail_async_validate(guardrail, text: str, *, context: Union[str, List[str]] = None, source: Literal['input', 'output'] = 'output', **kwargs):
    """
    가드레일 비동기 검증 함수
    
    Args:
        guardrail: 가드레일 인스턴스
        text: 검증할 텍스트
        context: RAG 컨텍스트 (문자열 또는 문자열 리스트)
        source: 검증 소스 ('input' 또는 'output')
        **kwargs: 추가 파라미터 (예: message={"user_message": "사용자 질의"})
    
    Returns:
        ValidationOutput: 검증 결과
    """
    validation_result = await guardrail.async_validate(text, context=context, source=source, **kwargs)
    return validation_result
```

**개선사항:**
- ✅ 완전한 시그너처 반영 (context, source, **kwargs)
- ✅ 타입 힌트 추가 (Union, List, Literal)
- ✅ 상세한 docstring 추가
- ✅ HallucinationPolicy의 모든 파라미터 지원

### 2. lambda_handler 함수 완전 재작성

**이전:**
- 단순한 테스트 코드 실행
- 반환값 없음
- 오류 처리 부족

**개선 후:**
```python
@logger.inject_lambda_context(log_event=True)
def lambda_handler(event, context: LambdaContext):
    """
    Lambda 핸들러 함수
    
    Event 구조:
    {
        "text": "검증할 텍스트",
        "context": "RAG 컨텍스트" 또는 ["컨텍스트1", "컨텍스트2"],
        "source": "input" 또는 "output" (기본값: "output"),
        "message": {"user_message": "사용자 질의"},
        "test_type": "hallucination" (선택적, 테스트 타입 지정)
    }
    """
```

**개선사항:**
- ✅ 구조화된 이벤트 처리
- ✅ 완전한 응답 구조 (statusCode, body)
- ✅ 포괄적인 오류 처리
- ✅ 로깅 개선 (AWS Lambda Powertools)
- ✅ 검증 결과 상세 정보 포함

### 3. 이벤트 구조 표준화

**지원하는 이벤트 형식:**

```json
{
  "text": "검증할 텍스트 (필수)",
  "context": "RAG 컨텍스트 또는 ['컨텍스트1', '컨텍스트2']",
  "source": "input 또는 output (기본값: output)",
  "message": {"user_message": "사용자 질의"},
  "test_type": "테스트 타입 (선택적)"
}
```

### 4. 응답 구조 표준화

**응답 형식:**

```json
{
  "statusCode": 200,
  "body": {
    "callId": "고유 호출 ID",
    "validationPassed": true/false,
    "rawLlmOutput": "원본 텍스트",
    "validatedOutput": "검증된 출력 (변경된 경우)",
    "error": "오류 메시지 (있는 경우)",
    "testType": "테스트 타입",
    "validationSummaries": [
      {
        "validatorName": "검증기 이름",
        "validatorStatus": "상태",
        "propertyPath": "속성 경로",
        "failureReason": "실패 이유"
      }
    ]
  }
}
```

### 5. HallucinationPolicy 완전 지원

**지원하는 파라미터:**
- ✅ `text`: 검증할 LLM 응답
- ✅ `context`: RAG 컨텍스트 (문자열 또는 리스트)
- ✅ `source`: 'input' 또는 'output'
- ✅ `**kwargs`: `message={"user_message": "사용자 질의"}` 등

**사용 예시:**
```python
# HallucinationPolicy 테스트
event = {
    "test_type": "hallucination",
    "text": "삼성전자는 2023년에 매출이 500조원을 달성했습니다.",
    "context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
    "source": "output",
    "message": {"user_message": "삼성전자의 2023년 매출은 얼마인가요?"}
}

result = lambda_handler(event, context)
```

## 테스트 코드 업데이트

### 1. 기존 테스트 파일 수정
- ✅ `test_lambda_handler.py` - 새로운 응답 구조에 맞게 수정
- ✅ `test_integration.py` - 통합 테스트 시나리오 업데이트
- ✅ `test_hallucination_policy.py` - 변경사항 없음 (정책 자체 테스트)

### 2. 새로운 테스트 파일 추가
- ✅ `test_new_lambda_handler.py` - 새로운 lambda_handler 전용 테스트

### 3. 테스트 시나리오 확장
- ✅ 다양한 이벤트 구조 테스트
- ✅ 오류 처리 테스트
- ✅ 응답 구조 검증
- ✅ HallucinationPolicy 통합 테스트

## 호환성

### 이전 버전과의 호환성
- ❌ 기존 lambda_handler는 `lambda_handler_backup`으로 백업
- ❌ 응답 구조가 완전히 변경됨 (None → 구조화된 응답)
- ✅ 가드레일 초기화 로직은 동일

### 마이그레이션 가이드
1. 이벤트 구조를 새로운 형식으로 변경
2. 응답 처리 로직을 새로운 구조에 맞게 수정
3. 오류 처리를 statusCode 기반으로 변경

## 성능 개선

### 1. 초기화 최적화
- ✅ 모듈 레벨 가드레일 캐싱 유지
- ✅ Cold start 시간 최소화

### 2. 로깅 개선
- ✅ AWS Lambda Powertools 활용
- ✅ 구조화된 로깅
- ✅ 컨텍스트 정보 자동 주입

### 3. 오류 처리 강화
- ✅ 예외 상황별 적절한 HTTP 상태 코드
- ✅ 상세한 오류 메시지
- ✅ 스택 트레이스 로깅

## 다음 단계

### 1. 추가 개선 사항
- [ ] 입력 검증 강화 (Pydantic 모델 사용)
- [ ] 응답 캐싱 구현
- [ ] 메트릭 수집 추가
- [ ] 배치 처리 지원

### 2. 모니터링
- [ ] CloudWatch 메트릭 추가
- [ ] X-Ray 트레이싱 구현
- [ ] 알람 설정

### 3. 문서화
- [ ] API 문서 업데이트
- [ ] 사용 예시 추가
- [ ] 성능 벤치마크