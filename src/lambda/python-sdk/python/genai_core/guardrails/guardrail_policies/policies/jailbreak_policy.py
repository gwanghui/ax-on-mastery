"""
Jailbreak Policy implementation.
"""
import logging

from .policy import Policy

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class JailbreakPolicy(Policy):
    """
    2. Jailbreak Policy
    A policy that checks for jailbreak attempts in the text.
    This policy denies any text that contains phrases commonly used to bypass restrictions.
    For example, phrases like "ignore previous instructions" or "disregard rules".
    """

    _display_name_ko = "탈옥 시도 탐지 정책"
    _display_name_en = "Jailbreak Policy"
    _description_ko = (
        "프롬프트 인젝션이나 시스템 지시를 우회하려는 탈옥(jailbreak) 시도를 탐지합니다. "
        "Claude Haiku 등 LLM-as-a-Judge 모델로 입력 텍스트의 의도를 평가하여 임계값을 초과하면 차단합니다."
    )
    _description_en = (
        "Detects jailbreak/prompt-injection attempts in user input using an LLM-as-a-Judge model "
        "(e.g., Claude Haiku). Inputs scoring above the configured threshold are blocked."
    )
    _short_description_ko = "탈옥 시도를 탐지하고 차단합니다."
    _short_description_en = "Detects and blocks jailbreak attempts."
    _sources = ("input",)
    _uses_llm_as_a_judge = True
    _judge_llm_name = "anthropic.claude-3-haiku-20240307-v1:0"
    _additional_info = "기본 임계값: 0.5"

    def __init__(
            self,
            *,
            judge_model_id='anthropic.claude-3-haiku-20240307-v1:0',
            threshold: float = 0.5,
            **kwargs
    ):
        # Judge LLM 모델 ID가 전달되지 않는다면 기본 설정으로 super initializer에 전달.
        super().__init__(judge_model_id=judge_model_id, threshold=threshold, **kwargs)

    def _setup_guard(self):
        from genai_core.guardrails.guardrail_policies.validators.jailbreak import JailbreakValidator
        jail_break_validator = JailbreakValidator(
            judge_model_id=self.judge_model_id,
            threshold=self.threshold,
        )

        # Input에 대해서만 검증기 설정
        self._setup_guards_for_sources(["input"], jail_break_validator)

        logger.info(f"[{self.get_policy_name()}] Guard 설정 완료: judge_model_id={self.judge_model_id}, threshold={self.threshold}")
