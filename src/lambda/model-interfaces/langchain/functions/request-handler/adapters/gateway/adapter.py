"""Gateway adapter for Bifrost Gateway integration."""

import os
import logging
import json
from typing import Any, Dict, Optional, Tuple
import boto3
from botocore.exceptions import ClientError

from adapters.base import ModelAdapter
from .gateway_client import GatewayClient
from .gateway_llm import GatewayLLM
from .providers.bedrock import BedrockProviderHandler
from .providers.openai import OpenAIProviderHandler

logger = logging.getLogger(__name__)


class GatewayAdapter(ModelAdapter):
    """
    Adapter for Bifrost Gateway integration.

    Model ID format: gateway.{provider}.{model_name}
    Examples:
        - gateway.bedrock.claude-3-sonnet
        - gateway.openai.gpt-4
        - gateway.bedrock.anthropic.claude-3-5-sonnet-20241022-v2:0
    """

    def __init__(self, model_id: str, *args, **kwargs):
        """
        Initialize Gateway adapter.

        Args:
            model_id: Model ID in format "gateway.{provider}.{model_name}"
            *args: Additional positional arguments for ModelAdapter
            **kwargs: Additional keyword arguments for ModelAdapter

        Raises:
            ValueError: If model_id format is invalid, provider unsupported,
                       or Gateway not configured
        """
        self.model_id = model_id

        # Parse model_id
        if not model_id.startswith("gateway."):
            raise ValueError("Invalid gateway model ID format: must start with 'gateway.'")

        parts = model_id.split(".", 2)  # Split into at most 3 parts
        if len(parts) < 3:
            raise ValueError(
                "Invalid gateway model ID format: must be 'gateway.{provider}.{model_name}'"
            )

        self.provider = parts[1]
        self.provider_model_name = parts[2]

        # Load Gateway configuration (from env vars or AWS services)
        gateway_url, api_key = self._load_gateway_config()

        if not gateway_url or not api_key:
            raise ValueError(
                "Gateway not configured: BIFROST_GATEWAY_URL and BIFROST_API_KEY "
                "must be available via environment variables or AWS services"
            )

        # Initialize gateway client
        self.gateway_client = GatewayClient(gateway_url=gateway_url, api_key=api_key)

        # Get provider handler
        self.provider_handler = self._get_provider_handler()

        logger.info(
            f"Initialized GatewayAdapter: provider={self.provider}, "
            f"model={self.provider_model_name}"
        )

        # Call parent __init__
        super().__init__(*args, **kwargs)

    def _load_gateway_config(self) -> Tuple[Optional[str], Optional[str]]:
        """
        Load Gateway configuration from environment variables or AWS services.

        Priority:
        1. Environment variables (BIFROST_GATEWAY_URL, BIFROST_API_KEY)
        2. SSM Parameter Store + Secrets Manager (runtime lookup)

        Returns:
            Tuple of (gateway_url, api_key)
        """
        gateway_url = os.getenv("BIFROST_GATEWAY_URL")
        api_key = os.getenv("BIFROST_API_KEY")

        # If both are set via environment, use them
        if gateway_url and api_key:
            logger.info("Using Gateway config from environment variables")
            return gateway_url, api_key

        # Try loading from AWS services
        try:
            region = os.getenv("AWS_REGION", "ap-northeast-2")

            # Load gateway URL from SSM Parameter Store
            if not gateway_url:
                ssm = boto3.client("ssm", region_name=region)
                try:
                    response = ssm.get_parameter(Name="/axonmastery/bifrost/gateway-url")
                    gateway_url = response["Parameter"]["Value"]
                    logger.info("Loaded Gateway URL from SSM Parameter Store")
                except ClientError as e:
                    logger.warning(f"Failed to load Gateway URL from SSM: {e}")

            # Load API key from Secrets Manager
            if not api_key:
                api_keys_secret_arn = os.getenv("API_KEYS_SECRETS_ARN")
                if api_keys_secret_arn:
                    secrets = boto3.client("secretsmanager", region_name=region)
                    try:
                        response = secrets.get_secret_value(SecretId=api_keys_secret_arn)
                        secret_data = json.loads(response["SecretString"])
                        api_key = secret_data.get("BIFROST_API_KEY")
                        if api_key:
                            logger.info("Loaded Gateway API key from Secrets Manager")
                        else:
                            logger.warning("BIFROST_API_KEY not found in Secrets Manager")
                    except ClientError as e:
                        logger.warning(f"Failed to load API key from Secrets Manager: {e}")

        except Exception as e:
            logger.error(f"Error loading Gateway config from AWS services: {e}")

        return gateway_url, api_key

    def _get_provider_handler(self):
        """
        Get provider-specific handler.

        Returns:
            Provider handler instance

        Raises:
            ValueError: If provider is unsupported
        """
        if self.provider == "bedrock":
            return BedrockProviderHandler()
        elif self.provider == "openai":
            return OpenAIProviderHandler()
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

    def should_call_apply_bedrock_guardrails(self) -> bool:
        """
        Gateway adapter does not use Bedrock guardrails.

        Guardrails should be configured in the Bifrost Gateway itself,
        not in the Lambda adapter layer.

        Returns:
            Always False for Gateway adapter
        """
        return False

    def get_condense_question_prompt(self, custom_prompt=None):
        """
        RAG 전용: 대화 히스토리를 고려한 standalone 질문 생성 프롬프트.

        LangChain의 create_history_aware_retriever가 기대하는 형식에 맞춰
        input_variables를 명시적으로 설정합니다.

        Args:
            custom_prompt: 사용자 정의 프롬프트 (사용되지 않음)

        Returns:
            PromptTemplate with input_variables=["input", "chat_history"]
        """
        from langchain.prompts.prompt import PromptTemplate

        # 한국어 프롬프트 사용
        template = """다음은 대화 히스토리와 후속 질문입니다. 후속 질문을 독립적인 질문으로 재구성하세요.

대화 히스토리: {chat_history}
후속 질문: {input}
독립적인 질문:"""

        return PromptTemplate(
            input_variables=["input", "chat_history"],
            template=template
        )

    def get_qa_prompt(self, custom_prompt=None):
        """
        RAG 전용: 검색된 문서를 기반으로 질문에 답변하는 프롬프트.

        LangChain의 create_stuff_documents_chain이 기대하는 형식에 맞춰
        'input' 변수를 사용합니다 ('question'이 아님).

        Args:
            custom_prompt: 사용자 정의 프롬프트 (선택사항)

        Returns:
            ChatPromptTemplate with input variables ["input", "context", "chat_history"]
        """
        from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

        if custom_prompt:
            qa_system_prompt_with_context = custom_prompt + "\n\n{context}"
        else:
            # 기본 한국어 QA 프롬프트
            qa_system_prompt = """다음 문맥을 사용하여 질문에 답변하세요. 답을 모르면 모른다고 말하고, 답을 지어내지 마세요."""
            qa_system_prompt_with_context = qa_system_prompt + "\n\n{context}"
            logger.info(
                f"Generating QA prompt template with: {qa_system_prompt_with_context}"
            )

        # ChatPromptTemplate 생성 ('input' 변수 사용)
        chat_prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", qa_system_prompt_with_context),
                MessagesPlaceholder("chat_history"),
                ("human", "{input}"),
            ]
        )

        logger.debug(f"ChatPromptTemplate messages: {chat_prompt_template.messages}")

        return chat_prompt_template

    def get_llm(self, model_kwargs: Dict[str, Any] = None):
        """
        Create LangChain LLM instance.

        Args:
            model_kwargs: Additional model parameters

        Returns:
            GatewayLLM instance
        """
        # Merge model_kwargs
        merged_kwargs = {**self.model_kwargs, **(model_kwargs or {})}

        return GatewayLLM(
            gateway_client=self.gateway_client,
            provider_handler=self.provider_handler,
            model_id=self.provider_model_name,
            provider=self.provider,
            model_kwargs=merged_kwargs,
            callbacks=[self.callback_handler],
        )
