"""
Recursive chunking strategy implementation.
"""
from typing import List, Any, Dict, Union
from langchain_text_splitters import RecursiveCharacterTextSplitter
from .base import ChunkingStrategy

class RecursiveChunkingStrategy(ChunkingStrategy):
    """
    Implements recursive character text splitting strategy.
    """

    @classmethod
    def get_strategy_name(cls) -> str:
        return "recursive"

    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        """
        Return the display name of the strategy based on locale.
        """
        return "재귀적 (Recursive)" if locale == "ko" else "Recursive Chunking"

    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        return "문서의 내용을 재귀적으로 분할하여 각 청크가 최대 길이를 초과하지 않도록 합니다." if locale == "ko" else \
            "Recursively splits document content to ensure each chunk does not exceed the maximum length."

    @classmethod
    def get_priority(cls) -> int:
        """Return the display priority of the strategy (lower number = higher priority)."""
        return 1

    @classmethod
    def get_target_parsing_strategies(cls) -> List[str]:
        """
        Return the list of target parsing strategies that this chunking strategy supports.

        Returns:
            List of target parsing strategy names
        """
        return ["default", "custom_pdf"]

    @classmethod
    def get_parameters_spec(cls, locale: str = "ko") -> List[dict]:
        """
        Return the specification of parameters that this strategy accepts.

        Returns:
            List of parameter specifications, each containing:
            - name: Parameter name
            - display_name: Display name of the parameter (localized)
            - type: Parameter type (int)
            - description: Parameter description (localized)
            - required: Whether the parameter is required
            - show: Whether to show this parameter in the UI
            - default: Default value (if any). (Note) Set as string regardless of type for consistency.
            - min: Minimum value (for numeric types)
            - max: Maximum value (for numeric types)
        """
        return [
            {
                "name": "chunk_size",
                "display_name": "청크 크기" if locale == "ko" else "Chunk Size",
                "type": "int",
                "description": "각 청크의 최대 크기입니다." if locale == "ko" else "Maximum size of each chunk",
                "required": True,
                "show": True,
                "default": "1000",
                "min": 100,
                "max": 10000
            },
            {
                "name": "chunk_overlap",
                "display_name": "청크 중첩 크기" if locale == "ko" else "Chunk Overlap Size",
                "type": "int",
                "description": "청크 간의 중첩 크기이며, 청크 경계에 걸치는 문장의 의미를 유지하도록 도와줍니다." if locale == "ko" else "Overlap between chunks, which helps maintain the meaning of sentences that span chunk boundaries.",
                "required": True,
                "show": True,
                "default": "200",
                "min": 0,
                "max": 2000
            }
        ]

    @staticmethod
    def split_text(content: Union[str, Any], **kwargs) -> List[str] | Dict[str, Any] | List[Any]:
        """
        Split text content using recursive character text splitter.

        Args:
            content: The content to split (str or RagXParseResult)
            **kwargs: May include:
                chunk_size: Maximum size of each chunk
                chunk_overlap: Overlap between chunks

        Returns:
            List[str]: List of text chunks - Recursive, Semantic chunking strategy
            Dict[str, Any]: Dictionary of additional information - Hierarchical chunking strategy
            List[Any]: List of Chunk objects - RAG-X chunking strategy or others
        """
        # Handle different content types
        if isinstance(content, str):
            text_content = content
        else:
            # Handle RagXParseResult or other custom types
            from genai_core.parsing.parsers.ragx_loader import RagXParseResult
            if isinstance(content, RagXParseResult):
                text_content = content.markdown_content
            else:
                # Fallback: convert to string
                text_content = str(content)

        chunk_size = int(kwargs.get('chunk_size', 1000))
        chunk_overlap = int(kwargs.get('chunk_overlap', 200))

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len
        )

        text_data = text_splitter.split_text(text_content)
        # Replace null bytes with replacement character
        text_data = [text.replace("\x00", "\uFFFD") for text in text_data]

        return text_data
