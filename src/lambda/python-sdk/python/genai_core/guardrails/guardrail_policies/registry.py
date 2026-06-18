"""
가드레일 정책 레지스트리.

가드레일 전략 레지스트리(`guardrail_strategies.registry`)와 동일한 패턴으로 구현되어 있으며,
패키지 내의 정책 클래스들을 자동으로 발견하여 등록합니다.

본 레지스트리는 카탈로그 노출용 메타데이터(`get_policies_info`) 조회를 목적으로 하며,
정책 인스턴스를 생성하지 않고 classmethod 기반으로 정보를 수집합니다.
정책 인스턴스 생성 시 Bedrock 클라이언트, Presidio 모델 등 무거운 의존성이 로딩되므로
인스턴스화를 피하고 클래스 메타데이터만 사용합니다.
"""
import importlib
import inspect
import os
import pkgutil
from typing import Any, Dict, List, Type

from .policies.policy import Policy


class GuardrailPolicyRegistry:
    """
    등록된 가드레일 정책 클래스를 관리하는 레지스트리.
    """

    _policies: Dict[str, Type[Policy]] = {}

    @classmethod
    def register_policy(cls, policy_class: Type[Policy]) -> None:
        """정책 클래스 등록"""
        cls._policies[policy_class.__name__] = policy_class

    @classmethod
    def get_policy(cls, policy_name: str) -> Type[Policy]:
        """이름으로 정책 클래스 조회"""
        if policy_name not in cls._policies:
            raise ValueError(f"Guardrail policy '{policy_name}' not supported or not found")
        return cls._policies[policy_name]

    @classmethod
    def get_all_policies(cls) -> Dict[str, Type[Policy]]:
        """등록된 모든 정책 클래스 반환"""
        return cls._policies.copy()

    @classmethod
    def get_policies_info(cls, locale: str = "ko") -> List[Dict[str, Any]]:
        """
        등록된 모든 정책의 메타데이터 반환.

        Returns:
            각 정책의 정보 dict 리스트:
            - name, display_name, description, short_description
            - sources, uses_llm_as_a_judge, judge_llm_name, judge_prompt, additional_info
        """
        return [policy_class.get_policy_info(locale) for policy_class in cls._policies.values()]


def discover_policies() -> None:
    """
    `policies/` 패키지 하위의 모든 모듈을 import하고
    `Policy`의 구체 서브클래스를 자동으로 등록합니다.
    """
    # 정책 구현체는 `policies/` 서브패키지에 위치
    policies_pkg = importlib.import_module(__package__ + ".policies")
    package_dir = os.path.dirname(policies_pkg.__file__)

    for _, module_name, is_pkg in pkgutil.iter_modules([package_dir]):
        if is_pkg or module_name in {"__init__", "policy"}:
            continue

        module = importlib.import_module(f"{policies_pkg.__name__}.{module_name}")

        for _, obj in inspect.getmembers(module):
            if (
                inspect.isclass(obj)
                and issubclass(obj, Policy)
                and obj is not Policy
            ):
                GuardrailPolicyRegistry.register_policy(obj)


# 모듈 초기화 시 자동 발견 및 등록
discover_policies()
