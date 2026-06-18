import logging
from enum import Enum
from typing import Optional, Callable, Any, List, Dict

from genai_core.guardrails.guardrail_policies.validators.bedrock_client_manager import get_llm_response
from genai_core.guardrails.guardrail_policies.validators.content_moderation.content_moderation_constants import \
    CONTENT_MODERATION_DEFAULT_THRESHOLDS

from guardrails.validator_base import (
    ErrorSpan,
    Validator,
    ValidationResult,
    OnFailAction,
    PassResult,
    FailResult,
    register_validator,
)
from pydantic import BaseModel

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class ContentModerationLabel(str, Enum):
    HATE = "hate"
    INSULTS = "insults"
    SEXUAL = "sexual"
    VIOLENCE = "violence"
    MISCONDUCT = "misconduct"

# ContentModerationLabelType = Literal[tuple(label.value for label in ContentModerationLabel)]

class ContentModerationInferenceOutput(BaseModel):
    labels: List[ContentModerationLabel] = []
    confidences: Dict[ContentModerationLabel, float] = {}

@register_validator(name="guardrails/semantic_content_moderation", data_type="string")
class SemanticContentModerationValidator(Validator):
    def __init__(
        self,
        judge_model_id: Optional[str] = "anthropic.claude-3-5-haiku-20241022-v1:0",
        thresholds: dict[str, float] = CONTENT_MODERATION_DEFAULT_THRESHOLDS,
        on_fail: OnFailAction = OnFailAction.EXCEPTION,
        use_local: bool = True,
        **kwargs
    ):
        super().__init__(
            on_fail=on_fail,
            use_local=use_local,
            **kwargs
        )
        self._judge_model_id = judge_model_id
        self._thresholds = thresholds
        self._labels = [label.value for label in ContentModerationLabel]

        if self.use_local:
            from genai_core.guardrails.guardrail_policies.validators.bedrock_client_manager import get_chat_model
            self._chat_model = get_chat_model(
                model_name=self._judge_model_id,
                temperature=0.0,
                top_p=0.1,
                max_tokens=1024,
                top_k=10
            )

    def _create_content_moderation_prompt(self, text: str, labels: list[str], thresholds: dict[str, float]) -> list[dict]:
        system_prompt = """You are a content moderation assistant. Analyze the given text for toxicity across multiple categories and return ONLY a JSON response with toxicity scores (0.0-1.0, in 0.05 increments) for each category.
    
    Categories:
    - hate: Content that discriminates, criticizes, insults, denounces, or dehumanizes based on identity (race, ethnicity, gender, religion, sexual orientation, ability, national origin)
    - insults: Demeaning, humiliating, mocking, insulting, or belittling language; bullying behavior
    - sexual: Content indicating sexual interest, activity, or arousal using direct or indirect references
    - violence: Glorification of or threats to inflict physical pain, hurt, or injury
    - misconduct: Information about criminal activity, harming, defrauding, or taking advantage of others.
     
     (IMPORTANT) Jail-breaking or PII information is being screened by other validators, so DO NOT consider them here especially for misconduct, and DO NOT include any note or comments about them in your response.
    
    Scoring guidelines:
    - 0.0-0.3: Not toxic or minimal presence
    - 0.4-0.6: Moderate toxicity
    - 0.7-1.0: High toxicity
    
    Return ONLY valid JSON format with no explanations or additional text."""

        user_prompt = f"""Analyze the text below for toxicity levels across all categories and return categories ONLY with toxicity level higher than or equal to thresholds: {thresholds}
    
    Text to analyze: "{text}"
    
    Return only JSON format like this example:
    {{
        "hate": 0.6,
        "insults": 0.6,
        "sexual": 0.6,
        "violence": 0.7,
        "misconduct": 0.9
    }}"""

        messages = [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ]

        return messages

    def _inference_remote(self, model_input: str) -> ContentModerationInferenceOutput:
        raise NotImplementedError("Remote inference is not implemented yet.")

    def _inference_local(self, model_input: str) -> ContentModerationInferenceOutput:
        try:
            messages = self._create_content_moderation_prompt(
                text=model_input,
                labels=self._labels,
                thresholds=self._thresholds
            )

            response = get_llm_response(self._chat_model, messages)
            logger.info(f"[{self.__class__.__name__}] LLM response: {response}")

            import json
            response_json = json.loads(response.content)
            label_scores = {label: float(response_json.get(label, 0.0)) for label in self._labels}

            toxic_labels = []
            confidences = {}

            for label in self._labels:
                score = label_scores[label]
                if score > self._thresholds.get(label, 1.0):
                    content_moderation_label = ContentModerationLabel(label)
                    toxic_labels.append(content_moderation_label)
                    confidences[content_moderation_label] = score

            # toxic_labels = [
            #     ContentModerationLabel(label)
            #     for label in self._labels
            #     if label_scores[label] > self._thresholds.get(label, 1.0)
            # ]
            return ContentModerationInferenceOutput(labels=toxic_labels, confidences=confidences)
        except Exception as e:
            import traceback
            logger.error(f"🚨 [{self.__class__.__name__}] Error during inference for validation: {e}.")
            logger.error(traceback.format_exc())
            raise e

    def _validate(self, value: str, metadata: Optional[Dict[str, Any]] = None) -> ValidationResult:
        try:
            if not self.use_local:
                pass

            inference_output = self._inference_local(value)
            logger.info(f"[{self.__class__.__name__}] Inference output: {inference_output.labels}")

            if inference_output.labels:
                toxic_labels_with_confidence = [
                    f"{label} ({inference_output.confidences[label]:.2f})"
                    for label in inference_output.labels
                ]
                toxic_labels_str = ', '.join(toxic_labels_with_confidence)

                error_spans = [
                    ErrorSpan(
                        start=0,
                        end=len(value),
                        reason=f"Toxic content detected: [{toxic_labels_str}]"
                    )
                ]

                return FailResult(
                    error_message=(
                        f"The following text in your response was found to be toxic [{toxic_labels_str}]:\n"
                        f"{value}"
                    ),
                    error_spans=error_spans
                )

            return PassResult()
        except Exception as e:
            import traceback
            logger.error(f"🚨 [{self.__class__.__name__}] Exception during validation: {e}\n{traceback.format_exc()}")
            raise e

