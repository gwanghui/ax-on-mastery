"""
rag_lite.storage.opensearch.query - Vector search execution
"""
from typing import Dict, List
from .client import get_open_search_client
from ...llm import embeddings
from ...rag_types import CommonError, Task


def query_workspace_open_search(
    workspace_id: str,
    workspace: Dict,
    query: str,
    limit: int
) -> Dict:
    """
    Execute OpenSearch vector search (simplified version)
    
    Args:
        workspace_id: Workspace UUID
        workspace: Workspace metadata
        query: Search query
        limit: Maximum number of results
    
    Returns:
        {
            "engine": "opensearch",
            "items": [
                {
                    "chunk_id": str,
                    "workspace_id": str,
                    "document_id": str,
                    "title": str,
                    "content": str,
                    "score": float,
                    "metadata": dict
                }
            ]
        }
    
    Raises:
        CommonError: Model not found, search failed
    
    Example:
        >>> results = query_workspace_open_search(
        ...     workspace_id="550e8400...",
        ...     workspace=workspace_info,
        ...     query="question",
        ...     limit=5
        ... )
        >>> len(results["items"])  # 5
    """
    # 1. Retrieve embedding model
    model = embeddings.get_embeddings_model(
        workspace["embeddings_model_provider"],
        workspace["embeddings_model_name"]
    )
    
    if model is None:
        error_msg = (
            f"Embeddings model not found: "
            f"provider={workspace['embeddings_model_provider']}, "
            f"name={workspace['embeddings_model_name']}. "
            f"Supported models: {', '.join([m['name'] for m in embeddings.BEDROCK_MODELS])}"
        )
        raise CommonError(error_msg)
    
    # 2. Generate query embedding
    query_embeddings = embeddings.generate_embeddings(
        model, [query], Task.RETRIEVE
    )[0]
    
    # 3. OpenSearch KNN search
    client = get_open_search_client()
    index_name = workspace_id.replace("-", "")
    
    query_body = {
        "query": {
            "knn": {
                "content_embeddings": {
                    "vector": query_embeddings,
                    "k": limit
                }
            }
        }
    }
    
    response = client.search(index=index_name, body=query_body, size=limit)
    
    # 4. Convert results
    items = []
    for hit in response["hits"]["hits"]:
        source = hit["_source"]
        items.append({
            "chunk_id": source.get("chunk_id"),
            "workspace_id": source.get("workspace_id"),
            "document_id": source.get("document_id"),
            "document_sub_id": source.get("document_sub_id"),
            "title": source.get("title"),
            "content": source.get("content"),
            "path": source.get("path"),
            "score": hit["_score"],
            "metadata": source.get("metadata", {})
        })
    
    return {
        "engine": "opensearch",
        "items": items
    }
