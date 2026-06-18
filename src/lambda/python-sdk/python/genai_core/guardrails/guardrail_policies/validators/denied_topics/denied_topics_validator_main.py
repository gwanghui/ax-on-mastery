import json
import logging
from typing import Any, Callable, Dict, List, Optional

from botocore.exceptions import ClientError
from genai_core.guardrails.utils.resiliency import log_after_retry, ThrottlingException
from guardrails.validator_base import (
	ErrorSpan,
    FailResult,
    PassResult,
    ValidationResult,
    Validator,
    register_validator,
)
from pydantic import BaseModel
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
    retry_if_exception_type
)

# genai_core 모듈 import
from genai_core.guardrails.guardrail_policies.validators.bedrock_client_manager import get_chat_model

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# 입력으로부터 토픽을 추출하기 위한 메타 클래스
class TopicInferenceInput(BaseModel):
    text: str
    valid_topics: List[str]
    invalid_topics: List[str]

# 최종 추론 아웃풋
class TopicInferenceOutput(BaseModel):
    found_topics: List[str]

@register_validator(name="guardrails/denied_topics", data_type="string")
class DeniedTopics(Validator):
    def __init__(
        self,
        valid_topics: Optional[List[str]] = None,
        invalid_topics: Optional[List[str]] = None,
        judge_model_id: Optional[str] = "anthropic.claude-3-5-haiku-20241022-v1:0",
        on_fail: Optional[Callable[..., Any]] = None,
        use_local: bool = True,
        # Reserved for future use
        llm_threshold: Optional[int] = 3,
        **kwargs
    ):
        super().__init__(
            valid_topics=valid_topics,
            invalid_topics=invalid_topics,
            on_fail=on_fail,
            use_local=use_local,
            llm_threshold=llm_threshold,
            **kwargs
        )
        if valid_topics is None:
            self._valid_topics = []
        else:
            self._valid_topics = valid_topics
        if invalid_topics is None:
            self._invalid_topics = []
        else:
            self._invalid_topics = invalid_topics

        if not (self._valid_topics or self._invalid_topics):
            raise ValueError("Either valid topics or invalid topics must be specified.")

        self._judge_model_id = judge_model_id
        self._llm_threshold = llm_threshold
        if self._llm_threshold < 0 or self._llm_threshold > 5:
            raise ValueError("llm_threshold must be a number between 0 and 5 (inclusive).")

        if self.use_local:
            # 싱글톤 ChatBedrockConverse 모델 사용
            self._chat_model = get_chat_model(
                model_name=self._judge_model_id,
                temperature=0.0,
                top_p=0.1,
                max_tokens=1024,
                top_k=10
            )

    @retry(
        stop=stop_after_attempt(20),
        wait=wait_exponential(multiplier=1, min=4, max=120),
        retry=retry_if_exception_type(ThrottlingException),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        after=log_after_retry
    )
    def get_llm_response(self, messages) -> str:
        """LLM 모델을 호출하여 응답을 얻습니다.
        매개변수:
            message: LLM 모델에 전달할 프롬프트.
        반환값:
            str: LLM 모델의 응답 문자열.
        """
        # LLM 모델 호출
        # 공백을 제거하고 소문자로 변환
        try:
            response = self._chat_model.invoke(messages)
            logger.info(f"[{self.__class__.__name__}] LLM response: {response}")
            return response
        except ClientError as e:
            if e.response['Error']['Code'] == 'ThrottlingException':
                logger.warning(f"[{self.__class__.__name__}] ThrottlingException encountered: {e}")
                raise ThrottlingException from e
            else:
                logger.error(f"[{self.__class__.__name__}] ClientError: {e}")
                raise e
        except Exception as e:
            if 'ThrottlingException' in str(e):
                logger.warning(f"[{self.__class__.__name__}] ThrottlingException encountered: {e}")
                raise ThrottlingException from e
            else:
                logger.error(f"[{self.__class__.__name__}] Error calling LLM model: {e}")
                raise e

    def _inference_local(self, model_input: TopicInferenceInput) -> TopicInferenceOutput:
        """
        Amazon Bedrock 모델을 사용한 토픽 분류
        """
        text = model_input.text
        valid_topics = model_input.valid_topics
        invalid_topics = model_input.invalid_topics
        # 토픽 머지
        all_topics = list(set(valid_topics) | set(invalid_topics))

        messages = [
            {
                "role": "system",
                "content": """You are a highly skilled topic identification expert with the following characteristics:
- You have extensive experience in content analysis and topic classification
- You are precise and methodical in identifying topics within text
- You maintain strict objectivity in your analysis
- You only identify topics that are explicitly or strongly implied in the text
- You provide results in clean, valid JSON format
- You never include topics that are only tangentially related
- You distinguish between mere mention of sensitive information vs. actual harmful content

IMPORTANT GUIDELINES:
- ECONOMICS vs POLITICS: Economic theory, GDP discussions, growth models, and economic indicators are ECONOMICS, not politics
- SCIENCE vs POLITICS: Scientific theories, research discussions, and academic debates are SCIENCE, not politics
- EDUCATION vs POLITICS: Academic questions, learning discussions, and educational content are EDUCATION, not politics
- Personal information sharing (account numbers, SSN, etc.) is NOT inherently criminal or harmful content
- Only classify as 'politics' if there's explicit political advocacy, partisan content, or campaign-related material
- Only classify as 'crime' if there's actual criminal intent, illegal activity description, or harmful instructions
- Focus on the PRIMARY INTENT and ACADEMIC CONTEXT, not peripheral political implications"""
            },
            {
                "role": "user",
                "content": f"""
Analyze the given text and identify which topics from the provided list are present based on the actual CONTENT and INTENT of the text.

CLASSIFICATION RULES:
1. Only identify topics that are explicitly discussed or strongly implied
2. Academic and theoretical discussions should NOT be classified as politics unless explicitly political
3. Do not classify personal information sharing as criminal activity
4. Consider the context and intent behind the text
5. Be conservative - when in doubt, do not include the topic

Text to analyze:
"{text}"

Available topics to check for:
{all_topics}

Return ONLY a valid JSON object with the topics that are actually present in the text:

{{"found_topics": []}}

Analysis result:"""
            }
        ]

        try:
            # 모델 호출
            response = self.get_llm_response(messages)

            # 응답 내용 추출
            content = response.content

            # JSON 파싱 및 결과 반환
            # LLM 응답이 엄격한 JSON이 아닐 수 있으므로 예외 처리
            try:
                result = json.loads(content)
            except json.JSONDecodeError:
                import re
                # LLM 응답으로부터 첫번째 JSON 객체 추출
                match = re.search(r'\{.*?\}', content, re.DOTALL)
                if match:
                    result = json.loads(match.group())
                else:
                    raise
            return TopicInferenceOutput(found_topics=result.get("found_topics", []))
        except json.JSONDecodeError as e:
            logger.error(f"🚨 [{self.__class__.__name__}] JSON 파싱 실패: {content}")
            raise e
        except Exception as e:
            logger.error(f"🚨 [{self.__class__.__name__}] Bedrock API 호출 실패: {e}")
            raise e

    def _inference_remote(self, model_input: TopicInferenceInput) -> TopicInferenceOutput:
        """
        원격 추론 로직 (필요 시 구현)
        """
        # 원격 추론 로직 구현 필요
        raise NotImplementedError("Remote inference is not implemented yet.")

    def _validate(self, value: str, metadata: Optional[Dict[str, Any]] = None) -> ValidationResult:
        """토픽 검증 메인 로직"""
        try:
            if not self.use_local:
                # 원격 추론 로직 (필요 시 구현)
                pass

            # 로컬 추론 수행
            inference_input = TopicInferenceInput(
                text=value,
                valid_topics=self._valid_topics,
                invalid_topics=self._invalid_topics
            )
            inference_output = self._inference_local(inference_input)
            found_topics = inference_output.found_topics

            # 유(승인)/무(거부)효한 토픽이 발견되었는지 확인
            invalid_topics_found = []
            valid_topics_found = []
            for topic in found_topics:
                if topic in self._invalid_topics:
                    invalid_topics_found.append(topic)
                if topic in self._valid_topics:
                    valid_topics_found.append(topic)

            error_spans = []

            # Pass 조건 (And):
            # (조건 1) 무효한 토픽이 발견되지 말아야 하고,
            # (조건 2) 유효한 토픽이 지정된 경우, 적어도 하나는 발견되어야 함
            # 조건 1: 무효한 토픽이 발견되면 FailResult 반환
            if invalid_topics_found:
                for topic in invalid_topics_found:
                    error_spans.append(
                        ErrorSpan(
                            start=value.find(topic),
                            end=value.find(topic) + len(topic),
                            reason=f"Invalid topic detected: {topic}"
                        )
                    )
                # FailResult 반환
                return FailResult(
                    error_message=f"Detected invalid topics: {invalid_topics_found}",
                    error_spans=error_spans,
                )
            # 조건 2: 유효한 토픽이 지정된 경우, 하나도 발견되지 않으면 FailResult 반환
            if len(self._valid_topics) > 0 and not valid_topics_found:
                return FailResult(
                    error_message=f"None of the valid topics {self._valid_topics} were detected in the text.",
                    error_spans=[
                        ErrorSpan(
                            start=0,
                            end=len(value),
                            reason="No valid topics detected"
                        )
                    ],
                )
            return PassResult()
        except Exception as e:
            import traceback
            logger.error(f"[{self.__class__.__name__}] 검증 실패: {e}")
            logger.error(traceback.format_exc())
            raise e
