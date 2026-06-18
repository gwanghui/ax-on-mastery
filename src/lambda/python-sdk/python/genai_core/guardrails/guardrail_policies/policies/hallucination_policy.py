"""
Hallucination Policy implementation.
"""
import logging
from typing import Union, Literal

from genai_core.guardrails.models.validation_output import ValidationOutput
from guardrails import OnFailAction
from guardrails import Guard, AsyncGuard
from .policy import Policy
from genai_core.guardrails.guardrail_policies.validators.hallucination import (
    LlmRagEvaluator,
    FaithfulnessPrompt
)
from genai_core.guardrails.guardrail_policies.validators.hallucination.evaluator_response import EvaluatorResponse

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def valid_context(context: Union[str, list], **kwargs):
    return (
            context is not None and
            ((isinstance(context, list) and len(context) > 0) or (isinstance(context, str) and context.strip() != "")) and
            ('metadata' in kwargs and 'user_message' in kwargs['metadata'])
    )

class HallucinationPolicy(Policy):
    """
    5. Hallucination Policy

    LLM의 응답이 컨텍스트에 근거한 것인지 평가합니다.

    📌 (참고) 현재는 Response -> Context 비교인 Faithfulness만 판단합니다.
    그 이유는 Context가 주어지지 않았을 때 User Question과 Response 간의 관련성(Relevancy)을 판단하는 것이 근원적인 LLM의 한계와 직결되기 때문입니다.
    즉, Context 없이 사용자 질문에 대한 LLM의 응답의 신뢰성을 또 다른 LLM에 묻는 것은 끝없는 순환 논리로 이어질 수 있습니다.

    ResponseRelevance는 위의 고려 사항에 대한 의사 결정이 이루어졌을 때, 그리고 Precision은 필요한 시점에 추가될 수 있습니다.
    """

    _display_name_ko = "환각(할루시네이션) 탐지 정책"
    _display_name_en = "Hallucination Policy"
    _description_ko = (
        "LLM 응답이 RAG 컨텍스트에 근거한 사실인지(Faithfulness) LLM-as-a-Judge로 평가합니다. "
        "컨텍스트를 벗어난 환각 응답을 탐지하여 차단합니다. 컨텍스트 또는 사용자 메시지가 "
        "제공되지 않으면 평가를 생략하고 통과시킵니다."
    )
    _description_en = (
        "Evaluates whether an LLM response is faithful to the provided RAG context using an "
        "LLM-as-a-Judge model. Skips evaluation when no context or user message is supplied."
    )
    _short_description_ko = "RAG 컨텍스트 기반의 환각 응답을 탐지합니다."
    _short_description_en = "Detects hallucinated responses against RAG context."
    _sources = ("output",)
    _uses_llm_as_a_judge = True
    _judge_llm_name = "anthropic.claude-3-5-haiku-20241022-v1:0"
    _additional_info = "현재는 Faithfulness 평가만 수행 (Response → Context)"

    def __init__(self,
                 judge_model_id="anthropic.claude-3-5-haiku-20241022-v1:0",
                 **kwargs):
        # Judge LLM 모델 ID가 전달되지 않는다면 기본 설정으로 super initializer에 전달.
        super().__init__(judge_model_id=judge_model_id, **kwargs)

    def _setup_guard(self):
        hallucination_validator = LlmRagEvaluator(
            evaluation_type=FaithfulnessPrompt("faithfulness_judge_llm"),
            llm_evaluator_fail_response=EvaluatorResponse.FAITHFULNESS_HALLUCINATED.value,
            llm_evaluator_pass_response=EvaluatorResponse.FAITHFULNESS_FACTUAL.value,
            judge_model_id=self.judge_model_id,
            on_fail=OnFailAction.EXCEPTION
        )

        # # Output용 동기/비동기 Guard 설정
        # # (참고) Input에 대해서는 평가하지 않음
        # self.guards["output"]["sync"] = Guard().use(hallucination_validator)
        # self.guards["output"]["async"] = AsyncGuard().use(hallucination_validator)

        # Output에 대해서만 검증기 설정
        self._setup_guards_for_sources(["output"], hallucination_validator)

        logger.info(f"[{self.get_policy_name()}] Guard 설정 완료: judge_model_id={self.judge_model_id}")

    def validate(self, text: str, *, context: Union[str, list] = None, source: Literal['input', 'output'] = 'output', **kwargs) -> ValidationOutput:
        # 만약 context 혹은 사용자 메시지가 없으면 검증하지 않고 통과로 처리
        if not valid_context(context, **kwargs):
            logger.info(f"[{self.get_policy_name()}] 컨텍스트 혹은 사용자 메시지가 없거나 유효하지 않으므로 검증하지 않고 통과 처리")
            return ValidationOutput(
                callId="N/A",
                rawLlmOutput=text,
                validationSummaries=[],
                validatedOutput=text,
                validationPassed=True,
                errors=[]
            )

        # 부모 클래스의 validate 호출
        return super().validate(text, context=context, source=source, **kwargs)

    async def async_validate(self, text: str, *, context: Union[str, list] = None, source: Literal['input', 'output'] = 'output', **kwargs) -> ValidationOutput:
        # 만약 context 혹은 사용자 메시지가 없으면 검증하지 않고 통과로 처리
        if not valid_context(context, **kwargs):
            logger.info(f"[{self.get_policy_name()}] 컨텍스트 혹은 사용자 메시지가 없거나 유효하지 않으므로 검증하지 않고 통과 처리")
            return ValidationOutput(
                callId="N/A",
                rawLlmOutput=text,
                validationSummaries=[],
                validatedOutput=text,
                validationPassed=True,
                errors=[]
            )

        # 부모 클래스의 async_validate 호출
        return await super().async_validate(text, context=context, source=source, **kwargs)
