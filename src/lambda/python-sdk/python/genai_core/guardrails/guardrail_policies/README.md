# `Builtin Policies` 문서

---

## 1. Requirements
* See: https://github.com/shkim4u/ax-on-mastery/issues/4

현재 고객사 프로젝트에서 필요로 하는 가드레일 정책 및 프로젝트 초기 제안 내용입니다.

1. 컨텐츠 필터
    * IN / OUT
    * LLM 미사용

2. 프롬프트 보호
   * IN
   * LLM 사용
   * https://hub.guardrailsai.com/validator/guardrails/detect_jailbreak

3. 토픽 관리
   * IN
   * LLM 사용
   * https://hub.guardrailsai.com/validator/tryolabs/restricttotopic

4. 개인정보보호
    * IN / OUT
    * LLM 미사용
    * https://hub.guardrailsai.com/validator/guardrails/detect_pii
    * (Selected) https://github.com/guardrails-ai/guardrails_pii
    * https://github.com/microsoft/presidio
      - Presidio (Origin from Latin praesidium ‘protection, garrison’) helps to ensure sensitive data is properly managed and governed. It provides fast identification and anonymization modules for private entities in text such as credit card numbers, names, locations, social security numbers, bitcoin wallets, US phone numbers, financial data and more.
    * `Gliner`
      - 텍스트에서 개체명(Named Entity Recognition, NER)을 식별하는 데 특화된 딥러닝 모델입니다. Gliner는 특히 개인 식별 정보(PII)와 같은 민감한 데이터를 탐지하는 데 뛰어난 성능을 보입니다.

5. 환각 관리
   * OUT
   * LLM 사용
   * https://hub.guardrailsai.com/validator/arize-ai/llm_rag_evaluator
   * https://github.com/Arize-ai/rag-llm-prompt-evaluator-guard

### 1.1. `Gliner` 설치

Gliner는 텍스트에서 개체명(Named Entity)을 인식하고 추출하는 NLP(자연어 처리) 라이브러리입니다.

주요 특징:
1. 한국어 특화
- 한국어 텍스트 처리에 최적화
- 한국어 개체명 인식에 강점

2. 주요 기능
- 개체명 인식(NER)
- 관계 추출
- 다양한 한국어 텍스트 분석

3. 사용 분야
- 정보 추출
- 텍스트 마이닝
- 데이터 분석

유명도:
- 한국어 NLP 분야에서 사용
- 상대적으로 작은 커뮤니티
- Presidio에 비해 덜 알려짐

대안:
- KoBERT
- KoNLPy
- NLTK
- SpaCy

---

## 2. `Guard` 예시

### 2.1. `PII` 검증 예시

한국 주민등록번호의 정규표현식과 검증 로직을 Python으로 구현하면 다음과 같습니다.
이를 사용하여 "builtin_policies.py" 파일의 PII 검증 로직을 구현할 수 있습니다.

```python
import re
from datetime import datetime

def validate_rrn(rrn):
    # 기본 형식 검사 (숫자와 '-' 구성)
    pattern = r'^(\d{6})-?(\d{7})$'
    match = re.match(pattern, rrn)
    
    if not match:
        return False, "잘못된 형식입니다."
    
    # '-' 제거하고 숫자만 추출
    numbers = match.group(1) + match.group(2)
    
    # 생년월일 검증
    year = int(numbers[0:2])
    month = int(numbers[2:4])
    day = int(numbers[4:6])
    gender = int(numbers[6])
    
    # 성별코드로 출생연도 판단
    if gender in [1, 2]:  # 1900년대 출생
        year += 1900
    elif gender in [3, 4]:  # 2000년대 출생
        year += 2000
    else:
        return False, "잘못된 성별코드입니다."
    
    # 날짜 유효성 검사
    try:
        datetime(year, month, day)
    except ValueError:
        return False, "잘못된 생년월일입니다."
    
    # 검증코드 확인
    multipliers = [2,3,4,5,6,7,8,9,2,3,4,5]
    sum = 0
    for i in range(12):
        sum += int(numbers[i]) * multipliers[i]
    
    check = (11 - (sum % 11)) % 10
    if check != int(numbers[12]):
        return False, "잘못된 검증코드입니다."
    
    return True, "유효한 주민등록번호입니다."

# 테스트
test_cases = [
    "960101-1234567",
    "9601011234567",
    "000101-3234567",
    "0001013234567",
    "960101-1234568",  # 잘못된 검증코드
    "960132-1234567",  # 잘못된 날짜
    "960101-5234567",  # 잘못된 성별코드
]

for rrn in test_cases:
    valid, message = validate_rrn(rrn)
    print(f"{rrn}: {message}")
```

이 코드는 다음을 검증합니다:

1. 기본 형식 검사
- 13자리 숫자 (하이픈 포함/미포함)
- 정규표현식: `^(\d{6})-?(\d{7})$`
    - `^`: 문자열 시작
    - `\d{6}`: 6자리 숫자
    - `-?`: 하이픈 있거나 없음
    - `\d{7}`: 7자리 숫자
    - `$`: 문자열 끝

2. 생년월일 유효성 검사
- 성별코드로 1900년대/2000년대 출생 구분
- 실제 존재하는 날짜인지 확인

3. 성별코드 검사
- 1,3: 남자 (1: 1900년대, 3: 2000년대)
- 2,4: 여자 (2: 1900년대, 4: 2000년대)

4. 검증코드 확인
- 마지막 자리는 앞 12자리로 계산된 검증코드
- 가중치를 곱한 합을 11로 나눈 나머지를 이용

이 코드는 주민등록번호의 모든 규칙을 검증하며, 오류 발생 시 구체적인 이유를 반환합니다.
