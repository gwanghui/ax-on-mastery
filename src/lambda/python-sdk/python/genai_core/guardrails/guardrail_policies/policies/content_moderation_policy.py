"""
Content Moderation Policy implementation.
"""
import logging

from .policy import Policy
from genai_core.guardrails.guardrail_policies.validators.content_moderation.content_moderation_constants import \
    CONTENT_MODERATION_DEFAULT_THRESHOLDS

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class ContentModerationPolicy(Policy):
    """
    1. Content Moderation Policy
    A policy that checks for inappropriate content such as profanity or violence.
    This policy denies any text that contains specific denied words or phrases.
    """

    _display_name_ko = "콘텐츠 검열 정책"
    _display_name_en = "Content Moderation Policy"
    _description_ko = (
        "혐오 표현, 모욕, 성적 콘텐츠, 폭력, 비행 등 부적절한 콘텐츠를 LLM-as-a-Judge로 의미론적으로 평가합니다. "
        "각 카테고리별 임계값(thresholds)을 초과하면 입출력 모두에서 차단됩니다."
    )
    _description_en = (
        "Semantically moderates content for hate, insult, sexual, violence, and misconduct using "
        "an LLM-as-a-Judge. Per-category thresholds determine blocking on input and output."
    )
    _short_description_ko = "혐오·폭력·성적 콘텐츠 등 부적절한 콘텐츠를 탐지합니다."
    _short_description_en = "Detects inappropriate content (hate, violence, sexual, etc.)."
    _sources = ("input", "output")
    _uses_llm_as_a_judge = True
    _judge_llm_name = "anthropic.claude-3-haiku-20240307-v1:0"
    _additional_info = "카테고리별 임계값(thresholds) 설정 가능"

    def __init__(
            self,
            *,
            judge_model_id='anthropic.claude-3-haiku-20240307-v1:0',
            thresholds: dict[str, float] = None,
            **kwargs
    ):
        if thresholds is None:
            thresholds = CONTENT_MODERATION_DEFAULT_THRESHOLDS

        # Judge LLM 모델 ID가 전달되지 않는다면 기본 설정으로 super initializer에 전달.
        super().__init__(judge_model_id=judge_model_id, thresholds=thresholds, **kwargs)


    def _setup_guard(self):
        from genai_core.guardrails.guardrail_policies.validators.content_moderation import SemanticContentModerationValidator
        semantic_content_moderation_validator = SemanticContentModerationValidator(
            judge_model_id=self.judge_model_id,
            thresholds=self.thresholds,
        )

        # Input/Output 모두에 대해 검증기 사용
        self._setup_guards_for_all_sources(semantic_content_moderation_validator)

        logger.info(f"[{self.get_policy_name()}] Guard 설정 완료: judge_model_id={self.judge_model_id}, thresholds={self.thresholds}")
