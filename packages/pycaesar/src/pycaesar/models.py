"""Pydantic data models mapping to GraphQL schema types."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Chat / Session ──────────────────────────────────────────────

class ChatRequest(BaseModel):
    """Parameters for a sendQuery mutation."""
    text: str
    model_name: str = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    provider: str = "bedrock"
    model_interface: str = "langchain"
    mode: str = "chain"
    session_id: Optional[str] = None
    workspace_id: Optional[str] = None
    use_semantic_search: bool = False
    apply_guardrails: bool = False
    context_document_limit: int = 10
    streaming: bool = True
    max_tokens: int = 2000
    temperature: float = 0.7
    top_p: float = 0.9
    images: list[str] = Field(default_factory=list)
    documents: list[str] = Field(default_factory=list)
    videos: list[str] = Field(default_factory=list)

    def to_send_query_data(self) -> dict:
        """Serialize to the JSON string expected by sendQuery mutation's `data` variable."""
        return {
            "action": "run",
            "modelInterface": self.model_interface,
            "data": {
                "mode": self.mode,
                "text": self.text,
                "images": self.images,
                "documents": self.documents,
                "videos": self.videos,
                "modelName": self.model_name,
                "provider": self.provider,
                "sessionId": self.session_id,
                "workspaceId": self.workspace_id,
                "useSemanticSearch": self.use_semantic_search,
                "applyGuardrailsIfConfigured": self.apply_guardrails,
                "contextDocumentLimit": self.context_document_limit,
                "modelKwargs": {
                    "streaming": self.streaming,
                    "maxTokens": self.max_tokens,
                    "temperature": self.temperature,
                    "topP": self.top_p,
                },
            },
        }


class SessionHistoryItem(BaseModel):
    type: str
    content: str
    metadata: Optional[str] = None


class Session(BaseModel):
    id: str
    title: Optional[str] = None
    start_time: Optional[datetime] = Field(None, alias="startTime")

    model_config = {"populate_by_name": True}


class ChatResponse(BaseModel):
    """Parsed final response from the chat backend."""
    session_id: str
    content: str
    metadata: Optional[dict] = None


# ── Models ──────────────────────────────────────────────────────

class Model(BaseModel):
    name: str
    provider: str
    interface: str
    rag_supported: bool = Field(alias="ragSupported")
    input_modalities: list[str] = Field(alias="inputModalities")
    output_modalities: list[str] = Field(alias="outputModalities")
    streaming: bool
    bedrock_guardrails: Optional[bool] = Field(None, alias="bedrockGuardrails")

    model_config = {"populate_by_name": True}


# ── RAG / Workspaces ───────────────────────────────────────────

class Workspace(BaseModel):
    id: str
    name: str
    engine: str
    status: Optional[str] = None
    languages: Optional[list[str]] = None
    hybrid_search: Optional[bool] = Field(None, alias="hybridSearch")
    embeddings_model_provider: Optional[str] = Field(None, alias="embeddingsModelProvider")
    embeddings_model_name: Optional[str] = Field(None, alias="embeddingsModelName")
    vectors: Optional[int] = None
    documents: Optional[int] = None
    created_at: Optional[datetime] = Field(None, alias="createdAt")

    model_config = {"populate_by_name": True}


class RagEngine(BaseModel):
    id: str
    name: str
    enabled: bool


class EmbeddingModel(BaseModel):
    provider: str
    name: str
    dimensions: int
    default: Optional[bool] = None


# ── Documents ───────────────────────────────────────────────────

class Document(BaseModel):
    workspace_id: str = Field(alias="workspaceId")
    id: str
    type: str
    sub_type: Optional[str] = Field(None, alias="subType")
    status: Optional[str] = None
    title: Optional[str] = None
    path: Optional[str] = None
    size_in_bytes: Optional[int] = Field(None, alias="sizeInBytes")
    vectors: Optional[int] = None
    created_at: Optional[datetime] = Field(None, alias="createdAt")

    model_config = {"populate_by_name": True}


# ── Semantic Search ─────────────────────────────────────────────

class SemanticSearchItem(BaseModel):
    workspace_id: str = Field(alias="workspaceId")
    document_id: Optional[str] = Field(None, alias="documentId")
    document_type: str = Field(alias="documentType")
    title: Optional[str] = None
    content: Optional[str] = None
    path: Optional[str] = None
    score: Optional[float] = None

    model_config = {"populate_by_name": True}


class SemanticSearchResult(BaseModel):
    engine: str
    workspace_id: str = Field(alias="workspaceId")
    items: list[SemanticSearchItem] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


# ── Applications ────────────────────────────────────────────────

class Application(BaseModel):
    id: str
    name: str
    model: Optional[str] = None
    workspace: Optional[str] = None
    system_prompt: Optional[str] = Field(None, alias="systemPrompt")
    streaming: Optional[bool] = None
    max_tokens: Optional[int] = Field(None, alias="maxTokens")
    temperature: Optional[float] = None

    model_config = {"populate_by_name": True}
