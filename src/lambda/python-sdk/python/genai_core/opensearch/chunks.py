from typing import List, Optional, Any
from .client import get_open_search_client


def add_chunks_open_search(
    workspace_id: str,
    document_id: str,
    document_sub_id: Optional[str],
    document_type: str,
    document_sub_type: Optional[str],
    path: Optional[str],
    title: Optional[str],
    chunk_ids: List[str],
    embeddings_model_provider: str,
    embeddings_model_name: str,
    embeddings_model_dimensions: int,
    chunk_embeddings: List[int],
    chunks: List[str] | List[Any],
    chunk_complements: List[str],
    replace: bool,
    chunk_complement_embeddings: List[int] = None,
    summary_embeddings: List[int] = None,
    **kwargs
):
    """
    Add chunks to OpenSearch index.

    This function handles both simple text chunks (List[str]) and structured chunks (List[Chunk]).
    For RAG-X chunking strategy, structured Chunk objects with metadata are supported,
    enabling multimodal content storage with images, tables, and their summaries.

    Args:
        workspace_id: Workspace identifier
        document_id: Document identifier
        document_sub_id: Optional sub-document identifier
        document_type: Document type
        document_sub_type: Document sub-type
        path: Document path
        title: Document title
        chunk_ids: List of chunk UUIDs
        embeddings_model_provider: Embeddings model provider
        embeddings_model_name: Embeddings model name
        embeddings_model_dimensions: Embeddings model dimensions
        chunk_embeddings: List of content embeddings
        chunks: List of text chunks (List[str]) or structured Chunk objects (List[Chunk])
        chunk_complements: List of chunk complements
        replace: Whether to replace existing chunks
        chunk_complement_embeddings: Optional embeddings for chunk complements
        summary_embeddings: Optional embeddings for summaries (RAG-X only)
        **kwargs: Additional parameters including:
            - child_to_parent_map: Parent-child chunk relationship mapping

    Returns:
        Dict with 'removed_vectors' and 'added_vectors' counts
    """
    index_name = workspace_id.replace("-", "")
    complements_len = len(chunk_complements) if chunk_complements else 0
    complement_embeddings_len = len(chunk_complement_embeddings) if chunk_complement_embeddings else 0
    summary_embeddings_len = len(summary_embeddings) if summary_embeddings else 0
    removed_vectors = 0

    client = get_open_search_client()

    if replace:
        removed_vectors = clean_chunks_open_search(workspace_id, document_id)

    # Check if chunks are structured Chunk objects (RAG-X strategy)
    is_structured_chunks = False
    if chunks and hasattr(chunks[0], 'text') and hasattr(chunks[0], 'metadata'):
        is_structured_chunks = True

    for idx in range(len(chunk_ids)):
        chunk_id = chunk_ids[idx]

        # Extract content and metadata based on chunk type
        if is_structured_chunks:
            chunk_obj = chunks[idx]
            content = chunk_obj.text
            chunk_metadata = chunk_obj.metadata
        else:
            content = chunks[idx]
            chunk_metadata = None

        content_complement = chunk_complements[idx] if idx < complements_len else None

        add_body = {
            "chunk_id": chunk_id,
            "workspace_id": workspace_id,
            "document_id": document_id,
            "document_sub_id": document_sub_id,
            "document_type": document_type,
            "document_sub_type": document_sub_type,
            "path": path,
            "title": title,
            "content": content,
            "content_complement": content_complement,
            "embeddings_model_provider": embeddings_model_provider,
            "embeddings_model_name": embeddings_model_name,
            "embeddings_model_dimensions": embeddings_model_dimensions,
            "content_embeddings": chunk_embeddings[idx],
        }

        # Add metadata for structured chunks (RAG-X)
        if is_structured_chunks and chunk_metadata:
            add_body["metadata"] = chunk_metadata

        # content_complement_embeddings 추가
        if chunk_complement_embeddings and idx < complement_embeddings_len:
            add_body["content_complement_embeddings"] = chunk_complement_embeddings[idx]

        # summary_embeddings 추가 (RAG-X only)
        if summary_embeddings and idx < summary_embeddings_len:
            add_body["summary_embeddings"] = summary_embeddings[idx]

        # (2025-07-27) KSH: Parent-child 관계를 위해 parent_chunk_id 추가
        child_to_parent_map = kwargs.get("child_to_parent_map", {})
        if child_to_parent_map:
            parent_chunk_id = child_to_parent_map.get(chunk_id)
            if parent_chunk_id:
                add_body["parent_chunk_id"] = parent_chunk_id

        client.index(index=index_name, body=add_body)

    return {"removed_vectors": removed_vectors, "added_vectors": len(chunk_ids)}


def clean_chunks_open_search(workspace_id: str, document_id: str):
    index_name = workspace_id.replace("-", "")
    client = get_open_search_client()

    query = {
        "query": {
            "bool": {
                "must": [
                    {"term": {"workspace_id": workspace_id}},
                    {"term": {"document_id": document_id}},
                ]
            }
        }
    }

    response = client.search(index=index_name, body=query)
    docs = response["hits"]["hits"]
    removed_vectors = len(docs)

    for doc in docs:
        client.delete(index=index_name, id=doc["_id"], ignore=[400, 404])

    return removed_vectors
