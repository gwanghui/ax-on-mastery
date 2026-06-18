"""RAG API: Workspace, Document, and Semantic Search operations."""

import logging
from typing import Optional

from pycaesar.graphql import GraphQLClient
from pycaesar.models import (
    Document,
    EmbeddingModel,
    Model,
    RagEngine,
    SemanticSearchResult,
    Workspace,
    Application,
)

logger = logging.getLogger(__name__)

# ── Query strings ────────────────────────────────────────────────

LIST_MODELS = """
query ListModels {
    listModels {
        name provider interface ragSupported
        inputModalities outputModalities streaming bedrockGuardrails
    }
}
"""

LIST_WORKSPACES = """
query ListWorkspaces {
    listWorkspaces {
        id name engine status languages hybridSearch
        embeddingsModelProvider embeddingsModelName
        vectors documents createdAt
    }
}
"""

GET_WORKSPACE = """
query GetWorkspace($workspaceId: String!) {
    getWorkspace(workspaceId: $workspaceId) {
        id name engine status languages hybridSearch
        embeddingsModelProvider embeddingsModelName embeddingsModelDimensions
        crossEncoderModelName crossEncoderModelProvider
        metric index advancedRag chunkSize chunkOverlap
        vectors documents sizeInBytes
        kendraIndexId knowledgeBaseId
        createdAt updatedAt
    }
}
"""

DELETE_WORKSPACE = """
mutation DeleteWorkspace($workspaceId: String!) {
    deleteWorkspace(workspaceId: $workspaceId)
}
"""

CREATE_AURORA_WORKSPACE = """
mutation CreateAuroraWorkspace($input: CreateWorkspaceAuroraInput!) {
    createAuroraWorkspace(input: $input) {
        id name engine status createdAt
    }
}
"""

CREATE_OPENSEARCH_WORKSPACE = """
mutation CreateOpenSearchWorkspace($input: CreateWorkspaceOpenSearchInput!) {
    createOpenSearchWorkspace(input: $input) {
        id name engine status createdAt
    }
}
"""

LIST_RAG_ENGINES = """
query ListRagEngines {
    listRagEngines { id name enabled }
}
"""

LIST_EMBEDDING_MODELS = """
query ListEmbeddingModels {
    listEmbeddingModels { provider name dimensions default }
}
"""

SEMANTIC_SEARCH = """
query PerformSemanticSearch($input: SemanticSearchInput!) {
    performSemanticSearch(input: $input) {
        engine workspaceId
        items {
            workspaceId documentId documentType title content path score
        }
    }
}
"""

LIST_DOCUMENTS = """
query ListDocuments($input: ListDocumentsInput!) {
    listDocuments(input: $input) {
        items {
            workspaceId id type subType status title path
            sizeInBytes vectors createdAt
        }
        lastDocumentId
    }
}
"""

ADD_TEXT_DOCUMENT = """
mutation AddTextDocument($input: TextDocumentInput!) {
    addTextDocument(input: $input) {
        workspaceId documentId status
    }
}
"""

ADD_QNA_DOCUMENT = """
mutation AddQnADocument($input: QnADocumentInput!) {
    addQnADocument(input: $input) {
        workspaceId documentId status
    }
}
"""

DELETE_DOCUMENT = """
mutation DeleteDocument($input: DeleteDocumentInput!) {
    deleteDocument(input: $input) {
        documentId deleted
    }
}
"""

ADD_WEBSITE = """
mutation AddWebsite($input: WebsiteInput!) {
    addWebsite(input: $input) {
        workspaceId documentId status
    }
}
"""

LIST_SESSIONS = """
query ListSessions {
    listSessions { id title startTime }
}
"""

GET_SESSION = """
query GetSession($id: String!) {
    getSession(id: $id) {
        id title startTime
        history { type content metadata }
    }
}
"""

DELETE_SESSION = """
mutation DeleteSession($id: String!) {
    deleteSession(id: $id) { id deleted }
}
"""

LIST_APPLICATIONS = """
query ListApplications {
    listApplications {
        id name model workspace systemPrompt streaming maxTokens temperature
    }
}
"""

GET_APPLICATION = """
query GetApplication($id: String!) {
    getApplication(id: $id) {
        id name model workspace systemPrompt systemPromptRag
        condenseSystemPrompt roles allowImageInput allowDocumentInput
        enableGuardrails streaming maxTokens temperature topP seed
    }
}
"""


class RagAPI:
    """Provides RAG-related operations via AppSync GraphQL."""

    def __init__(self, graphql_client: GraphQLClient):
        self._gql = graphql_client

    # ── Models ──────────────────────────────────────────────────

    def list_models(self) -> list[Model]:
        data = self._gql.execute(LIST_MODELS)
        return [Model(**m) for m in data.get("listModels", [])]

    def list_embedding_models(self) -> list[EmbeddingModel]:
        data = self._gql.execute(LIST_EMBEDDING_MODELS)
        return [EmbeddingModel(**m) for m in data.get("listEmbeddingModels", [])]

    # ── RAG Engines ─────────────────────────────────────────────

    def list_rag_engines(self) -> list[RagEngine]:
        data = self._gql.execute(LIST_RAG_ENGINES)
        return [RagEngine(**e) for e in data.get("listRagEngines", [])]

    # ── Workspaces ──────────────────────────────────────────────

    def list_workspaces(self) -> list[Workspace]:
        data = self._gql.execute(LIST_WORKSPACES)
        return [Workspace(**w) for w in data.get("listWorkspaces", [])]

    def get_workspace(self, workspace_id: str) -> Optional[Workspace]:
        data = self._gql.execute(GET_WORKSPACE, {"workspaceId": workspace_id})
        ws = data.get("getWorkspace")
        return Workspace(**ws) if ws else None

    def delete_workspace(self, workspace_id: str) -> bool:
        data = self._gql.execute(DELETE_WORKSPACE, {"workspaceId": workspace_id})
        return data.get("deleteWorkspace", False)

    def create_aurora_workspace(self, **kwargs) -> Workspace:
        data = self._gql.execute(CREATE_AURORA_WORKSPACE, {"input": kwargs})
        return Workspace(**data["createAuroraWorkspace"])

    def create_opensearch_workspace(self, **kwargs) -> Workspace:
        data = self._gql.execute(CREATE_OPENSEARCH_WORKSPACE, {"input": kwargs})
        return Workspace(**data["createOpenSearchWorkspace"])

    # ── Documents ───────────────────────────────────────────────

    def list_documents(
        self,
        workspace_id: str,
        document_type: str = "document",
        last_document_id: Optional[str] = None,
    ) -> list[Document]:
        variables = {
            "input": {
                "workspaceId": workspace_id,
                "documentType": document_type,
            }
        }
        if last_document_id:
            variables["input"]["lastDocumentId"] = last_document_id

        data = self._gql.execute(LIST_DOCUMENTS, variables)
        items = data.get("listDocuments", {}).get("items", [])
        return [Document(**d) for d in items]

    def add_text_document(
        self, workspace_id: str, title: str, content: str
    ) -> dict:
        return self._gql.execute(
            ADD_TEXT_DOCUMENT,
            {"input": {"workspaceId": workspace_id, "title": title, "content": content}},
        ).get("addTextDocument", {})

    def add_qna_document(
        self, workspace_id: str, question: str, answer: str
    ) -> dict:
        return self._gql.execute(
            ADD_QNA_DOCUMENT,
            {"input": {"workspaceId": workspace_id, "question": question, "answer": answer}},
        ).get("addQnADocument", {})

    def delete_document(self, workspace_id: str, document_id: str) -> bool:
        data = self._gql.execute(
            DELETE_DOCUMENT,
            {"input": {"workspaceId": workspace_id, "documentId": document_id}},
        )
        return data.get("deleteDocument", {}).get("deleted", False)

    def add_website(
        self,
        workspace_id: str,
        address: str,
        follow_links: bool = True,
        limit: int = 25,
        content_types: Optional[list[str]] = None,
        sitemap: bool = False,
    ) -> dict:
        return self._gql.execute(
            ADD_WEBSITE,
            {"input": {
                "workspaceId": workspace_id,
                "address": address,
                "followLinks": follow_links,
                "limit": limit,
                "contentTypes": content_types or ["text/html"],
                "sitemap": sitemap,
            }},
        ).get("addWebsite", {})

    # ── Semantic Search ─────────────────────────────────────────

    def semantic_search(
        self, workspace_id: str, query: str
    ) -> SemanticSearchResult:
        data = self._gql.execute(
            SEMANTIC_SEARCH,
            {"input": {"workspaceId": workspace_id, "query": query}},
        )
        return SemanticSearchResult(**data["performSemanticSearch"])

    # ── Sessions ────────────────────────────────────────────────

    def list_sessions(self) -> list[dict]:
        data = self._gql.execute(LIST_SESSIONS)
        return data.get("listSessions", [])

    def get_session(self, session_id: str) -> Optional[dict]:
        data = self._gql.execute(GET_SESSION, {"id": session_id})
        return data.get("getSession")

    def delete_session(self, session_id: str) -> bool:
        data = self._gql.execute(DELETE_SESSION, {"id": session_id})
        return data.get("deleteSession", {}).get("deleted", False)

    # ── Applications ────────────────────────────────────────────

    def list_applications(self) -> list[Application]:
        data = self._gql.execute(LIST_APPLICATIONS)
        return [Application(**a) for a in data.get("listApplications", [])]

    def get_application(self, application_id: str) -> Optional[Application]:
        data = self._gql.execute(GET_APPLICATION, {"id": application_id})
        app = data.get("getApplication")
        return Application(**app) if app else None
