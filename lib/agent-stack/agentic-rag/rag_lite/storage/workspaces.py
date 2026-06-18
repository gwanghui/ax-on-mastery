"""
rag_lite.storage.workspaces - Workspace metadata management
"""
import os
import boto3
from typing import Optional, Dict
from ..rag_types import CommonError


def get_workspace(workspace_id: str) -> Optional[Dict]:
    """
    Retrieve workspace metadata from DynamoDB
    
    Environment Variables:
        WORKSPACES_TABLE_NAME: DynamoDB table name (required)
        WORKSPACES_TABLE_REGION: DynamoDB region (required)
        WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME: GSI name (required)
    
    Args:
        workspace_id: Workspace UUID
    
    Returns:
        Workspace information dictionary or None
        {
            "workspace_id": str,
            "name": str,
            "status": str,
            "engine": str,
            "embeddings_model_provider": str,
            "embeddings_model_name": str,
            "languages": List[str],
            ...
        }
    
    Raises:
        CommonError: Environment variables not set
    
    Example:
        >>> workspace = get_workspace("550e8400-e29b-41d4-a716-446655440000")
        >>> print(workspace["name"])
    """
    table_name = os.environ.get("WORKSPACES_TABLE_NAME")
    region = os.environ.get("WORKSPACES_TABLE_REGION")
    
    if not table_name or not region:
        raise CommonError(
            "WORKSPACES_TABLE_NAME and WORKSPACES_TABLE_REGION required"
        )
    
    dynamodb = boto3.resource("dynamodb", region_name=region)
    table = dynamodb.Table(table_name)
    
    response = table.get_item(
        Key={
            "workspace_id": workspace_id,
            "object_type": "workspace"
        }
    )
    
    return response.get("Item")
