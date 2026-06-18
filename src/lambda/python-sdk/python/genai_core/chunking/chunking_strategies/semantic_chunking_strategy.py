"""
Semantic chunking strategy implementation.

(2025-06-07) KSH: LangChain의 SemanticChunker를 상속받아 최대 청크 길이를 설정할 수 있는 커스텀 시맨틱 청크 분할기
현재는 단순한 Stop Words 기반의 문장 분할을 사용하고 있으며, 필요에 따라 더 정교한 문장 분할 로직을 추가할 수 있음.
"""

import re
from typing import List, Optional, Dict, Any, Union

from langchain_core.embeddings import Embeddings
from langchain_aws import BedrockEmbeddings
from langchain_experimental.text_splitter import SemanticChunker, BreakpointThresholdType
from langchain_text_splitters import RecursiveCharacterTextSplitter

import genai_core.clients
from .base import ChunkingStrategy

# Sentence splitter regex for text processing.
# This is the same as what LangChain's `SemanticChunker` uses by default.
#
# Positive lookbehind assertion that matches one or more whitespace characters,
# that come immediately after sentence-ending punctuation.
SENTENCE_SPLITTER_REGEX = r"(?<=[.?!])\s+"
MAX_INPUT_TOKENS = 8192  # Amazon Titan Embedding
MAX_SENTENCE_CHARS = MAX_INPUT_TOKENS // 8


class SemanticChunkerBedrockEmbeddings:
    """
    Wrapper for Bedrock embeddings to use with semantic chunker.
    """
    def __init__(self, model: str = "amazon.titan-embed-text-v2:0"):
        super().__init__()
        self.model = model
        self.bedrock_client = genai_core.clients.get_bedrock_client()
        self.bedrock_embeddings = BedrockEmbeddings(
            client=self.bedrock_client,
            model_id=model
        )


class SemanticChunkerWithMaxChunkLength(SemanticChunker):
    """
    Custom semantic chunker with maximum chunk length support.
    """
    def __init__(
            self,
            embeddings: Embeddings,
            add_start_index: bool = False,
            breakpoint_threshold_type: BreakpointThresholdType = "percentile",
            breakpoint_threshold_amount: Optional[float] = None,
            number_of_chunks: Optional[int] = None,
            max_chunk_length: Optional[int] = None,
            chunk_overlap: Optional[int] = None,
            separators: Optional[List[str]] = None
    ):
        super().__init__(
            embeddings=embeddings,
            add_start_index=add_start_index,
            breakpoint_threshold_type=breakpoint_threshold_type,
            breakpoint_threshold_amount=breakpoint_threshold_amount,
            number_of_chunks=number_of_chunks,
        )
        self.max_chunk_length = max_chunk_length if max_chunk_length else 1000
        # Set chunk_overlap to 10% of max_chunk_length if not provided
        self.chunk_overlap = chunk_overlap if chunk_overlap else int(self.max_chunk_length * 0.1)
        self.separators = separators if separators else ["\n\n", "\n", ".", " ", ""]

    def split_text(
            self,
            text: str,
    ) -> List[str]:
        chunks = super().split_text(text)

        if not self.max_chunk_length:
            return chunks

        # Modify chunk creation with max_chunk_length check
        final_chunks = []
        for chunk in chunks:
            if len(chunk) > self.max_chunk_length:
                final_chunks.extend(self.split_chunk_by_length(chunk))
            else:
                final_chunks.append(chunk)

        return final_chunks

    def split_chunk_by_length(self, chunk: str) -> List[str]:
        # Use RecursiveCharacterTextSplitter for sub-chunking
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.max_chunk_length,
            chunk_overlap=self.chunk_overlap,
            length_function=len,
            separators=self.separators
        )

        # Perform recursive splitting
        sub_chunks = text_splitter.split_text(chunk)
        return sub_chunks


class SemanticChunkingStrategy(ChunkingStrategy):
    """
    Implements semantic text splitting strategy.
    """

    @classmethod
    def get_strategy_name(cls) -> str:
        return "semantic"

    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        """
        Return the display name of the strategy based on locale.
        """
        return "의미 기반 (Semantic)" if locale == "ko" else "Semantic Chunking"

    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        return (
            "문서의 내용을 의미적으로 분할합니다. 이 방법은 문서의 의미를 유지하면서도 청크의 크기를 조절할 수 있습니다."
            if locale == "ko" else
            "Semantically splits the content of the document. This method allows you to adjust the chunk size while maintaining the semantic meaning of the document."
        )

    @classmethod
    def get_priority(cls) -> int:
        """Return the display priority of the strategy (lower number = higher priority)."""
        return 2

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
                "name": "breakpoint_threshold_amount",
                "display_name": "분할 임계값 (백분위)" if locale == "ko" else "Semantic Breakpoint Threshold (Percentile)",
                "type": "float",
                "description": "분할 임계값은 청크 분할을 위한 의미적 유사도 기준값입니다. 낮은 값은 더 많은 분할을, 높은 값은 더 많은 문맥을 유지합니다 (기본값: 93)." if locale == "ko" else "The breakpoint threshold is the semantic similarity threshold for chunk division. Lower values result in more splits, while higher values maintain more context (default: 93).",
                "required": True,
                "show": True,
                "default": "92.0",
                "min": 0.0,
                "max": 100.0
            },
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
                "description": "청크 간의 중첩 크기입니다." if locale == "ko" else "Overlap between chunks",
                "required": True,
                "show": True,
                "default": "100",
                "min": 0,
                "max": 1000
            },
            {
                "name": "embedding_model",
                "display_name": "임베딩 모델" if locale == "ko" else "Embedding Model",
                "type": "string",
                "description": "의미적 유사도를 위해 사용할 임베딩 모델 (현재는 예약됨; 일반적으로 Amazon Titan Embed Text v2 사용)" if locale == "ko" else "Embedding model to use for semantic similarity (reserved for now; usually Amazon Titan Embed Text v2)",
                "required": False,
                "show": False,
                "default": "amazon.titan-embed-text-v2:0",
            }
        ]

    @staticmethod
    def split_text(content: Union[str, Any], **kwargs) -> List[str] | Dict[str, Any] | List[Any]:
        """
        Split text content using semantic chunker.

        Args:
            content: The content to split (str or RagXParseResult)
            **kwargs: May include:
                chunk_size: Maximum size of each chunk
                chunk_overlap: Overlap between chunks
                breakpoint_threshold_amount: Semantic similarity threshold percentile for chunk splitting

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
        chunk_overlap = int(kwargs.get('chunk_overlap', 100))
        breakpoint_threshold_amount = float(kwargs.get('breakpoint_threshold_amount', 93.0))

        # print(f"Using Semantic Chunker with breakpoint threshold amount: {breakpoint_threshold_amount}")

        langchain_bedrock_embeddings = SemanticChunkerBedrockEmbeddings()
        text_splitter = SemanticChunkerWithMaxChunkLength(
            embeddings=langchain_bedrock_embeddings.bedrock_embeddings,
            breakpoint_threshold_amount=breakpoint_threshold_amount,
            max_chunk_length=chunk_size,
            chunk_overlap=chunk_overlap
        )

        # ------------------------------------------------------------

        # LangChain의 `SemanticChunker`는 텍스트를 문장 단위로 나누어서 처리하므로,
        # 마침표가 없는 성격의 문서(e.g. 재무제표)는 나뉜 문장이 Titan Embedding 모델의 최대 토큰 수(8192)를 넘어가는 경우가 발생함.
        # 따라서 너무 긴 문장의 경우 임의적으로 마침표와 공백을 삽입함.

        _list_1 = re.split(SENTENCE_SPLITTER_REGEX, text_content)
        _list_2 = []
        for _sentence in _list_1:
            if len(_sentence) > MAX_SENTENCE_CHARS:
                denominator = MAX_SENTENCE_CHARS - 1  # -1 for period
                split_count = (len(_sentence) // denominator) + 1
                for i in range(split_count):
                    _list_2.append(
                        _sentence[i * denominator : (i + 1) * denominator] + '.'
                    )
            else:
                _list_2.append(_sentence)
        text_content = ' '.join(_list_2)

        # ------------------------------------------------------------

        text_data = text_splitter.split_text(text_content)
        # Replace null bytes with replacement character
        text_data = [text.replace("\x00", "\uFFFD") for text in text_data]

        return text_data
