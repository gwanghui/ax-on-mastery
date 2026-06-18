"""
Policy loader for guardrails.
"""
import logging

import yaml
from .policy_chain_builder import PolicyChainBuilder

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class PolicyLoader:
    @property
    def policy_classes(self):
        # Import policy classes dynamically to avoid circular imports
        from .policies import (
            ContentModerationPolicy,
            JailbreakPolicy,
            DeniedTopicPolicy,
            PIIPolicy,
            HallucinationPolicy,
            WordFilterPolicy
        )
        logger.info("Available policy classes: %s", [
            "ContentModerationPolicy",
            "JailbreakPolicy",
            "DeniedTopicPolicy",
            "PIIPolicy",
            "HallucinationPolicy",
            "WordFilterPolicy"
        ])
        return {
            "ContentModerationPolicy": ContentModerationPolicy,
            "JailbreakPolicy": JailbreakPolicy,
            "DeniedTopicPolicy": DeniedTopicPolicy,
            "PIIPolicy": PIIPolicy,
            "HallucinationPolicy": HallucinationPolicy,
            "WordFilterPolicy": WordFilterPolicy,
        }

    @staticmethod
    def load_from_yaml(path: str, builder: PolicyChainBuilder):
        """
        Load policies from a YAML file and add them to the policy chain builder.
        YAML 파일로부터 정책을 로드하여 PolicyChainBuilder에 추가
        TODO: Refactor to standalone module file.
        """
        with open(path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

        logger.info("Loaded policy configuration: %s", config)

        # priority 순으로 정렬
        policies = sorted(config.get("policies", []), key=lambda x: x["priority"])

        loader = PolicyLoader()
        for policy_cfg in policies:
            cls = loader.policy_classes.get(policy_cfg["type"])
            if not cls:
                raise ValueError(f"Unknown policy type: {policy_cfg['type']}")
            params = policy_cfg.get("params", {})

            try:
                priority = policy_cfg.get("priority", 100)  # 기본 우선순위는 100
                # 파라미터 전달 (빈 딕셔너리면 기본 생성자와 동일)
                policy_instance = cls(priority=priority, **params)

                builder.add_policy(policy_instance)
            except TypeError as e:
                # 파라미터 오류 발생 시 더 구체적인 오류 메시지 제공
                raise ValueError(
                    f"Failed to create {policy_cfg['type']} with params {params}: {str(e)}"
                ) from e

        return builder
