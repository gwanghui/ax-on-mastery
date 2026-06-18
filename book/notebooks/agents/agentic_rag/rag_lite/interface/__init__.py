"""
rag_lite.interface - Interface layer

This module provides high-level search and retrieval interfaces.
"""
from .search import semantic_search
from .retriever import WorkspaceRetriever

__all__ = [
    "semantic_search",
    "WorkspaceRetriever",
]
