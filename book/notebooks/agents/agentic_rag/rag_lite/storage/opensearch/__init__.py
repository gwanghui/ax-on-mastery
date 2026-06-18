"""
rag_lite.storage.opensearch - OpenSearch integration

This module provides OpenSearch client management and vector search.
"""
from .client import get_open_search_client
from .query import query_workspace_open_search

__all__ = [
    "get_open_search_client",
    "query_workspace_open_search",
]
