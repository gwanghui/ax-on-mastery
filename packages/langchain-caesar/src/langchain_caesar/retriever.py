"""LangChain BaseRetriever implementation backed by pycaesar semantic search."""

from typing import Any, List, Optional

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from pycaesar import CaesarClient


class CaesarRetriever(BaseRetriever):
    """LangChain Retriever that performs semantic search via AX on Mastery's AppSync API.

    Example:
        >>> from pycaesar import CaesarClient
        >>> from langchain_caesar import CaesarRetriever
        >>>
        >>> client = CaesarClient(username="user", password="pass")
        >>> retriever = CaesarRetriever(client=client, workspace_id="ws-123")
        >>> docs = retriever.invoke("AWS 보안 모범 사례")
    """

    client: Any  # CaesarClient instance
    workspace_id: str

    class Config:
        arbitrary_types_allowed = True

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Optional[CallbackManagerForRetrieverRun] = None,
        **kwargs: Any,
    ) -> List[Document]:
        """Retrieve relevant documents via semantic search."""
        workspace_id = kwargs.get("workspace_id", self.workspace_id)
        result = self.client.semantic_search(
            workspace_id=workspace_id,
            query=query,
        )

        documents = []
        for item in result.items:
            metadata = {
                "workspace_id": item.workspace_id,
                "document_id": item.document_id,
                "document_type": item.document_type,
                "path": item.path,
                "score": item.score,
                "source": item.path or item.title or item.document_id,
            }
            if item.title:
                metadata["title"] = item.title

            documents.append(
                Document(
                    page_content=item.content or "",
                    metadata=metadata,
                )
            )

        return documents
