# Guardrails 테스트 가이드

이 디렉토리는 Guardrails Lambda 함수와 각 정책(Policy)에 대한 테스트 코드를 포함합니다.
정책별 단위 테스트는 `policies/` 서브 디렉토리에 위치하며, 각 테스트는 실제 Bedrock 또는
Presidio 호출을 사용합니다 (Bedrock 호출이 필요한 테스트는 AWS 자격 증명이 없으면 자동으로 skip).

## 테스트 파일 구조

```
tests/guardrails/
├── README.md                        # 이 파일
├── CHANGES.md
├── run_tests.py                     # 편의 실행 스크립트
├── test_lambda_handler.py           # Lambda handler 기본 테스트
├── test_integration.py              # 통합 테스트
├── pii/
│   └── test_validator.py            # PII 검증기(Presidio + 한국어 인식기) 단위 테스트
└── policies/
    ├── test_pii_policy.py           # PIIPolicy — 실제 Presidio 사용
    ├── test_hallucination_policy.py # HallucinationPolicy — 실제 Bedrock 사용
    ├── test_jailbreak_policy.py     # JailbreakPolicy — 실제 Bedrock 사용
    ├── test_denied_topic_policy.py  # DeniedTopicPolicy — 실제 Bedrock 사용
    └── test_content_moderation_policy.py  # ContentModerationPolicy — 실제 Bedrock 사용
```

> **(참고) WordFilterPolicy** 테스트는 정책 구현이 스캐폴드 단계이므로 아직 작성되어 있지 않습니다.

## 테스트 파일 설명

### 1. `test_lambda_handler.py`
- Lambda handler의 기본 동작 테스트
- 가드레일 초기화 테스트
- payload를 통한 guardrail 검증 호출 테스트

### 2. `policies/` — 정책별 단위 테스트
- 각 정책 클래스의 초기화/구조/실제 검증 동작을 직접 검증합니다.
- Bedrock judge를 사용하는 정책은 `@pytest.mark.skipif`로 AWS 자격 증명 부재 시 자동으로 skip 처리됩니다.
- PIIPolicy는 Presidio를 로컬에서 실행하므로 외부 호출 없이 동작하지만, 첫 실행 시 spaCy 영어 모델
  (`en_core_web_lg`, ~400MB)을 venv에 다운로드합니다.
- 모든 정책 테스트는 SSM 조회만 우회하고 Bedrock 호출은 실제로 수행하기 위하여 `genai_core.parameters.get_config`만 패치합니다.

### 3. `test_integration.py`
- Lambda handler와 정책들의 통합 테스트
- End-to-End 워크플로우 테스트

## 테스트 실행 방법

### 편의 스크립트 사용 (`run_tests.py`)

```bash
# 전체 (lambda + policies + integration)
python tests/guardrails/run_tests.py --test-type all --verbose

# 정책 디렉토리 전체
python tests/guardrails/run_tests.py --test-type policies

# Lambda handler만
python tests/guardrails/run_tests.py --test-type lambda --verbose

# 통합 테스트만
python tests/guardrails/run_tests.py --test-type integration

# 비동기 테스트만 (각 그룹 내에서)
python tests/guardrails/run_tests.py --test-type policies --async-only
```

### pytest 직접 사용

```bash
# 정책 디렉토리 전체
python -m pytest tests/guardrails/policies/ -v

# 특정 정책
python -m pytest tests/guardrails/policies/test_pii_policy.py -v
python -m pytest tests/guardrails/policies/test_jailbreak_policy.py -v

# 특정 테스트 메서드
python -m pytest tests/guardrails/policies/test_pii_policy.py::TestPIIPolicy::test_mask_korean_phone -v

# 비동기 테스트만
python -m pytest tests/guardrails/ -k "async" -v
```

## 주요 테스트 시나리오

### Lambda Handler
- ✅ 기본 lambda_handler 호출
- ✅ 가드레일 초기화 확인
- ✅ payload를 통한 정책 호출
- ✅ 여러 정책 동시 검증

### 정책별 단위 테스트 (공통 패턴)
- ✅ 초기화 — `priority`, `judge_model_id` 등 기본 속성
- ✅ Guard 구조 — 정책별 input/output source 설정 확인
- ✅ 실제 검증 — Bedrock 또는 Presidio가 실제로 호출되는지 `call_id` 마커로 확인
- ✅ Bedrock 인프라 오류가 fail-safe로 가려지지 않는지 명시적으로 확인

### 통합 테스트
- ✅ End-to-End 워크플로우
- ✅ 동시 검증 처리
- ✅ 오류 상황 처리

## 필수 환경

### AWS 자격 증명

Bedrock judge를 사용하는 정책 테스트(Hallucination / Jailbreak / DeniedTopic / ContentModeration)는
**실제 AWS Bedrock을 호출**합니다. 자격 증명이 없으면 해당 클래스 전체가 자동으로 skip 처리됩니다.

```bash
# AWS 자격 증명 확인
aws sts get-caller-identity

# 또는 boto3 기준으로 확인 (run_tests.py가 사용하는 방식)
python -c "import boto3; print(boto3.client('sts').get_caller_identity())"
```

### 리전 / 모델 선택

기본 리전은 `ap-northeast-2`(Seoul)이며, 운영 yaml의 기본 judge 모델
(`anthropic.claude-3-5-haiku-20241022-v1:0`)은 이 리전에서 raw FM ID로 직접 호출할 수 없습니다.
정책 테스트는 임시로 **`apac.anthropic.claude-3-haiku-20240307-v1:0`** (cross-region inference profile)을
사용합니다.

```bash
export AWS_REGION=ap-northeast-2
export AWS_DEFAULT_REGION=ap-northeast-2
```

> (TODO) Claude 4.x judge 모델로 전환하려면 먼저 `bedrock_client_manager`가 `temperature`와
> `top_p`를 동시에 지정하는 문제를 해결해야 합니다. Claude 4.x는 둘 중 하나만 허용합니다.

## 의존성

테스트 의존성은 `tests/requirements.txt`에서 관리되며, 가드레일 Lambda 런타임의
`src/lambda/guardrails/functions/requirements.txt`를 nested `-r`로 참조합니다.

```bash
pip install -r tests/requirements.txt
```

주요 패키지:

- `pytest`, `pytest-asyncio`, `pytest-mock`
- `boto3`, `aws-lambda-powertools`
- `guardrails-ai`, `presidio-analyzer`, `presidio-anonymizer` (Lambda 런타임 deps 경유)

## 주의사항

1. **실제 LLM 호출**: 4개 정책 테스트가 Amazon Bedrock을 실제로 호출합니다 (호출당 ~1초, 비용 발생).
2. **AWS 자격 증명**: 위 4개 정책 테스트는 자격 증명이 없으면 자동으로 skip 처리됩니다 (`@pytest.mark.skipif`).
3. **비동기 테스트**: `pytest-asyncio`가 필요하며 strict mode로 동작합니다.
4. **테스트 시간**: 정책 디렉토리 전체 실행 ~25초 (각 Bedrock 호출 ~1초 + Presidio 초기화 비용).

## 트러블슈팅

### 1. `ModuleNotFoundError: No module named 'pkg_resources'`

Python 3.12 + `setuptools` 81 이상에서 발생합니다. `pkg_resources`는 `setuptools` 81부터 더 이상
번들되지 않으며, `guardrails-ai 0.6.6`이 여전히 이를 import합니다.

```bash
pip install "setuptools<81"
```

### 2. `ModuleNotFoundError: No module named 'guardrails'`

가드레일 Lambda 런타임 의존성을 설치하지 않은 경우입니다.

```bash
pip install -r tests/requirements.txt
```

### 3. `ValidationException: The provided model identifier is invalid`

ap-northeast-2 등 특정 리전에서 raw FM ID(`anthropic.claude-3-5-haiku-...`)가 직접 호출 가능하지 않을 때 발생합니다.
정책 테스트는 이미 `apac.*` cross-region inference profile을 사용하도록 구성되어 있습니다.
운영 yaml과 다른 리전을 사용한다면 해당 리전에서 사용 가능한 inference profile로 `JUDGE_MODEL_ID`를 변경해야 합니다.

### 4. `botocore.exceptions.NoCredentialsError`

AWS 자격 증명이 설정되지 않은 경우입니다. 정책 테스트는 자동으로 skip되지만, Lambda handler/통합
테스트는 명시적인 skip이 없으므로 직접 실행하면 실패할 수 있습니다.

```bash
aws sts get-caller-identity
```

### 5. SSO 세션 만료

AWS CLI는 "Unable to locate credentials"를 반환하지만 boto3는 캐시된 SSO 토큰으로 정상 동작하는
경우가 있습니다(또는 그 반대). 본 디렉토리의 skip 로직은 boto3 기준으로 판정하므로 두 도구의 결과가
다를 수 있습니다.

## 테스트 결과 해석

- ✅ **PASSED**: 테스트 성공
- ❌ **FAILED**: 테스트 실패 (코드 수정 필요)
- ⚠️ **SKIPPED**: 테스트 건너뜀 (예: AWS 자격 증명 부재)
- 🔄 **XFAIL**: 예상된 실패 (알려진 이슈)
