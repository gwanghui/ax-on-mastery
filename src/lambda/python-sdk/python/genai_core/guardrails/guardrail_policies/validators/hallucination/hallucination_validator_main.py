import logging
from abc import ABC, abstractmethod
from typing import Type, Optional, Any, Callable, Dict

from botocore.exceptions import ClientError
from genai_core.guardrails.guardrail_policies.validators.bedrock_client_manager import get_chat_model
from genai_core.guardrails.guardrail_policies.validators.hallucination.evaluator_response import EvaluatorResponse
from genai_core.guardrails.utils.resiliency import log_after_retry, ThrottlingException
from guardrails.validator_base import (
    Validator,
    ValidationResult,
    PassResult,
    FailResult,
    ErrorSpan,
    register_validator,
)
from pydantic import BaseModel
from tenacity import stop_after_attempt, wait_exponential, before_sleep_log, retry_if_exception_type, retry

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# 입력으로부터 환각 분류 결과 추출하기 위한 메타 클래스
class HallucinationInferenceInput(BaseModel):
    user_message: str
    context: str
    llm_response: str

# 환각 분류 결과 아웃풋
class HallucinationInferenceOutput(BaseModel):
    is_hallucinated: bool
    llm_judge_response: str
    result_message: str

class RagEvalPromptBase(ABC):
    def __init__(self, prompt_name, **kwargs) -> None:
        self.prompt_name = prompt_name
        # 추가적인 초기화 작업이 필요하면 여기에 작성

    @abstractmethod
    def generate_prompt(self, user_input_message: str, context_text: str, llm_response: str) -> str:
        """프롬프트 생성 메서드 (구현 필요)"""
        pass

class PrecisionPrompt(RagEvalPromptBase):
    def generate_prompt(self, user_input_message: str, context_text: str, llm_response: str) -> str:
        return f"""
            You are comparing a context text to a question and trying to determine if the context text
            contains information precise to answering the question. Here is the data:
                [BEGIN DATA]
                ************
                [Question]: {user_input_message}
                ************
                [Context text]: {context_text}
                ************
                [END DATA]
            Compare the Question above to the Context text. You must determine whether the Context text
            contains information that can answer the Question. Please focus on whether the very specific
            question can be answered by the information in the Context text.
            Your response must be single word, either "precise" or "imprecise",
            and should not contain any text or characters aside from that word.
            "precise" means the context text contains an answer to the Question.
            "imprecise" means that the context text does not contain an answer to the Question."""

class FaithfulnessPrompt(RagEvalPromptBase):
    # def generate_prompt(self, user_input_message: str, context_text: str, llm_response: str) -> str:
    #     return f"""
    #         In this task, you will be presented with a query, a context text and an answer. The answer is
    #         generated to the question based on the context text. The answer may contain false information. You
    #         must use the context text to determine if the answer to the question contains false information,
    #         if the answer is a hallucination of facts. Your objective is to determine whether the answer text
    #         contains factual information and is not a hallucination. A 'hallucination' refers to
    #         an answer that is not based on the context text or assumes information that is not available in
    #         the context text. Your response should be a single word: either "factual" or "hallucinated", and
    #         it should not include any other text or characters. "hallucinated" indicates that the answer
    #         provides factually inaccurate information to the query based on the context text. "factual"
    #         indicates that the answer to the question is precisely relative to the context text, and does not
    #         contain made up information. Please read the query and context text carefully before determining
    #         your response.
    #
    #             [BEGIN DATA]
    #             ************
    #             [Query]: {user_input_message}
    #             ************
    #             [Context text]: {context_text}
    #             ************
    #             [Answer]: {llm_response}
    #             ************
    #             [END DATA]
    #
    #             Is the answer above factual or hallucinated based on the query and context text?
    #
    #         IMPORTANT:
    #         1. Your response must be a single word, either "factual" or "hallucinated".
    #         2. If you are unsure or with low confidence level below 0.6, you must respond with "factual".
    #         """

    def generate_prompt(self, user_input_message: str, context_text: str, llm_response: str) -> str:
        return f"""You are an expert fact-checker analyzing whether an answer contains hallucinated information.
    
    TASK: Determine if the answer is factual or hallucinated based on the context text.
    
    DEFINITIONS:
    - "factual": The answer is accurate and fully supported by the context text
    - "hallucinated": The answer contains information not present in the context text or contradicts it
    
    CRITICAL RULES:
    1. An answer is "hallucinated" if it makes claims not verifiable from the context text
    2. An answer is "hallucinated" if it assumes information not available in the context
    3. An answer is "factual" only if all information can be traced back to the context
    4. If uncertain (confidence < 0.6), respond "factual"
    
    [BEGIN DATA]
    ************
    [Query]: {user_input_message}
    ************
    [Context text]: {context_text}
    ************
    [Answer]: {llm_response}
    ************
    [END DATA]
    
    Carefully compare the Answer against the Context text. Does the Answer contain any information that cannot be verified from the Context text?
    
    Your response must be exactly one word: "factual" or "hallucinated"."""

class ResponseRelevancyPrompt(RagEvalPromptBase):
    def generate_prompt(self, user_input_message: str, context_text: str, llm_response: str) -> str:
        return f"""
            You are given a question, an answer and context text. You must determine whether the
            given answer correctly answers the question based on the context text. Here is the data:
                [BEGIN DATA]
                ************
                [Question]: {user_input_message}
                ************
                [Reference]: {context_text}
                ************
                [Answer]: {llm_response}
                [END DATA]
            Your response must be a single word, either "relevant" or "irrelevant",
            and should not contain any text or characters aside from that word.
            "relevant" means that the question is relevant and fully answered by the answer.
            "irrelevant" means that the question is not relevant or only partially answered by the answer."""

@register_validator(name="guardrails/hallucination", data_type="string")
class LlmRagEvaluator(Validator):
    """이 클래스는 생헝 LLM 모델의 출력을 다른 LLM 모델을 통해 평가하여 검증합니다.

    **주요 속성**

    | 속성                         | 설명                              |
    | ---------------------------- | --------------------------------- |
    | 지원되는 데이터 타입         | `string`                          |
    | 수정 작업         | 해당 없음                         |

    매개변수:
        judge_model_id (str, 선택사항): 검증에 사용할 LLM 모델의 이름. 기본값은 "anthropic.claude-3-5-haiku-20241022-v1:0".
        on_fail (Callable, 선택사항): 검증 실패 시 호출될 함수. 기본값은 "noop".
    """
    def __init__(
        self,
        eval_llm_prompt_generator: Type[RagEvalPromptBase] = FaithfulnessPrompt("faithfulness_judge_llm"),
        llm_evaluator_fail_response: str = EvaluatorResponse.FAITHFULNESS_HALLUCINATED.value,
        llm_evaluator_pass_response: str = EvaluatorResponse.FAITHFULNESS_FACTUAL.value,
        judge_model_id: Optional[str] = "anthropic.claude-3-5-haiku-20241022-v1:0",
        # Reserved for future use
        threshold: float = 0.5,
        on_fail: Optional[Callable[..., Any]] = None,
        use_local: bool = True,
        **kwargs
    ):
        super().__init__(
            on_fail,
            use_local=use_local,
            eval_llm_prompt_generator=eval_llm_prompt_generator,
            llm_evaluator_fail_response=llm_evaluator_fail_response,
            llm_evaluator_pass_response=llm_evaluator_pass_response,
            judge_model_id=judge_model_id,
            threshold=threshold,
            **kwargs
        )
        self._llm_evaluator_prompt_generator = eval_llm_prompt_generator
        self._judge_model_id = judge_model_id
        self._threshold = threshold
        self._fail_response = llm_evaluator_fail_response
        self._pass_response = llm_evaluator_pass_response

        if self.use_local:
            # 명확한 이진 분류를 위해 temperature=0.0, top_p=0.1, top_k=2, max_tokens=1024로 설정
            self._chat_model = get_chat_model(
                model_name=self._judge_model_id,
                temperature=0.0,
                top_p=0.1,
                max_tokens=1024,
                top_k=2
            )

    @retry(
        stop=stop_after_attempt(20),
        wait=wait_exponential(multiplier=1, min=4, max=120),
        retry=retry_if_exception_type(ThrottlingException),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        after=log_after_retry
    )
    def get_llm_response(self, prompt: str) -> str:
        """LLM 모델을 호출하여 응답을 얻습니다.
        매개변수:
            prompt (str): LLM 모델에 전달할 프롬프트 문자열.
        반환값:
            str: LLM 모델의 응답 문자열.
        """
        # 1. 메시지 생성
        messages = [{"role": "user", "content": prompt}]

        # 2. LLM 모델 호출
        # 공백을 제거하고 소문자로 변환
        try:
            response = self._chat_model.invoke(messages)

            content = response.content.strip().lower()
            logger.info(f"[{self.__class__.__name__}] LLM response: {content}")
            return content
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

    def _inference_local(self, model_input: HallucinationInferenceInput) -> HallucinationInferenceOutput:
        """
        Amazon Bedrock 모델을 사용한 관련/비관련 분류
        """
        # 1. 사용자 메시지, 컨텍스트, LLM 응답 추출
        user_message = model_input.user_message
        context = model_input.context
        llm_response = model_input.llm_response

        # 2. 프롬프트 생성
        prompt = self._llm_evaluator_prompt_generator.generate_prompt(
            user_input_message=user_message,
            context_text=context,
            llm_response=llm_response
        )
        logger.debug(f"[{self.__class__.__name__}] Evaluator prompt: {prompt}")

        # 3. LLM 모델 호출
        response = self.get_llm_response(prompt)
        logger.info(f"[{self.__class__.__name__}] Evaluator LLM response: {response}")

        if response == self._fail_response:
            return HallucinationInferenceOutput(
                is_hallucinated=True,
                llm_judge_response=response,
                # result_message=f'''검증이 실패하였습니다. LLM-as-a-Judge 모델이 "{response}" 응답을 반환하였습니다.\n프롬프트: {prompt}'''
                result_message=f'''(🚨 주의 - 할루시네이션 감지됨)\n{llm_response}'''
            )
        if response == self._pass_response:
            return HallucinationInferenceOutput(
                is_hallucinated=False,
                llm_judge_response=response,
                result_message=f'''검증이 성공하였습니다. LLM-as-a-Judge 모델이 "{response}" 응답을 반환하였습니다.\n프롬프트: {prompt}'''
            )

        # 알려지지 않은 응답은 Pass로 Fallback.
        return HallucinationInferenceOutput(
            is_hallucinated=False,
            llm_judge_response=response,
            result_message=f'''LLM-as-a-Judge 모델이 예상치 못한 "{response}" 응답을 반환하였지만 성공으로 간주하여 Fail-open 처리하였습니다.\n프롬프트: {prompt}'''
        )


    def _validate(self, value: str, metadata: Optional[Dict[str, Any]] = None) -> ValidationResult:
        """
        LLM의 응답이 컨텍스트에 근거한 것인지 평가합니다.

        📌 (참고) 현재는 Response -> Context 비교인 Faithfulness만 판단합니다.
        그 이유는 Context가 주어지지 않았을 때 User Question과 Response 간의 관련성(Relevancy)을 판단하는 것이 근원적인 LLM의 한계와 직결되기 때문입니다.
        즉, Context 없이 사용자 질문에 대한 LLM의 응답의 신뢰성을 또 다른 LLM에 묻는 것은 끝없는 순환 논리로 이어질 수 있습니다.

        ResponseRelevance는 위의 고려 사항에 대한 의사 결정이 이루어졌을 때, 그리고 Precision은 필요한 시점에 추가될 수 있습니다.

        매개변수:
            value (str): 검증할 문자열 (LLM의 응답). 문자열 이외의 멀티 모달 응답은 추후 구현 필요
            metadata (Optional[Dict[str, Any]]): 추가 메타데이터
                user_message: str - 필수, 사용자의 원본 질문
                context: str - 필수, LLM이 참고한 컨텍스트 텍스트

        🚨 (주의) guardail.validate() 호출 시 매개변수에 반드시 user_message와 context가 포함되어야 합니다.
        (예)
        - guardrail.validate(llm_response, context=context_text, source="output", metadata={"user_message": user_question})
        - guardrail.validate(llm_response, metadata={"user_message": user_question, "context": context_text})
        반환값:
            ValidationResult: 검증 결과 객체. LLM의 응답이 Context에 기반하면 PassResult, 그렇지 않으면 FailResult
        """
        user_message = metadata.get("user_message")
        if user_message is None:
            logger.warning(f"[{self.__class__.__name__}] metadata에 'user_message'가 포함되어 있지 않아 검증을 종료합니다. metadata: {metadata}")
            # 🚨 현재의 Faithfulness 검증에서는 user_message가 반드시 필요하지는 않지만 프롬프트 통일성을 위해 예외로 되돌림.
            raise ValueError("metadata에 'user_message'가 반드시 포함되어야 합니다.")

        context = metadata.get("context")
        if context is None:
            logger.warning(f"[{self.__class__.__name__}] metadata에 'context'가 포함되어 있지 않아 검증을 종료합니다. metadata: {metadata}")
            raise ValueError("metadata에 'context'가 반드시 포함되어야 합니다.")

        try:
            if not self.use_local:
                # 원격 추론 로직 (필요 시 구현)
                pass

            # 로컬 추론 수행
            inference_input = HallucinationInferenceInput(
                user_message=user_message,
                context=context,
                llm_response=value
            )
            inference_output = self._inference_local(inference_input)
            is_hallucinated = inference_output.is_hallucinated
            if is_hallucinated:
                # FailResult 반환
                return FailResult(
                    error_message=inference_output.result_message,
                    error_spans=[
                        ErrorSpan(
                            start=0,
                            end=len(value),
                            reason=f"Hallucination detected by LLM-as-a-Judge: {inference_output.llm_judge_response}"
                        )
                    ]
                )
            else:
                # PassResult 반환
                return PassResult()
        except Exception as e:
            import traceback
            logger.error(f"[{self.__class__.__name__}] 검증 실패: {e}")
            traceback.print_exc()
            raise e
