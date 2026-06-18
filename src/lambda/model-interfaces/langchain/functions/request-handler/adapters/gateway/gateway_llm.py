"""LangChain LLM wrapper for Gateway adapter."""

from typing import Any, Dict, Iterator, List, Optional
from pydantic import SkipValidation
from langchain.chat_models.base import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from .gateway_client import GatewayClient
from .providers.base import BaseProviderHandler


class GatewayLLM(BaseChatModel):
    """LangChain LLM wrapper for Gateway."""

    gateway_client: SkipValidation[GatewayClient]
    provider_handler: SkipValidation[BaseProviderHandler]
    model_id: str
    provider: str
    model_kwargs: Dict[str, Any]

    class Config:
        arbitrary_types_allowed = True

    @property
    def _llm_type(self) -> str:
        """Return LLM type identifier."""
        return f"gateway-{self.provider}"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any
    ) -> ChatResult:
        """
        Non-streaming generation.

        Args:
            messages: List of LangChain messages
            stop: Stop sequences (not implemented)
            run_manager: Callback run manager
            **kwargs: Additional arguments

        Returns:
            ChatResult with generated message
        """
        # Convert LangChain messages to dict format
        message_dicts = [
            {"role": msg.type if msg.type != "ai" else "assistant", "content": msg.content}
            for msg in messages
        ]

        # Build provider-specific request
        request_body = self.provider_handler.build_request(message_dicts, self.model_kwargs)

        # Call Gateway
        if self.provider == "bedrock":
            response = self.gateway_client.invoke_bedrock_converse(self.model_id, request_body)
        elif self.provider == "openai":
            response = self.gateway_client.invoke_openai_chat(request_body, streaming=False)
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        # Parse response
        ai_message = self.provider_handler.parse_response(response)

        # Return ChatResult
        generation = ChatGeneration(message=ai_message)
        return ChatResult(generations=[generation])

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any
    ) -> Iterator[ChatGenerationChunk]:
        """
        Streaming generation.

        Args:
            messages: List of LangChain messages
            stop: Stop sequences (not implemented)
            run_manager: Callback run manager
            **kwargs: Additional arguments

        Yields:
            ChatGenerationChunk for each chunk
        """
        # Convert messages
        message_dicts = [
            {"role": msg.type if msg.type != "ai" else "assistant", "content": msg.content}
            for msg in messages
        ]

        # Build request with streaming enabled
        model_kwargs_with_stream = {**self.model_kwargs, "streaming": True}
        request_body = self.provider_handler.build_request(message_dicts, model_kwargs_with_stream)

        # Call Gateway streaming endpoint
        if self.provider == "bedrock":
            stream_response = self.gateway_client.invoke_bedrock_converse_stream(
                self.model_id, request_body
            )
        elif self.provider == "openai":
            stream_response = self.gateway_client.invoke_openai_chat(
                request_body, streaming=True
            )
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        # 스트림 응답 디버깅을 위한 로깅 추가
        import logging
        logger = logging.getLogger(__name__)

        logger.info(f"Stream response status: {stream_response.status_code}")
        logger.info(f"Stream response headers: {dict(stream_response.headers)}")
        logger.info(f"Stream response encoding: {stream_response.encoding}")

        # iter_lines 진입 전 로깅
        logger.info("Starting to iterate over stream lines...")
        line_count = 0

        # Parse and yield chunks
        for line in stream_response.iter_lines():
            line_count += 1
            logger.debug(f"Received line #{line_count}")

            if not line:
                logger.debug(f"Line #{line_count} is empty, skipping")
                continue

            # 바이너리 이벤트 스트림은 bytes를 그대로 provider에 전달
            # provider가 UTF-8 디코딩을 처리
            if isinstance(line, bytes):
                logger.debug(f"Line #{line_count} is bytes, length: {len(line)}")
                result = self.provider_handler.parse_stream_chunk(line)
            else:
                logger.debug(f"Line #{line_count} is string, length: {len(line)}")
                result = self.provider_handler.parse_stream_chunk(line)

            # result는 (text, is_final) 튜플 또는 text만 반환
            if result:
                if isinstance(result, tuple):
                    text, is_final = result
                    if text:
                        logger.debug(f"Extracted text from line #{line_count}: {text[:50]}")
                        # base.py의 스트리밍 로직이 기대하는 형식: content는 [{"text": "..."}] 리스트
                        chunk = AIMessageChunk(content=[{"text": text}])
                        yield ChatGenerationChunk(message=chunk)
                    if is_final:
                        logger.info("Received final chunk marker")
                        # LangChain은 자동으로 스트림 종료를 감지하므로 별도 처리 불필요
                else:
                    # 하위 호환성: text만 반환하는 경우
                    text = result
                    logger.debug(f"Extracted text from line #{line_count}: {text[:50]}")
                    # base.py의 스트리밍 로직이 기대하는 형식: content는 [{"text": "..."}] 리스트
                    chunk = AIMessageChunk(content=[{"text": text}])
                    yield ChatGenerationChunk(message=chunk)

        logger.info(f"Finished iterating stream lines. Total lines processed: {line_count}")
