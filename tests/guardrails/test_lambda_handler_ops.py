"""
Lambda handler op-dispatch 테스트.

본 테스트는 lambda_handler가 event['op']에 의하여 카탈로그 조회로 분기될 때,
다음 두 가지를 검증합니다.

1. 정책/전략 메타데이터를 정확히 반환한다.
2. 무거운 초기화(가드레일 인스턴스 생성, Secrets Manager 조회)를 우회한다.

설계 원칙:
- index.py는 모듈 import 시점에 _initialize_builtin_guardrail()을 호출하므로
  (Bedrock judge 정책의 Guard 구성, Presidio + spaCy 모델 로딩 등),
  테스트는 import 이전에 해당 함수를 무력화한 뒤 모듈을 로드합니다.
- 이렇게 함으로써 AWS 자격 증명/Bedrock 액세스 없이도 테스트가 동작하며,
  "op-dispatch가 init 비용을 정말로 우회하는가"라는 본 PR의 핵심 불변을 검증합니다.
"""
import importlib.util
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# 테스트 대상 모듈 import 경로 설정
_LAMBDA_FUNCTIONS_DIR = os.path.join(os.path.dirname(__file__), "../../src/lambda/guardrails/functions")
_GENAI_CORE_DIR = os.path.join(os.path.dirname(__file__), "../../src/lambda/python-sdk/python")
sys.path.append(_LAMBDA_FUNCTIONS_DIR)
sys.path.append(_GENAI_CORE_DIR)

# 가드레일 Lambda의 index.py 절대 경로 — 'index'라는 이름이 다른 lambda(예: chatbot-api)와 충돌하므로
# importlib.util.spec_from_file_location으로 파일 경로 기반 로드를 강제합니다.
_GUARDRAILS_INDEX_PATH = os.path.abspath(
    os.path.join(_LAMBDA_FUNCTIONS_DIR, "index.py")
)
_MODULE_NAME = "guardrails_lambda_index_under_test"


@pytest.fixture(scope="module")
def lambda_module():
    """
    무거운 초기화를 무력화한 상태로 가드레일 Lambda의 index.py를 로드합니다.

    핵심 동작:
    - 절대 경로(`spec_from_file_location`)로 import하므로 다른 lambda의 'index.py'와 충돌하지 않습니다.
    - _initialize_builtin_guardrail은 모듈 import 시점에 호출되므로 patch 컨텍스트 내에서 exec_module을 호출합니다.
    - patch 만으로 차단되지 않는 케이스를 대비하여 import 후 _cached_builtin_guardrail을 sentinel로 강제 교체합니다.
    """
    # 환경 변수 주입 (KeyError 방지). 본 테스트는 실제 Secrets 호출 경로를 타지 않습니다.
    os.environ.setdefault("API_KEYS_SECRETS_ARN", "arn:aws:secretsmanager:test:0:secret:dummy")

    # 캐시된 모듈 제거 (이전 테스트 실행에서 이미 import된 경우)
    sys.modules.pop(_MODULE_NAME, None)

    sentinel_guardrail = MagicMock(name="MockGuardrail")
    # apply 경로(`apply_internal_guardrail_policy`)가 `guardrail.policies`를 순회하므로
    # 비어 있는 리스트로 초기화. 개별 테스트가 필요 시 stub policy를 추가합니다.
    sentinel_guardrail.policies = []

    # _initialize_builtin_guardrail이 yaml 로드 → policy 인스턴스화(Presidio + spaCy 포함)를 수행하므로
    # 함수 자체를 무력화합니다. 이 patch는 import 시점에 적용되어야 하므로 patch context 내에서 exec.
    spec = importlib.util.spec_from_file_location(_MODULE_NAME, _GUARDRAILS_INDEX_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)

    # 모듈 attribute 패치는 exec_module 이전에는 불가능하므로 PolicyLoader/PolicyChainBuilder를
    # 그 본 모듈에서 패치하여 import-time 호출을 무력화합니다.
    with patch(
        "genai_core.guardrails.guardrail_policies.PolicyChainBuilder",
        autospec=True,
    ), patch(
        "genai_core.guardrails.guardrail_policies.PolicyLoader",
        autospec=True,
    ):
        sys.modules[_MODULE_NAME] = module
        spec.loader.exec_module(module)

    # 모듈 레벨에서 만들어진 인스턴스는 mock이므로 sentinel로 교체하여 추후 호출에서도 일관되게 식별 가능.
    module._cached_builtin_guardrail = sentinel_guardrail

    yield module

    # 테스트 종료 후 캐시 정리 (다른 테스트 모듈에 영향 주지 않도록)
    sys.modules.pop(_MODULE_NAME, None)


@pytest.fixture
def mock_lambda_context():
    """LambdaContext mock — 본 테스트는 context 필드를 사용하지 않으므로 빈 객체로 충분합니다."""
    return MagicMock()


class TestOpDispatch:
    """lambda_handler의 op-dispatch 분기 (event['op']) 단위 테스트."""

    # ------------------------------------------------------------------
    # 카탈로그 조회 — 정책 목록
    # ------------------------------------------------------------------
    def test_op_list_internal_policies_returns_metadata(self, lambda_module, mock_lambda_context):
        """list_internal_guardrail_policies op는 등록된 모든 정책의 메타데이터를 반환합니다."""
        result = lambda_module.lambda_handler(
            {"op": "list_internal_guardrail_policies"},
            mock_lambda_context,
        )

        # op-dispatch는 raw 리스트를 반환하므로 statusCode wrapping이 없습니다.
        assert isinstance(result, list)
        assert len(result) >= 5  # 최소 활성 정책 5종 (PII, Hallucination, Jailbreak, DeniedTopic, ContentModeration)
        # 첫 번째 정책 정보가 9개 키 셋을 포함하는지 sanity check.
        first = result[0]
        for key in (
            "name",
            "display_name",
            "description",
            "sources",
            "uses_llm_as_a_judge",
            "judge_llm_name",
        ):
            assert key in first, f"누락된 키: {key}"

    def test_op_list_internal_policies_with_locale_arg(self, lambda_module, mock_lambda_context):
        """args.locale='en' 지정 시 영어 라벨이 반환되어야 합니다."""
        result_ko = lambda_module.lambda_handler(
            {"op": "list_internal_guardrail_policies", "args": {"locale": "ko"}},
            mock_lambda_context,
        )
        result_en = lambda_module.lambda_handler(
            {"op": "list_internal_guardrail_policies", "args": {"locale": "en"}},
            mock_lambda_context,
        )

        # PIIPolicy의 한국어/영어 display_name이 다른 것을 활용하여 locale 라우팅을 검증합니다.
        pii_ko = next(p for p in result_ko if p["name"] == "PIIPolicy")
        pii_en = next(p for p in result_en if p["name"] == "PIIPolicy")
        assert pii_ko["display_name"] != pii_en["display_name"]

    # ------------------------------------------------------------------
    # 카탈로그 조회 — 전략 목록
    # ------------------------------------------------------------------
    def test_op_list_internal_strategies_returns_metadata(self, lambda_module, mock_lambda_context):
        """list_internal_guardrail_strategies op는 등록된 전략의 메타데이터를 반환합니다."""
        result = lambda_module.lambda_handler(
            {"op": "list_internal_guardrail_strategies"},
            mock_lambda_context,
        )

        assert isinstance(result, list)
        assert len(result) >= 1  # 최소 'builtin' 전략 1개
        for strategy in result:
            assert "name" in strategy
            assert "display_name" in strategy
            assert "description" in strategy
            assert "priority" in strategy
            assert isinstance(strategy["priority"], int)

    # ------------------------------------------------------------------
    # 알 수 없는 op
    # ------------------------------------------------------------------
    def test_op_unknown_returns_400(self, lambda_module, mock_lambda_context):
        """등록되지 않은 op는 400 응답을 반환해야 합니다."""
        result = lambda_module.lambda_handler(
            {"op": "do_something_evil"},
            mock_lambda_context,
        )

        assert isinstance(result, dict)
        assert result["statusCode"] == 400
        assert "error" in result["body"]
        assert "지원하지 않는 op" in result["body"]["error"]

    # ------------------------------------------------------------------
    # 핵심 불변 — op-dispatch는 Secrets Manager 조회를 우회한다
    # ------------------------------------------------------------------
    def test_op_dispatch_does_not_load_secrets(self, lambda_module, mock_lambda_context):
        """
        카탈로그 조회 op는 parameters.get_secret을 호출해서는 안 됩니다.

        이는 카탈로그 조회 API가 가드레일 검증과 동일한 비용을 부담하지 않도록 하는
        설계상의 핵심 의도(index.py op-dispatch 주석 참조)이므로 회귀 방지용으로 명시 검증합니다.
        """
        # 모듈 attribute 직접 patch (sys.modules의 동적 모듈 이름 의존성 회피).
        with patch.object(lambda_module.parameters, "get_secret") as mock_get_secret:
            lambda_module.lambda_handler(
                {"op": "list_internal_guardrail_policies"},
                mock_lambda_context,
            )

            mock_get_secret.assert_not_called()


class TestApplyInternalGuardrailPolicy:
    """`apply_internal_guardrail_policy` op는 활성 체인에 로드된 단일 정책을 표적 검사합니다."""

    @staticmethod
    def _make_stub_policy(name: str, *, validation_passed: bool = True, validated_output=None):
        """이름으로 식별되는 stub Policy. async_validate를 AsyncMock으로 모킹합니다."""
        from genai_core.guardrails.models.validation_output import ValidationOutput

        stub = MagicMock(name=f"StubPolicy[{name}]")
        stub.get_policy_name.return_value = name
        stub.async_validate = AsyncMock(
            return_value=ValidationOutput(
                callId="test-call-id",
                rawLlmOutput="dummy",
                validationSummaries=None,
                validatedOutput=validated_output,
                validationPassed=validation_passed,
                error=None,
            )
        )
        return stub

    def test_apply_happy_path_returns_flat_dict(self, lambda_module, mock_lambda_context):
        """이름이 일치하는 정책이 활성 체인에 있으면 평탄화된 결과 dict를 반환."""
        stub = self._make_stub_policy("PIIPolicy", validated_output="masked text")
        lambda_module._cached_builtin_guardrail.policies = [stub]

        # apply 경로는 _load_api_keys_into_env를 호출하므로 Secrets Manager 호출을 차단.
        with patch.object(lambda_module.parameters, "get_secret", return_value={}):
            result = lambda_module.lambda_handler(
                {
                    "op": "apply_internal_guardrail_policy",
                    "args": {
                        "policy_name": "PIIPolicy",
                        "text": "안녕",
                        "source": "output",
                    },
                },
                mock_lambda_context,
            )

        assert isinstance(result, dict)
        assert result["passed"] is True
        assert result["validatedOutput"] == "masked text"
        assert result["summaries"] == []
        assert result["error"] is None
        assert isinstance(result["latencyMs"], int)
        stub.async_validate.assert_awaited_once()

    def test_apply_unknown_policy_returns_404(self, lambda_module, mock_lambda_context):
        """활성 체인에 등록되지 않은 정책 이름은 404 형태로 명확히 거절되어야 합니다."""
        # 체인은 PIIPolicy만 보유. WordFilterPolicy는 YAML에서 비활성 상태를 모사.
        lambda_module._cached_builtin_guardrail.policies = [
            self._make_stub_policy("PIIPolicy")
        ]

        with patch.object(lambda_module.parameters, "get_secret", return_value={}):
            result = lambda_module.lambda_handler(
                {
                    "op": "apply_internal_guardrail_policy",
                    "args": {
                        "policy_name": "WordFilterPolicy",
                        "text": "test",
                        "source": "input",
                    },
                },
                mock_lambda_context,
            )

        assert isinstance(result, dict)
        assert result["statusCode"] == 404
        assert "WordFilterPolicy" in result["body"]["error"]

    def test_apply_does_not_load_secrets_for_invalid_policy(
        self, lambda_module, mock_lambda_context
    ):
        """
        404 분기는 정책 lookup 실패 단계에서 끝나야 하며, Secrets Manager 호출은 발생하지 않아야 합니다.

        설계 의도: 잘못된 입력에 대해 비싼 부수 효과(시크릿 fetch)를 발생시키지 않는다.
        """
        lambda_module._cached_builtin_guardrail.policies = [
            self._make_stub_policy("PIIPolicy")
        ]

        with patch.object(lambda_module.parameters, "get_secret") as mock_get_secret:
            lambda_module.lambda_handler(
                {
                    "op": "apply_internal_guardrail_policy",
                    "args": {
                        "policy_name": "NotInChain",
                        "text": "test",
                        "source": "input",
                    },
                },
                mock_lambda_context,
            )
            mock_get_secret.assert_not_called()
