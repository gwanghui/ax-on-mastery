"""
GuardrailPolicyRegistry 단위 테스트.

본 테스트는 외부 의존성(AWS, Bedrock, Presidio)이 없으며, 카탈로그 노출용
classmethod 메타데이터 조회만 검증합니다. 정책 인스턴스화 비용을 회피하는
설계 불변(invariant)을 확인하는 테스트도 포함되어 있습니다.
"""
import os
import sys
from unittest.mock import patch

import pytest

# 테스트 대상 모듈 import 경로 설정
sys.path.append(os.path.join(os.path.dirname(__file__), "../../src/lambda/python-sdk/python"))

from genai_core.guardrails.guardrail_policies.policies.policy import Policy
from genai_core.guardrails.guardrail_policies.registry import (
    GuardrailPolicyRegistry,
    discover_policies,
)


# 운영 yaml에 등록된 정책 클래스 이름 목록 — discovery 결과 검증의 기준이 됩니다.
EXPECTED_POLICY_NAMES = {
    "PIIPolicy",
    "HallucinationPolicy",
    "JailbreakPolicy",
    "DeniedTopicPolicy",
    "ContentModerationPolicy",
    "WordFilterPolicy",
}

# get_policy_info()가 반환해야 하는 9개 키 (registry.py 주석 참조)
REQUIRED_INFO_KEYS = {
    "name",
    "display_name",
    "description",
    "short_description",
    "sources",
    "uses_llm_as_a_judge",
    "judge_llm_name",
    "judge_prompt",
    "additional_info",
}


class TestGuardrailPolicyRegistry:
    """GuardrailPolicyRegistry — 정책 자동 발견 및 메타데이터 조회 검증."""

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------
    def test_discover_finds_all_policies(self):
        """policies/ 패키지의 모든 구체 정책 클래스가 자동 등록되어야 합니다."""
        # 모듈 import 시점에 discover_policies()가 이미 호출되었으므로 별도 호출 불필요.
        registered = set(GuardrailPolicyRegistry.get_all_policies().keys())
        assert EXPECTED_POLICY_NAMES.issubset(registered), (
            f"누락된 정책: {EXPECTED_POLICY_NAMES - registered}"
        )

    def test_base_policy_class_not_registered(self):
        """추상 베이스 클래스 Policy 자체는 등록되지 않아야 합니다."""
        assert "Policy" not in GuardrailPolicyRegistry.get_all_policies()

    # ------------------------------------------------------------------
    # get_policy / get_all_policies
    # ------------------------------------------------------------------
    def test_get_policy_by_name_returns_class(self):
        """등록된 정책 이름으로 클래스를 조회할 수 있어야 합니다."""
        policy_cls = GuardrailPolicyRegistry.get_policy("PIIPolicy")
        assert policy_cls.__name__ == "PIIPolicy"
        assert issubclass(policy_cls, Policy)

    def test_get_policy_unknown_name_raises(self):
        """등록되지 않은 이름으로 조회하면 ValueError가 발생해야 합니다."""
        with pytest.raises(ValueError, match="not supported or not found"):
            GuardrailPolicyRegistry.get_policy("NonExistentPolicy")

    def test_get_all_policies_returns_copy(self):
        """get_all_policies()는 내부 dict의 복사본을 반환해야 합니다 (외부에서 변경 불가)."""
        snapshot = GuardrailPolicyRegistry.get_all_policies()
        snapshot["FakePolicy"] = object  # type: ignore[assignment]
        # 원본 레지스트리에는 영향이 없어야 합니다.
        assert "FakePolicy" not in GuardrailPolicyRegistry.get_all_policies()

    # ------------------------------------------------------------------
    # get_policies_info — 메타데이터 dict 형태 검증
    # ------------------------------------------------------------------
    def test_get_policies_info_shape(self):
        """각 정책 정보 dict가 9개 필수 키를 모두 포함해야 합니다."""
        infos = GuardrailPolicyRegistry.get_policies_info(locale="ko")
        assert len(infos) == len(GuardrailPolicyRegistry.get_all_policies())
        for info in infos:
            missing = REQUIRED_INFO_KEYS - set(info.keys())
            assert not missing, f"{info.get('name')} 누락 키: {missing}"
            # 타입 sanity check
            assert isinstance(info["name"], str)
            assert isinstance(info["sources"], list)
            assert isinstance(info["uses_llm_as_a_judge"], bool)

    def test_get_policies_info_locale_routes(self):
        """locale='en'으로 조회 시 영어 라벨이 채워진 정책에 한해 영어 값이 반환되어야 합니다."""
        infos_ko = {i["name"]: i for i in GuardrailPolicyRegistry.get_policies_info(locale="ko")}
        infos_en = {i["name"]: i for i in GuardrailPolicyRegistry.get_policies_info(locale="en")}

        # PIIPolicy는 한국어/영어 라벨이 모두 채워져 있어 locale에 따라 값이 달라져야 합니다.
        # (policy.py의 _display_name_ko/_en 정의 참조)
        pii_ko = infos_ko["PIIPolicy"]["display_name"]
        pii_en = infos_en["PIIPolicy"]["display_name"]
        assert pii_ko != pii_en, (
            f"locale='en'이 무시되었습니다. ko={pii_ko!r}, en={pii_en!r}"
        )

    # ------------------------------------------------------------------
    # 설계 불변(invariant) — 정책 인스턴스화 회피
    # ------------------------------------------------------------------
    def test_get_policies_info_does_not_instantiate(self):
        """
        registry.py 모듈 docstring의 핵심 설계 의도 검증:
        get_policies_info()는 Policy.__init__을 호출하지 않아야 합니다.

        Policy.__init__에 폭탄을 심어 두고, get_policies_info()가
        문제없이 반환되는지 확인합니다.
        """
        original_init = Policy.__init__

        def bomb_init(self, *args, **kwargs):
            raise RuntimeError(
                "정책이 인스턴스화되었습니다 — 카탈로그 조회는 classmethod로만 동작해야 합니다."
            )

        with patch.object(Policy, "__init__", bomb_init):
            infos = GuardrailPolicyRegistry.get_policies_info(locale="ko")
            # 인스턴스화가 발생하지 않았다면 전체 정책 정보가 정상 반환됩니다.
            assert len(infos) == len(EXPECTED_POLICY_NAMES) or len(infos) >= 5
            assert all("name" in info for info in infos)

        # 원본 __init__ 복원 검증 (patch context exit 후)
        assert Policy.__init__ is original_init

    # ------------------------------------------------------------------
    # discover_policies 멱등성 — 재호출해도 부작용 없음
    # ------------------------------------------------------------------
    def test_discover_is_idempotent(self):
        """discover_policies()를 여러 번 호출해도 등록 결과가 동일해야 합니다."""
        before = dict(GuardrailPolicyRegistry.get_all_policies())
        discover_policies()
        after = dict(GuardrailPolicyRegistry.get_all_policies())
        assert before.keys() == after.keys()
        # 동일 클래스 객체로 덮어쓰기되었는지 확인 (새 객체가 아닌 same identity).
        for name, cls in before.items():
            assert after[name] is cls
