"""
rag_lite.llm.clients - Bedrock client management
"""
import os
import boto3
from typing import Optional

_bedrock_client: Optional[object] = None


def get_bedrock_client(region: Optional[str] = None):
    """
    Create Bedrock Runtime client (singleton pattern)
    
    Environment Variables:
        AWS_REGION: Default Bedrock region (default: us-west-2)
        BEDROCK_REGION: Override Bedrock region (optional)
    
    Args:
        region: Explicit region override (optional)
    
    Returns:
        boto3.client('bedrock-runtime')
    
    Example:
        >>> client = get_bedrock_client()
        >>> response = client.invoke_model(...)
        >>> # Or with explicit region
        >>> client = get_bedrock_client(region="us-west-2")
    """
    global _bedrock_client
    
    if _bedrock_client is None:
        # Priority: explicit region > BEDROCK_REGION env > AWS_REGION env > default
        # bedrock_region = (
        #     region or 
        #     os.environ.get("BEDROCK_REGION") or 
        #     os.environ.get("AWS_REGION") or 
        #     "us-west-2"
        # )
        bedrock_region = region or os.environ.get("AWS_BEDROCK_REGION_NAME", os.environ.get("BEDROCK_REGION", "us-west-2"))
        _bedrock_client = boto3.client("bedrock-runtime", region_name=bedrock_region)
    
    return _bedrock_client
