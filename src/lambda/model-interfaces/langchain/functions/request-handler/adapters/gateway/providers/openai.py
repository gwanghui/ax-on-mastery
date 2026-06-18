"""OpenAI provider handler for Gateway adapter."""

import json
import logging
from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage

from .base import BaseProviderHandler

logger = logging.getLogger(__name__)


class OpenAIProviderHandler(BaseProviderHandler):
    """Handler for OpenAI Chat Completions API format."""

    def build_request(self, messages: List[Dict], model_kwargs: Dict) -> Dict[str, Any]:
        """
        Convert LangChain messages to OpenAI API format.

        Example input:
            messages = [{"role": "user", "content": "Hello"}]
            model_kwargs = {"temperature": 0.7, "max_tokens": 1000, "streaming": True}

        Example output:
            {
                "messages": [{"role": "user", "content": "Hello"}],
                "temperature": 0.7,
                "max_tokens": 1000,
                "stream": true
            }

        Args:
            messages: List of message dictionaries with role and content.
            model_kwargs: Additional model parameters like temperature, max_tokens, etc.

        Returns:
            Dict containing OpenAI API formatted request.
        """
        # OpenAI format is already close to LangChain format
        request_body = {
            "messages": messages
        }

        # Add model parameters
        if "temperature" in model_kwargs:
            request_body["temperature"] = model_kwargs["temperature"]
        if "max_tokens" in model_kwargs:
            request_body["max_tokens"] = model_kwargs["max_tokens"]
        if "top_p" in model_kwargs:
            request_body["top_p"] = model_kwargs["top_p"]
        if "streaming" in model_kwargs:
            request_body["stream"] = model_kwargs["streaming"]

        return request_body

    def parse_response(self, response: Dict[str, Any]) -> AIMessage:
        """
        Parse OpenAI API response.

        Example input:
            {
                "choices": [{
                    "message": {
                        "role": "assistant",
                        "content": "Hello there!"
                    }
                }],
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 5,
                    "total_tokens": 15
                }
            }

        Args:
            response: Raw OpenAI API response.

        Returns:
            AIMessage with extracted content and usage metadata.
        """
        choices = response.get("choices", [])
        if not choices:
            raise ValueError("Empty response from OpenAI API")

        message = choices[0].get("message", {})
        content = message.get("content", "")

        # Extract usage metadata
        usage = response.get("usage", {})
        usage_metadata = {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0)
        }

        return AIMessage(
            content=content,
            usage_metadata=usage_metadata
        )

    def parse_stream_chunk(self, chunk_line: str) -> Optional[str]:
        """
        Parse OpenAI streaming chunk.

        Example chunk format:
            data: {"choices":[{"delta":{"content":"Hello"}}]}
            data: [DONE]

        Args:
            chunk_line: Single line from OpenAI streaming response.

        Returns:
            Extracted text from this chunk, or None if no text content.
        """
        if not chunk_line or not chunk_line.startswith("data: "):
            return None

        data_str = chunk_line[6:].strip()  # Remove "data: " prefix

        if data_str == "[DONE]":
            return None

        try:
            data = json.loads(data_str)

            choices = data.get("choices", [])
            if not choices:
                return None

            delta = choices[0].get("delta", {})
            content = delta.get("content", "")

            return content if content else None

        except json.JSONDecodeError:
            logger.warning(f"Failed to parse stream chunk: {chunk_line}")
            return None
