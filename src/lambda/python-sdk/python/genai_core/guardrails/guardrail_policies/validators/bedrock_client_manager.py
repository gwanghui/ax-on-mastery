"""
Bedrock 클라이언트 싱글톤 매니저

모든 validator에서 공통으로 사용할 Bedrock 클라이언트를 싱글톤 패턴으로 관리합니다.
리소스 효율성을 위해 클라이언트 인스턴스를 재사용합니다.
"""
import logging
from typing import Dict, Optional
from threading import Lock

from botocore.exceptions import ClientError
from genai_core.clients import get_bedrock_client
from langchain_aws import ChatBedrockConverse
from genai_core.guardrails.utils.resiliency import (
    log_after_retry,
    ThrottlingException
)
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
    retry_if_exception_type
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class BedrockClientManager:
    """Bedrock 클라이언트를 싱글톤 패턴으로 관리하는 매니저"""

    _instance: Optional['BedrockClientManager'] = None
    _lock = Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if not getattr(self, '_initialized', False):
            self._bedrock_client = None
            self._chat_models: Dict[str, ChatBedrockConverse] = {}
            self._models_lock = Lock()
            self._initialized = True
            logger.info("BedrockClientManager 초기화 완료")

    def get_bedrock_client(self):
        """Bedrock 클라이언트 인스턴스를 반환 (싱글톤)"""
        if self._bedrock_client is None:
            with self._lock:
                if self._bedrock_client is None:
                    self._bedrock_client = get_bedrock_client()
                    logger.info("Bedrock 클라이언트 생성 완료")
        return self._bedrock_client

    def get_singleton_chat_model(self, model_name: str, temperature: float = 0.0, top_p: float = 0.1, max_tokens: int = 4096, top_k: int = 100) -> ChatBedrockConverse:
        """ChatBedrockConverse 모델 인스턴스를 반환 (모델별 캐싱)"""
        model_key = f"{model_name}_{temperature}_{top_p}_{max_tokens}_{top_k}"

        if model_key not in self._chat_models:
            with self._models_lock:
                if model_key not in self._chat_models:
                    bedrock_client = self.get_bedrock_client()
                    self._chat_models[model_key] = ChatBedrockConverse(
                        client=bedrock_client,
                        model=model_name,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        top_p=top_p,
                        additional_model_request_fields={
                            "top_k": top_k
                        }
                    )
                    logger.info(f"ChatBedrockConverse 모델 생성 완료: {model_key}")

        return self._chat_models[model_key]

    def clear_cache(self):
        """캐시된 모델들을 정리 (테스트나 메모리 정리 목적)"""
        with self._models_lock:
            self._chat_models.clear()
            logger.info("ChatBedrockConverse 모델 캐시 정리 완료")

# 편의를 위한 전역 함수들
def get_singleton_bedrock_client():
    """싱글톤 Bedrock 클라이언트를 반환"""
    return BedrockClientManager().get_bedrock_client()

def get_singleton_chat_model(model_name: str, temperature: float = 0.0, top_p: float = 0.1, max_tokens: int = 4096, top_k: int = 100) -> ChatBedrockConverse:
    """싱글톤 ChatBedrockConverse 모델을 반환"""
    return BedrockClientManager().get_singleton_chat_model(model_name, temperature, top_p, max_tokens, top_k)

def get_chat_model(model_name: str, temperature: float = 0.0, top_p: float = 0.1, max_tokens: int = 4096, top_k: int = 100) -> ChatBedrockConverse:
    """새로운 ChatBedrockConverse 모델 인스턴스를 생성하여 반환"""
    bedrock_client = get_singleton_bedrock_client()
    return ChatBedrockConverse(
        client=bedrock_client,
        model=model_name,
        temperature=temperature,
        max_tokens=max_tokens,
        top_p=top_p,
        additional_model_request_fields={
            "top_k": top_k
        }
    )

@retry(
    stop=stop_after_attempt(20),
    wait=wait_exponential(multiplier=1, min=4, max=120),
    retry=retry_if_exception_type(ThrottlingException),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    after=log_after_retry
)
def get_llm_response(model, messages) -> str:
    """LLM 모델을 호출하여 응답을 얻습니다.
    매개변수:
        model: 모델 인스턴스 (현재는 ChatBedrockConverse 타입만 지원)
        message: LLM 모델에 전달할 프롬프트.
    반환값:
        str: LLM 모델의 응답 문자열.
    """
    import inspect
    caller = inspect.stack()[1].function
    caller_class = inspect.stack()[1].frame.f_locals.get('self', {}).__class__.__name__ if 'self' in inspect.stack()[1].frame.f_locals else 'Unknown'
    caller_info = f"{caller_class}.{caller}" if caller_class != 'Unknown' else caller

    # LLM 모델 호출
    # 공백을 제거하고 소문자로 변환
    try:
        response = model.invoke(messages)
        logger.info(f"[{caller}] LLM response: {response}")
        return response
    except ClientError as e:
        if e.response['Error']['Code'] == 'ThrottlingException':
            logger.warning(f"[{caller}] ThrottlingException encountered: {e}")
            raise ThrottlingException from e
        else:
            logger.error(f"[{caller}] ClientError: {e}")
            raise e
    except Exception as e:
        if 'ThrottlingException' in str(e):
            logger.warning(f"[{caller}] ThrottlingException encountered: {e}")
            raise ThrottlingException from e
        else:
            logger.error(f"[{caller}] Error calling LLM model: {e}")
            raise e
