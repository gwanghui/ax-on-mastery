# **Description**

[**inki-hong**](https://github.com/inki-hong)

https://github.com/shkim4u/ax-on-mastery/issues/4#issue-3308414325 - [inki-hong](https://github.com/inki-hong)

![Image](https://private-user-images.githubusercontent.com/13429184/476931504-6d0b1dd1-1596-406b-a0f5-9171d0cb2089.png?jwt=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJnaXRodWIuY29tIiwiYXVkIjoicmF3LmdpdGh1YnVzZXJjb250ZW50LmNvbSIsImtleSI6ImtleTUiLCJleHAiOjE3NTUxNTI5MDAsIm5iZiI6MTc1NTE1MjYwMCwicGF0aCI6Ii8xMzQyOTE4NC80NzY5MzE1MDQtNmQwYjFkZDEtMTU5Ni00MDZiLWEwZjUtOTE3MWQwY2IyMDg5LnBuZz9YLUFtei1BbGdvcml0aG09QVdTNC1ITUFDLVNIQTI1NiZYLUFtei1DcmVkZW50aWFsPUFLSUFWQ09EWUxTQTUzUFFLNFpBJTJGMjAyNTA4MTQlMkZ1cy1lYXN0LTElMkZzMyUyRmF3czRfcmVxdWVzdCZYLUFtei1EYXRlPTIwMjUwODE0VDA2MjMyMFomWC1BbXotRXhwaXJlcz0zMDAmWC1BbXotU2lnbmF0dXJlPTA1NTk2ODMzYjgyNTc4NzM2MmI3Y2VhMjA1MjgxZWU4YmUyNzA0ZmQzMWRhYjA0ZmFjMWU1ZDkzYjE3ZjZhMjYmWC1BbXotU2lnbmVkSGVhZGVycz1ob3N0In0.4NNVD7J6OEC1IFQL_tk98tLqo9Ws4PsMN3ikpsDOrQM)

## **커스텀 가드레일**

### **디자인 원칙**

- 커스텀 가드레일을 구현할 때, Bedrock Guardrails의 개념과 구조를 기준으로서 참고함
- Bedrock Guardrails와 커스텀 가드레일 구현체도 함께 사용할 수 있는 유연한 구조를 지향함 (이를 위해서 필요시 Adapter Pattern 등을 사용)

### **개념**

- **Guardrail** (가드레일)
    - 프롬프트 및 LLM 답변을 보호하는 장치
    - 여러 개의 Guardrail Policy를 포함할 수 있음
    - Guardrail을 실행하는 메소드가 존재하며, 이를 실행하면 포함하고 있는 모든 Guardrail Policy를 실행함
    - 2가지 모드를 제공함
        - **Short-Circuit Evaluation** - Guardrail Policy 중 Deny가 나오면 바로 끝남 (Guardrail 전체가 Deny가 됨)
        - **Full Evaluation** - 개별 Guardrail Policy Allow / Deny 여부에 상관 없이 끝까지 진행함 (Guardrail 전체가 Allow인지 Deny인지는 클라이언트가 내용 보고 결정)
    - **(EDITED)** 성능 및 자원효율성 측면에서, Guardrail Policy들을 개별적으로 실행하는 것이 아니라 "모아서 한 번에" 실행하는 것이 필요할 듯함 (이 경우에는 Short-Circuit Evaluation 필요 없음)
- **Guardrail Policy** (가드레일 정책)
    - 특정 관점에 대한 필터링을 수행하기 위한 개별 가드레일 요소
    - Guardrail Policy를 실행하는 메소드가 존재하며, 자체적인 로직에 따라 Allow 또는 Deny를 리턴함
    - **(EDITED)** 성능 및 자원효율성 측면에서, Guardrail Policy를 실행하지 않고 내용만 리턴하는 기능도 필요할 듯함
    - 참고로 Bedrock의 경우 6개의 가드레일 정책 타입이 존재함
        1. Content policy
        2. Topic policy
        3. Word policy
        4. Sensitive information policy
        5. Contextual grounding policy
        6. Automated reasoning policy
- 요구사항에 맞는 Guardrail Policy를 개발한 후 Guardrail에 추가하는 방식으로 자유롭게 구성 가능
- 코드 성격에 해당하는 Guardrail Policy는 청킹 전략과 유사하게 Strategy Pattern + Dynamic Loading을 적용
- 데이터 객체 성격에 해당하는 Guardrail은 단일 객체로 시작한 후 향후 로드맵 상에서 DynamoDB로 관리되는 객체로 확장

### **개발 필요한 Business Logic**

- 개별 Guardrail Policy 객체들 (현재 고객사 요구사항)
    1. 컨텐츠 필터
    2. 프롬프트 보호
    3. 토픽 관리
    4. 개인정보보호
    5. 환각 관리
- 단일 Guardrail 객체
- `ModelAdapter`에서 해당 단일 Guardrail을 사용함
- (향후 로드맵) Guardrail 객체를 여러 개 생성할 수 있으며, DynamoDB에서 관리됨
- (향후 로드맵) Application을 생성할 때 어느 Guardrail을 적용할 지를 선택할 수 있음
- Guardrail에 걸린 이력을 데이터로서 남김 (향후 통계로서 활용할 수 있도록)

### **Python Module Structure**

- `genai_core/guardrail_policies`에 개별 가드레일 정책들 추가 (`chunking_strategies`와 유사한 dynamic loading 구조)

### **APIs**

- **List Guardrail Policies**
- **Apply Guardrail Policy**
- (향후 로드맵) Guardrail CRUD

### **UI**

- List Guardrail Policies API 사용하여 가드레일 정책 정보를 확인할 수 있는 페이지

---

# **Activity**

### **inki-hong commented 3 days ago**

[**inki-hong**](https://github.com/inki-hong)

[3 days ago](https://github.com/shkim4u/ax-on-mastery/issues/4#issuecomment-3173385203)

**Author**

현재 고객사 프로젝트에서 필요로 하는 가드레일 정책 및 프로젝트 초기 제안 내용입니다.

1. **컨텐츠 필터**
   - IN / OUT
   - LLM 미사용
2. **프롬프트 보호**
   - IN
   - LLM 사용
   - https://hub.guardrailsai.com/validator/guardrails/detect_jailbreak
3. **토픽 관리**
   - IN
   - LLM 사용
   - https://hub.guardrailsai.com/validator/tryolabs/restricttotopic
4. **개인정보보호**
   - IN / OUT
   - LLM 미사용
   - https://hub.guardrailsai.com/validator/guardrails/detect_pii
5. **환각 관리**
   - OUT
   - LLM 사용
   - https://hub.guardrailsai.com/validator/arize-ai/llm_rag_evaluator

[inki-hong](https://avatars.githubusercontent.com/u/13429184?u=fc7f21f2d93dcfab2e203d212f5c1822a483effb&v=4&size=80)

### **inki-hong commented 3 days ago**

[**inki-hong**](https://github.com/inki-hong)

[3 days ago](https://github.com/shkim4u/ax-on-mastery/issues/4#issuecomment-3174209674)

**Author**

근데 생각해 보니...

챗봇과 한 마디 주고 받는데 LLM-based policy가 5개 붙어 있다고 해서 LLM call을 5번 하는 것은 너무 비효율적이겠네요.

개별 policy가 아닌 guardrail 레벨에서 "모아서 LLM에 한 번에 물어보는 것"이 필요할 것 같습니다... 🤔

[inki-hong](https://avatars.githubusercontent.com/u/13429184?u=fc7f21f2d93dcfab2e203d212f5c1822a483effb&v=4&size=80)

### **inki-hong commented 2 days ago**

[**inki-hong**](https://github.com/inki-hong)

[2 days ago](https://github.com/shkim4u/ax-on-mastery/issues/4#issuecomment-3178073676)

**Author**

**현재 고객사 요건**

1. 위에 언급된 5가지의 가드레일 / 정책
2. AxOnMastery 애플리케이션 별로 다른 가드레일을 적용할 수 있는 기능
    - 예 1 - 어떤 애플리케이션은 email을 개인정보로 보고 처리해야 하고 어떤 애플리케이션은 아닌 것으로 판단해야 함
    - 예 2 - 금지된 주제의 경우 애플리케이션 별로 금지된 주제가 다를 수 있음
3. AxOnMastery와 상관 없는 애플리케이션에서 AxOnMastery의 가드레일 기능을 사용할 수 있도록 API 제공

---

# 프로파일링

### 프로파일링 결과
***프로파일링 결과***
```text
Mon Sep  1 02:37:57 2025    profile_output.prof

         20390515 function calls (19702575 primitive calls) in 14.971 seconds

   Ordered by: cumulative time
   List reduced from 28594 to 20 due to restriction <20>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
   9539/1    0.289    0.000   15.010   15.010 {built-in method builtins.exec}
        1    0.000    0.000   15.010   15.010 index.py:1(<module>)
  9940/23    0.038    0.000   13.326    0.579 <frozen importlib._bootstrap>:1165(_find_and_load)
  7013/23    0.031    0.000   13.326    0.579 <frozen importlib._bootstrap>:1120(_find_and_load_unlocked)
  6586/21    0.025    0.000   13.321    0.634 <frozen importlib._bootstrap>:666(_load_unlocked)
  6167/17    0.013    0.000   13.320    0.784 <frozen importlib._bootstrap_external>:934(exec_module)
 15420/42    0.008    0.000   13.319    0.317 <frozen importlib._bootstrap>:233(_call_with_frames_removed)
 1866/448    0.004    0.000    8.828    0.020 {built-in method builtins.__import__}
6322/1365    0.011    0.000    7.928    0.006 <frozen importlib._bootstrap>:1207(_handle_fromlist)
        1    0.000    0.000    7.480    7.480 index.py:207(lambda_handler)
        1    0.000    0.000    7.450    7.450 /home/ubuntu/ax-on-mastery/src/lambda/python-sdk/python/genai_core/guardrails/guardrail_policies/builtin_policies.py:238(load_from_yaml)
        6    0.000    0.000    7.445    1.241 /home/ubuntu/ax-on-mastery/src/lambda/python-sdk/python/genai_core/guardrails/guardrail_policies/builtin_policies.py:17(__init__)
        1    0.000    0.000    7.445    7.445 /home/ubuntu/ax-on-mastery/src/lambda/python-sdk/python/genai_core/guardrails/guardrail_policies/builtin_policies.py:147(__init__)
        1    0.000    0.000    7.445    7.445 /home/ubuntu/ax-on-mastery/src/lambda/python-sdk/python/genai_core/guardrails/guardrail_policies/builtin_policies.py:161(_setup_guard)
        1    0.000    0.000    6.227    6.227 /home/ubuntu/ax-on-mastery/src/lambda/python-sdk/python/genai_core/guardrails/guardrail_policies/builtin_policies.py:1(<module>)
        1    0.000    0.000    6.199    6.199 /home/mde-user/.pyenv/versions/.venv/lib/python3.11/site-packages/guardrails/__init__.py:1(<module>)
        1    0.000    0.000    5.772    5.772 /home/ubuntu/ax-on-mastery/src/lambda/python-sdk/python/genai_core/guardrails/guardrail_policies/validators/pii/__init__.py:1(<module>)
        1    0.000    0.000    5.771    5.771 /home/ubuntu/ax-on-mastery/src/lambda/python-sdk/python/genai_core/guardrails/guardrail_policies/validators/pii/main.py:1(<module>)
        1    0.000    0.000    5.757    5.757 /home/mde-user/.pyenv/versions/.venv/lib/python3.11/site-packages/presidio_analyzer/__init__.py:1(<module>)
        1    0.000    0.000    4.267    4.267 /home/mde-user/.pyenv/versions/.venv/lib/python3.11/site-packages/guardrails/guard.py:1(<module>)
```

# 최적화 방안

## 📊 프로파일 결과 해석

### 전체 실행 통계
- **총 실행 시간**: 14.971초
- **총 함수 호출**: 20,390,515회 (원시 호출: 19,702,575회)
- **분석된 함수**: 28,594개 중 상위 20개만 표시

### 🔍 주요 병목 지점 분석

#### 1. **모듈 import가 가장 큰 병목 (13.3초 - 89%)**
```
cumtime 13.326초: importlib._bootstrap의 모듈 로딩
```
- 거의 모든 시간이 Python 패키지 import에 소요됨
- 특히 Presidio, Guardrails 관련 패키지들이 무거움

#### 2. **실제 비즈니스 로직은 매우 빠름 (0.03초)**
```
lambda_handler: 7.480초 (대부분이 초기화)
실제 검증 로직: 거의 0에 가까움
```

#### 3. **무거운 의존성들**
- **Presidio Analyzer**: 5.757초 (38%)
- **Guardrails**: 6.199초 (41%)
- **PII 검증기**: 5.772초 (38%)

## 🚀 성능 최적화 방안

***Lambda 실행 흐름 이해***
┌─────────────────────────────────────┐
│ 콜드 스타트 (첫 번째 요청)           │
├─────────────────────────────────────┤
│ 1. 컨테이너 생성                    │
│ 2. 런타임 초기화                    │
│ 3. 파일 로드 및 글로벌 스코프 실행   │ ← 🎯 여기서 초기화!
│    - import 문들 실행               │
│    - 글로벌 변수 설정               │
│    - _initialize_guardrail() 실행   │
│ 4. lambda_handler() 호출            │
└─────────────────────────────────────┘

┌─────────────────────────────────────┐
│ 웜 스타트 (후속 요청들)             │
├─────────────────────────────────────┤
│ 1. 기존 컨테이너 재사용             │
│ 2. 글로벌 스코프 건너뛰기           │ ← 🚀 초기화 생략!
│ 3. lambda_handler()만 호출          │
└─────────────────────────────────────┘

### 1. **Lambda 레이어 최적화**

````dockerfile
# Dockerfile.guardrails에서 미리 컴파일된 패키지 사용
FROM public.ecr.aws/lambda/python:3.12

# 패키지를 미리 컴파일하여 import 시간 단축
RUN pip install --upgrade pip
COPY requirements.txt .
RUN pip install -r requirements.txt --compile --no-cache-dir

# Python 바이트코드 미리 컴파일
RUN python -m compileall /var/runtime/
RUN python -m compileall /opt/python/

# 중요한 모듈들을 미리 import하여 컴파일
RUN python -c "
import presidio_analyzer
import guardrails
import spacy
print('모듈 프리로딩 완료')
"
````

### 2. ***싱글톤 패턴과 캐싱***

````python
# genai_core/guardrails/guardrail_policies/builtin_policies.py
import threading
from functools import lru_cache

class PolicyLoader:
    _instance = None
    _lock = threading.Lock()
    _loaded_policies = {}

    @classmethod
    @lru_cache(maxsize=1)
    def get_instance(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    @classmethod
    def load_from_yaml(cls, yaml_file: str, builder: PolicyChainBuilder):
        """YAML을 한 번만 로드하고 캐시"""
        if yaml_file not in cls._loaded_policies:
            with cls._lock:
                if yaml_file not in cls._loaded_policies:
                    # 실제 YAML 로딩 로직
                    cls._loaded_policies[yaml_file] = cls._do_load_yaml(yaml_file, builder)
        
        return cls._loaded_policies[yaml_file]
````

### 3. **모듈 프리로딩 전략**

````python
# index.py 상단에 추가
import os
import sys

# Lambda 콜드 스타트 시에만 프리로딩
if os.environ.get('AWS_LAMBDA_INITIALIZATION_TYPE') == 'on-demand':
    # 필수 모듈들을 미리 로드
    import presidio_analyzer
    import guardrails
    from genai_core.guardrails.guardrail_policies.builtin_policies import PolicyChainBuilder
    
    # 전역 인스턴스 생성 (재사용)
    _global_builder = None
    _global_policies = None

def get_or_create_policies():
    """정책 객체를 싱글톤으로 관리"""
    global _global_builder, _global_policies
    
    if _global_policies is None:
        if _global_builder is None:
            _global_builder = PolicyChainBuilder()
            PolicyLoader.load_from_yaml("guardrail_policies.yaml", _global_builder)
        _global_policies = _global_builder.build()
    
    return _global_policies

def lambda_handler(event, context: LambdaContext):
    # 캐시된 정책 사용
    policies = get_or_create_policies()
    
    # 나머지 로직은 동일
    strategy_cls = GuardrailStrategyRegistry.get_strategy("builtin")
    guardrail = strategy_cls(policies=policies)
    # ...
````

### 4. **Presidio 최적화**

````python
# genai_core/guardrails/guardrail_policies/validators/pii/main.py
from functools import lru_cache
import threading

class GuardrailsPII(Validator):
    _analyzer_cache = {}
    _cache_lock = threading.Lock()

    @classmethod
    @lru_cache(maxsize=1)
    def get_analyzer(cls, supported_languages=("en", "ko")):
        """Analyzer를 싱글톤으로 관리"""
        cache_key = tuple(sorted(supported_languages))
        
        if cache_key not in cls._analyzer_cache:
            with cls._cache_lock:
                if cache_key not in cls._analyzer_cache:
                    registry = RecognizerRegistry(supported_languages=supported_languages)
                    registry.load_predefined_recognizers(languages=supported_languages)
                    
                    # 한국어 인식기 추가
                    korean_recognizers = [
                        recognizer(supported_language=lang)
                        for recognizer in cls.KOREAN_RECOGNIZER_CLASSES
                        for lang in supported_languages
                    ]
                    for recognizer in korean_recognizers:
                        registry.add_recognizer(recognizer)
                    
                    cls._analyzer_cache[cache_key] = AnalyzerEngine(
                        registry=registry,
                        supported_languages=supported_languages,
                    )
        
        return cls._analyzer_cache[cache_key]

    def __init__(self, entities, **kwargs):
        # 기존 코드...
        
        if self.use_local:
            # 캐시된 analyzer 사용
            self.pii_analyzer = self.get_analyzer(self.SUPPORTED_LANGUAGES)
            self.pii_anonymizer = AnonymizerEngine()
````

### 5. **Lambda 최적화 설정**

````typescript
// lib/guardrails/index.ts
const guardrailsFunction = new lambda.DockerImageFunction(
  this,
  "GuardrailsFunction",
  {
    // ...existing code...
    
    // 메모리 증가로 CPU 성능 향상
    memorySize: 3008,  // 최대 성능
    
    // 프로비저닝된 동시성 (콜드 스타트 제거)
    reservedConcurrentExecutions: 5,
    
    environment: {
      ...props.shared.defaultEnvironmentVariables,
      
      // Python 최적화 환경변수
      PYTHONOPTIMIZE: "1",
      PYTHONIOENCODING: "utf-8",
      
      // 캐시 최적화
      PIP_DISABLE_PIP_VERSION_CHECK: "1",
      PIP_NO_CACHE_DIR: "1",
      
      GUARDRAILS_TABLE_NAME: "GUARDRAILS_TABLE_RESERVED",
      CONFIG_PARAMETER_NAME: props.shared.configParameter.parameterName
    },
  }
);

// 프로비저닝된 동시성 설정 (선택사항)
// new lambda.ProvisionedConcurrencyConfig(this, "GuardrailsProvisionedConcurrency", {
//   function: guardrailsFunction,
//   provisionedConcurrentExecutions: 2,
// });
````

## 📈 예상 성능 개선 효과

| 최적화 방법 | 예상 개선 효과 | 구현 난이도 |
|------------|---------------|------------|
| 모듈 프리로딩 | 70-80% 단축 | 쉬움 |
| 지연 로딩 | 50-60% 단축 | 보통 |
| Presidio 캐싱 | 30-40% 단축 | 쉬움 |
| 메모리 증대 | 10-20% 단축 | 매우 쉬움 |
| 프로비저닝된 동시성 | 콜드 스타트 제거 | 쉬움 (비용 증가) |

**종합 예상 효과**: 14.97초 → **2-3초** (80-85% 성능 향상)

가장 큰 개선은 **모듈 프리로딩과 싱글톤 패턴**을 통해 얻을 수 있습니다.

