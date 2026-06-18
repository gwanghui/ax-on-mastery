"""
Chunking strategies for document processing.

This package contains different strategies for splitting documents into chunks.
"""

from .base import ChunkingStrategy
from .registry import ChunkingStrategyRegistry, discover_strategies

# 모든 청킹 전략이 자동으로 등록되도록 discover_strategies 호출
discover_strategies()

# 사용성을 위해 __all__에 등록된 전략들을 포함
get_all_strategies = ChunkingStrategyRegistry.get_all_strategies
get_strategy = ChunkingStrategyRegistry.get_strategy
get_strategies_info = ChunkingStrategyRegistry.get_strategies_info

__all__ = [
    'ChunkingStrategy',
    'ChunkingStrategyRegistry',
    'get_all_strategies',
    'get_strategy',
    'get_strategies_info',
]
