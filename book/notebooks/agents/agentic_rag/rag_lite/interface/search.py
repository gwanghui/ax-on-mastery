"""
rag_lite.interface.search - Search router
"""
from typing import Dict
from ..storage import workspaces
from ..storage.opensearch import query as opensearch_query
from ..rag_types import CommonError


def semantic_search(
    workspace_id: str,
    query: str,
    limit: int = 3
) -> Dict:
    """
    Execute workspace search (OpenSearch only)
    
    Args:
        workspace_id: Workspace UUID
        query: Search query
        limit: Maximum number of results (default: 3)
    
    Returns:
        Search results (opensearch.query format)
    
    Raises:
        CommonError: Workspace not found, not ready, unsupported engine
    
    Example:
        >>> results = semantic_search(
        ...     workspace_id="550e8400...",
        ...     query="question",
        ...     limit=5
        ... )
        >>> for item in results["items"]:
        ...     print(item["title"])
    """
    # 1. Retrieve workspace
    workspace = workspaces.get_workspace(workspace_id)
    
    if not workspace:
        raise CommonError("Workspace not found")
    
    # 2. Check status
    if workspace["status"] != "ready":
        raise CommonError("Workspace is not ready")
    
    # 3. Check engine
    if workspace["engine"] != "opensearch":
        raise CommonError(f"Unsupported engine: {workspace['engine']}")
    
    # 4. OpenSearch search
    return opensearch_query.query_workspace_open_search(
        workspace_id, workspace, query, limit
    )
