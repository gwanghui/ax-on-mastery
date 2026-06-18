"""Base provider handler for Gateway adapter.

Defines the interface that all provider-specific handlers must implement.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from langchain_core.messages import AIMessage


class BaseProviderHandler(ABC):
    """Abstract base class for provider-specific handlers."""

    @abstractmethod
    def build_request(
        self, messages: List[Dict[str, Any]], model_kwargs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Build provider-specific request payload.

        Args:
            messages: List of message dictionaries
            model_kwargs: Additional model parameters

        Returns:
            Provider-specific request payload
        """
        ...

    @abstractmethod
    def parse_response(self, response: Dict[str, Any]) -> AIMessage:
        """
        Parse provider response to extract AIMessage with usage metadata.

        Args:
            response: Raw provider response

        Returns:
            AIMessage with content and usage metadata
        """
        ...

    @abstractmethod
    def parse_stream_chunk(self, chunk_line: str) -> Optional[str]:
        """
        Parse streaming response chunk (SSE format) to extract delta text.

        Args:
            chunk_line: Single line from SSE stream (e.g., "data: {...}")

        Returns:
            Delta text from this chunk, or None if no text or invalid
        """
        ...
