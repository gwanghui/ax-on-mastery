"""
rag_lite - Lightweight RAG library for AWS Bedrock AgentCore Runtime

This library provides a minimal, focused implementation for RAG operations
with OpenSearch and AWS Bedrock, optimized for AgentCore Runtime deployment.
"""
from .rag_types import CommonError, Task, WorkspaceStatus, EmbeddingsModel
from .interface.retriever import WorkspaceRetriever
from .interface.search import semantic_search

__version__ = "0.1.0"

__all__ = [
    "CommonError",
    "Task",
    "WorkspaceStatus",
    "EmbeddingsModel",
    "WorkspaceRetriever",
    "semantic_search",
]
