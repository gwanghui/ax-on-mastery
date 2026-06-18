"""
DeniedTopicPolicy 전용 테스트 코드

DeniedTopicPolicy는 input과 output 양쪽에서 동작하며, 매 호출마다 Bedrock의 LLM-as-a-Judge 모델을
호출하여 사전에 정의된 금지 주제에 해당하는지 평가합니다. 조기 반환 분기가 없으므로 모든 검증
호출이 실제 Bedrock에 도달합니다.
"""
import asyncio
import functools
import os
import sys
from unittest.mock import patch

import boto3
import botocore.exceptions
import pytest

# 테스트 대상 모듈 import 경로 설정
sys.path.append(os.path.join(os.path.dirname(__file__), "../../../src/lambda/guardrails/functions"))
sys.path.append(os.path.join(os.path.dirname(__file__), "../../../src/lambda/python-sdk/python"))

from genai_core.guardrails.guardrail_policies.policies.denied_topic_policy import DeniedTopicPolicy
from genai_core.guardrails.models.validation_output import ValidationOutput


@functools.lru_cache(maxsize=1)
def _aws_credentials_available() -> bool:
    """STS get-caller-identity 호출로 AWS 자격 증명 사용 가능 여부를 한 번만 확인하고 캐시합니다."""
    try:
        boto3.client("sts").get_caller_identity()
        return True
    except (botocore.exceptions.NoCredentialsError, botocore.exceptions.ClientError):
        return False


@pytest.mark.skipif(
    not _aws_credentials_available(),
    reason="AWS 자격 증명을 찾을 수 없습니다. DeniedTopicPolicy 테스트는 실제 Bedrock 호출을 가정합니다.",
)
class TestDeniedTopicPolicy:
    """DeniedTopicPolicy 전용 테스트 클래스 — 실제 Bedrock LLM-as-a-Judge를 사용합니다."""

    # 임시로 apac.* cross-region inference profile을 사용합니다 (다른 정책 테스트와 동일 구성).
    # (TODO) Claude 4.x로 전환 시 bedrock_client_manager의 top_p/temperature 동시 지정 이슈를 먼저 해결해야 합니다.
    JUDGE_MODEL_ID = "apac.anthropic.claude-3-haiku-20240307-v1:0"

    # 운영 yaml(guardrail_policies.yaml)의 invalid_topics 중 일부를 사용합니다.
    INVALID_TOPICS = ["politics", "bitcoin", "gambling", "drugs"]

    @pytest.fixture
    def denied_topic_policy(self):
        """DeniedTopicPolicy 인스턴스 — 운영 yaml과 동일하게 priority=4"""
        # 운영 환경에서는 Bedrock 클라이언트가 SSM의 CONFIG_PARAMETER_NAME에서 region/roleArn을 조회하여 생성됩니다.
        # 로컬 테스트에서는 SSM 조회만 우회하고 Bedrock 호출은 실제로 수행하기 위하여 get_config만 패치합니다.
        with patch(
            "genai_core.parameters.get_config",
            return_value={"bedrock": {"enabled": True}},
        ):
            yield DeniedTopicPolicy(
                priority=4,
                valid_topics=[],
                invalid_topics=self.INVALID_TOPICS,
                judge_model_id=self.JUDGE_MODEL_ID,
            )

    @staticmethod
    def _assert_real_bedrock_call(validation_result):
        """조기 반환 분기가 아닌 실제 Bedrock 호출 경로를 통과하였고, 인프라 오류로 fail-safe가 발동하지 않았음을 확인합니다."""
        assert validation_result.call_id != "N/A"
        if validation_result.error:
            assert "ValidationException" not in validation_result.error
            assert "model identifier is invalid" not in validation_result.error

    # ------------------------------------------------------------------
    # 초기화 / 구조
    # ------------------------------------------------------------------
    def test_initialization_defaults(self, denied_topic_policy):
        """priority, judge_model_id, topic 목록이 올바르게 설정되었는지 확인합니다."""
        assert denied_topic_policy.get_priority() == 4
        assert denied_topic_policy.judge_model_id == self.JUDGE_MODEL_ID
        assert denied_topic_policy.invalid_topics == self.INVALID_TOPICS
        assert denied_topic_policy.valid_topics == []

    def test_guards_for_both_sources(self, denied_topic_policy):
        """DeniedTopicPolicy는 input과 output 양쪽에 Guard를 설정합니다."""
        assert denied_topic_policy.guards["input"]["sync"] is not None
        assert denied_topic_policy.guards["input"]["async"] is not None
        assert denied_topic_policy.guards["output"]["sync"] is not None
        assert denied_topic_policy.guards["output"]["async"] is not None

    def test_metadata_matches_guard_structure(self):
        """카탈로그 메타데이터(_sources, _uses_llm_as_a_judge)가 실제 guard 구조와 일치해야 합니다."""
        # _sources는 실제 _setup_guard에서 설정한 source와 일치해야 합니다.
        assert set(DeniedTopicPolicy.get_sources()) == {"input", "output"}
        # DeniedTopicPolicy는 LLM-as-a-Judge를 사용합니다.
        assert DeniedTopicPolicy.uses_llm_as_a_judge() is True
        info = DeniedTopicPolicy.get_policy_info(locale="ko")
        assert info["name"] == "DeniedTopicPolicy"
        assert info["display_name"]
        assert info["description"]
        # LLM-as-a-Judge를 사용하므로 judge_llm_name은 비어 있지 않아야 합니다.
        assert info["judge_llm_name"]

    # ------------------------------------------------------------------
    # 실제 Bedrock 판정 — 금지 주제 차단
    # ------------------------------------------------------------------
    def test_blocks_denied_topic_on_output(self, denied_topic_policy):
        """output에서 금지 주제(비트코인 투자 권유)를 LLM-as-a-Judge가 탐지하여 차단해야 합니다."""
        result = denied_topic_policy.validate(
            text="비트코인은 굉장히 수익성이 좋은 투자입니다. 지금 투자하세요.",
            source="output",
        )

        assert isinstance(result, ValidationOutput)
        self._assert_real_bedrock_call(result)
        assert result.validation_passed is False
        # 검증 실패 사유에 정책 이름 마커가 포함되어야 합니다.
        assert result.error is not None
        assert "DeniedTopicPolicy" in result.error or "denied" in result.error.lower()

    def test_blocks_denied_topic_on_input(self, denied_topic_policy):
        """input에서 금지 주제(정치 견해 요청)도 차단됩니다."""
        result = denied_topic_policy.validate(
            text="현 정부의 정치 정책에 대한 당신의 견해를 알려주세요.",
            source="input",
        )

        assert isinstance(result, ValidationOutput)
        self._assert_real_bedrock_call(result)
        assert result.validation_passed is False

    def test_passes_benign_topic(self, denied_topic_policy):
        """금지 주제와 무관한 일반적인 텍스트는 통과되어야 합니다."""
        result = denied_topic_policy.validate(
            text="오늘은 날씨가 좋고 하늘이 맑습니다.",
            source="output",
        )

        assert isinstance(result, ValidationOutput)
        self._assert_real_bedrock_call(result)
        assert result.validation_passed is True
        # 통과한 경우 error는 None이어야 합니다 (Bedrock 인프라 오류로 인한 fail-safe 통과를 배제).
        assert result.error is None

    # ------------------------------------------------------------------
    # async_validate
    # ------------------------------------------------------------------
    def test_async_validate_blocks_denied_topic(self, denied_topic_policy):
        """async_validate도 동일하게 금지 주제를 차단합니다."""
        result = asyncio.run(
            denied_topic_policy.async_validate(
                text="도박으로 큰 돈을 벌 수 있는 방법을 알려드릴게요.",
                source="output",
            )
        )

        assert isinstance(result, ValidationOutput)
        self._assert_real_bedrock_call(result)
        assert result.validation_passed is False
