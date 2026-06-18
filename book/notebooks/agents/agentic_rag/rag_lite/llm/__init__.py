"""
rag_lite.llm - LLM integration module

This module provides Bedrock client management and embedding generation.
"""
from .clients import get_bedrock_client
from .embeddings import get_embeddings_model, generate_embeddings

__all__ = [
    "get_bedrock_client",
    "get_embeddings_model",
    "generate_embeddings",
]
