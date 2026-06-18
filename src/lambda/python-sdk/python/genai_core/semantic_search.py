import genai_core.types
import genai_core.workspaces
import genai_core.embeddings
from genai_core.aurora import query_workspace_aurora
from genai_core.opensearch import query_workspace_open_search
from genai_core.kendra import query_workspace_kendra
from genai_core.bedrock_kb import query_workspace_bedrock_kb


def semantic_search(
    workspace_id: str, query: str, limit: int = 3, full_response: bool = False, use_semantic_search: bool = True
):
    workspace = genai_core.workspaces.get_workspace(workspace_id)

    if not workspace:
        raise genai_core.types.CommonError("Workspace not found")

    if workspace["status"] != "ready":
        raise genai_core.types.CommonError("Workspace is not ready")

    if workspace["engine"] == "aurora":
        return query_workspace_aurora(
            workspace_id, workspace, query, limit, full_response
        )
    elif workspace["engine"] == "opensearch":
        # (2025-03-15) KSH: opensearch를 사용하는 경우, threshold를 추가로 입력
        return query_workspace_open_search(
            workspace_id, workspace, query, limit, full_response, -1000.0, use_semantic_search
        )
    elif workspace["engine"] == "kendra":
        return query_workspace_kendra(
            workspace_id, workspace, query, limit, full_response
        )
    elif workspace["engine"] == "bedrock_kb":
        return query_workspace_bedrock_kb(
            workspace_id, workspace, query, limit, full_response
        )

    raise genai_core.types.CommonError(
        "Semantic search is not supported for this workspace"
    )
