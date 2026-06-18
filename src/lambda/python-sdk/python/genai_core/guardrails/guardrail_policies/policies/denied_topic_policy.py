"""
Denied Topic Policy implementation.
"""
import logging
from typing import List
from guardrails.types import OnFailAction
from .policy import Policy
from genai_core.guardrails.guardrail_policies.validators.denied_topics import DeniedTopics

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class DeniedTopicPolicy(Policy):
    """
    3. Denied Topic Policy
    A policy that checks for denied topics in the text.
    This policy denies any text that contains specific topics such as politics or religion.
    For example, if the text contains words like "politics" or "religion",
    it will be considered inappropriate and will not pass the policy check.
    """

    _display_name_ko = "주제 차단 정책"
    _display_name_en = "Denied Topic Policy"
    _description_ko = (
        "정치, 종교, 도박, 마약 등 사전에 정의된 금지 주제를 LLM-as-a-Judge로 탐지하여 "
        "입출력을 모두 차단합니다. valid_topics(허용)와 invalid_topics(차단) 목록을 운영자가 구성합니다."
    )
    _description_en = (
        "Blocks pre-configured forbidden topics (politics, religion, gambling, drugs, etc.) "
        "on both input and output via an LLM-as-a-Judge."
    )
    _short_description_ko = "금지 주제를 탐지하고 차단합니다."
    _short_description_en = "Detects and blocks forbidden topics."
    _sources = ("input", "output")
    _uses_llm_as_a_judge = True
    _judge_llm_name = "anthropic.claude-3-5-haiku-20241022-v1:0"
    _additional_info = "valid_topics / invalid_topics 목록을 통해 정책 설정"

    def __init__(self,
                 valid_topics: List[str] = None,
                 invalid_topics: List[str] = None,
                 judge_model_id: str = "anthropic.claude-3-5-haiku-20241022-v1:0",
                 **kwargs):
        # 현재 객체에 필요한 속성 명시적 설정 -> **kwargs를 통해 부모 클래스 생성자로 전달되지 않음.
        self.valid_topics = valid_topics or []
        self.invalid_topics = invalid_topics or []
        # Judge LLM 모델 ID가 전달되지 않는다면 기본 설정으로 super initializer에 전달.
        super().__init__(judge_model_id=judge_model_id, **kwargs)

    def _setup_guard(self):
        denied_topics_validator = DeniedTopics(
            valid_topics=self.valid_topics,
            invalid_topics=self.invalid_topics,
            judge_model_id=self.judge_model_id,
            on_fail=OnFailAction.EXCEPTION
        )

        # 모든 소스 (Input/Output)에서 검증기 설정
        self._setup_guards_for_all_sources(denied_topics_validator)

        logger.info(f"[{self.get_policy_name()}] Guard 설정 완료: valid_topics={self.valid_topics}, invalid_topics={self.invalid_topics}, judge_model_id={self.judge_model_id}")
