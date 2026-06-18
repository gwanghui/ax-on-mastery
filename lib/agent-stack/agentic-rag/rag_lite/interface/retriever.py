"""
rag_lite.interface.retriever - LangChain compatible Retriever
"""
from typing import List
from langchain_core.retrievers import BaseRetriever
from langchain_core.documents import Document
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from .search import semantic_search


class WorkspaceRetriever(BaseRetriever):
    """
    LangChain compatible Workspace Retriever
    
    Attributes:
        workspace_id: Workspace UUID
        context_document_limit: Maximum number of documents (default: 3)
        use_semantic_search: Use vector search (default: True)
    
    Example:
        >>> from rag_lite import WorkspaceRetriever
        >>> retriever = WorkspaceRetriever(
        ...     workspace_id="550e8400...",
        ...     context_document_limit=5
        ... )
        >>> documents = retriever._get_relevant_documents("question", run_manager=None)
        >>> for doc in documents:
        ...     print(doc.page_content)
    """
    
    workspace_id: str
    context_document_limit: int = 3
    use_semantic_search: bool = True
    
    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun = None
    ) -> List[Document]:
        """
        Execute search and convert to LangChain Documents
        
        Args:
            query: Search query
            run_manager: LangChain callback manager (optional)
        
        Returns:
            List[Document] - LangChain Document objects
        """
        # 1. Execute search
        result = semantic_search(
            self.workspace_id,
            query,
            limit=self.context_document_limit
        )
        
        # 2. Convert to Documents
        documents = [
            self._convert_to_document(item)
            for item in result.get("items", [])
        ]
        
        return documents
    
    def _convert_to_document(self, item: dict) -> Document:
        """
        Convert search result to LangChain Document
        
        Args:
            item: opensearch.query result item
        
        Returns:
            Document(page_content, metadata)
        """
        return Document(
            page_content=item["content"],
            metadata={
                "chunk_id": item["chunk_id"],
                "workspace_id": item["workspace_id"],
                "document_id": item["document_id"],
                "document_sub_id": item.get("document_sub_id"),
                "title": item["title"],
                "path": item["path"],
                "score": item["score"]
            }
        )
