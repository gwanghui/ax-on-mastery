"""
rag_lite.types - Common type definitions

This module defines types, errors, and enums used throughout the library.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class CommonError(Exception):
    """RAG Lite common error class"""
    pass


class Task(Enum):
    """Embedding generation purpose"""
    RETRIEVE = "retrieve"  # For search (query)
    STORE = "store"        # For storage (document)


class WorkspaceStatus(Enum):
    """Workspace status"""
    READY = "ready"
    CREATING = "creating"
    UPDATING = "updating"
    DELETING = "deleting"
    ERROR = "error"


@dataclass
class EmbeddingsModel:
    """Embedding model information"""
    provider: str              # "bedrock"
    name: str                  # "amazon.titan-embed-text-v2:0"
    dimensions: Optional[int]  # 1024
    default: bool = False      # Whether this is the default model
