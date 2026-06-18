"""Bedrock provider handler for Gateway adapter."""

import json
import logging
from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage

from .base import BaseProviderHandler

logger = logging.getLogger(__name__)


class BedrockProviderHandler(BaseProviderHandler):
    """Handler for Bedrock Converse API format."""

    def build_request(self, messages: List[Dict], model_kwargs: Dict) -> Dict[str, Any]:
        """
        Convert LangChain messages to Bedrock Converse API format.

        Example input:
            messages = [{"role": "user", "content": "Hello"}]
            model_kwargs = {"temperature": 0.7, "max_tokens": 1000}

        Example output:
            {
                "messages": [{"role": "user", "content": [{"text": "Hello"}]}],
                "inferenceConfig": {"temperature": 0.7, "maxTokens": 1000}
            }

        Args:
            messages: List of message dictionaries with role and content.
            model_kwargs: Additional model parameters like temperature, max_tokens, etc.

        Returns:
            Dict containing Bedrock Converse API formatted request.
        """
        # Convert messages to Bedrock format
        bedrock_messages = []
        for msg in messages:
            content = msg.get("content", "")
            role = msg.get("role", "user")

            # Convert content to list format
            if isinstance(content, str):
                content_blocks = [{"text": content}]
            elif isinstance(content, list):
                content_blocks = content
            else:
                content_blocks = [{"text": str(content)}]

            bedrock_messages.append({
                "role": role,
                "content": content_blocks
            })

        # Build inference config
        inference_config = {}
        if "temperature" in model_kwargs:
            inference_config["temperature"] = model_kwargs["temperature"]
        if "max_tokens" in model_kwargs:
            inference_config["maxTokens"] = model_kwargs["max_tokens"]
        if "top_p" in model_kwargs:
            inference_config["topP"] = model_kwargs["top_p"]

        request_body = {
            "messages": bedrock_messages
        }

        if inference_config:
            request_body["inferenceConfig"] = inference_config

        # Add system prompt if present
        if "system" in model_kwargs:
            request_body["system"] = [{"text": model_kwargs["system"]}]

        return request_body

    def parse_response(self, response: Dict[str, Any]) -> AIMessage:
        """
        Parse Bedrock Converse API response.

        Example input:
            {
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [{"text": "Hello there!"}]
                    }
                },
                "usage": {
                    "inputTokens": 10,
                    "outputTokens": 5,
                    "totalTokens": 15
                }
            }

        Args:
            response: Raw Bedrock Converse API response.

        Returns:
            AIMessage with extracted content and usage metadata.
        """
        output = response.get("output", {})
        message = output.get("message", {})
        content_blocks = message.get("content", [])

        # Extract text content
        text_content = ""
        for block in content_blocks:
            if "text" in block:
                text_content += block["text"]

        # Extract usage metadata
        usage = response.get("usage", {})
        usage_metadata = {
            "input_tokens": usage.get("inputTokens", 0),
            "output_tokens": usage.get("outputTokens", 0),
            "total_tokens": usage.get("totalTokens", 0)
        }

        return AIMessage(
            content=text_content,
            usage_metadata=usage_metadata
        )

    def parse_stream_chunk(self, chunk_line) -> Optional[str]:
        """
        Parse Bedrock streaming chunk.

        Supports two formats:
        1. SSE format: data: {"contentBlockDelta":{"delta":{"text":"Hello"},"contentBlockIndex":0}}
        2. Binary event stream format: :message-type\x07\x00\x05event{"delta":{"text":"Hello"},"contentBlockIndex":0}[CRC]

        Args:
            chunk_line: Single line from Bedrock streaming response (bytes or str).

        Returns:
            Extracted text from this chunk, or None if no text content.
        """
        if not chunk_line:
            return None

        # bytes를 str로 변환 (바이너리 이벤트 스트림 처리)
        if isinstance(chunk_line, bytes):
            # 먼저 Latin-1로 디코딩 (모든 바이트 허용, 구조 파악용)
            chunk_str = chunk_line.decode("latin-1")
            is_binary_stream = True
        else:
            chunk_str = chunk_line
            is_binary_stream = False

        logger.debug(f"Raw chunk: {chunk_str[:200] if len(chunk_str) > 200 else chunk_str}")

        # SSE 형식 처리 (data: 프리픽스가 있는 경우)
        if chunk_str.startswith("data: "):
            data_str = chunk_str[6:].strip()  # Remove "data: " prefix

            if data_str == "[DONE]":
                logger.debug("Received [DONE] marker")
                return None

            try:
                data = json.loads(data_str)

                # Extract text delta
                content_block_delta = data.get("contentBlockDelta", {})
                delta = content_block_delta.get("delta", {})
                text = delta.get("text", "")

                if text:
                    logger.debug(f"Extracted text from SSE: {text[:50]}")
                return text if text else None

            except json.JSONDecodeError as e:
                logger.warning(f"JSON decode error in SSE chunk: {e}, data: {data_str[:100]}")
                return None

        # 바이너리 이벤트 스트림 형식 처리 (AWS event stream format)
        # 형식: :message-type\x07\x00\x05event{JSON}[CRC bytes]
        if is_binary_stream and isinstance(chunk_line, bytes):
            try:
                # messageStop 이벤트 감지
                if b":event-type" in chunk_line and b"messageStop" in chunk_line:
                    logger.info("Received messageStop event")
                    return None

                # JSON 시작과 끝 찾기 (bytes에서)
                json_start = chunk_line.find(b"{")
                if json_start == -1:
                    logger.debug("No JSON found in binary event stream chunk")
                    return None

                # JSON 끝 찾기
                json_end = chunk_line.rfind(b"}")
                if json_end == -1 or json_end <= json_start:
                    logger.debug("No valid JSON end found")
                    return None

                # JSON 부분을 UTF-8로 디코딩
                json_bytes = chunk_line[json_start:json_end + 1]
                json_str = json_bytes.decode("utf-8")
                logger.debug(f"Extracted JSON from binary stream: {json_str[:200]}")

                data = json.loads(json_str)

                # Extract text from delta (binary event stream format)
                delta = data.get("delta", {})
                text = delta.get("text", "")

                if text:
                    logger.info(f"Extracted text from binary event stream: {text}")
                    return text

                return None

            except UnicodeDecodeError as e:
                logger.warning(f"UTF-8 decode error in JSON part: {e}")
                return None
            except json.JSONDecodeError as e:
                logger.debug(f"JSON decode error in binary event stream chunk: {e}")
                return None
            except Exception as e:
                logger.debug(f"Unexpected error parsing binary event stream chunk: {e}")
                return None

        return None
