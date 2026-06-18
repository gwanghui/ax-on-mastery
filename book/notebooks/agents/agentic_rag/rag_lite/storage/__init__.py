"""
rag_lite.storage - Storage access module

This module provides access to workspace metadata and OpenSearch.
"""
from .workspaces import get_workspace

__all__ = [
    "get_workspace",
]
