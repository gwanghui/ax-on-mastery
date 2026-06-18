"""
rag_lite.storage.opensearch.client - OpenSearch connection management
"""
import os
import boto3
from opensearchpy import OpenSearch, RequestsHttpConnection, AWSV4SignerAuth
from typing import Optional
from ...rag_types import CommonError

_opensearch_client: Optional[OpenSearch] = None


def get_open_search_client() -> OpenSearch:
    """
    Create OpenSearch Serverless client (singleton pattern)
    
    Environment Variables:
        OPEN_SEARCH_COLLECTION_ENDPOINT: OpenSearch endpoint (required)
        OPEN_SEARCH_REGION: OpenSearch region (required)
    
    Returns:
        OpenSearch client
    
    Raises:
        CommonError: Environment variables not set
    
    Example:
        >>> client = get_open_search_client()
        >>> response = client.search(...)
    """
    global _opensearch_client
    
    if _opensearch_client is not None:
        return _opensearch_client
    
    endpoint = os.environ.get("OPEN_SEARCH_COLLECTION_ENDPOINT")
    region = os.environ.get("OPEN_SEARCH_REGION")
    
    if not endpoint or not region:
        raise CommonError(
            "OPEN_SEARCH_COLLECTION_ENDPOINT and OPEN_SEARCH_REGION required"
        )
    
    # Remove https:// prefix if present (OpenSearch client adds it automatically)
    if endpoint.startswith("https://"):
        endpoint = endpoint.replace("https://", "")
    elif endpoint.startswith("http://"):
        endpoint = endpoint.replace("http://", "")
    
    credentials = boto3.Session().get_credentials()
    auth = AWSV4SignerAuth(credentials, region, "aoss")
    
    _opensearch_client = OpenSearch(
        hosts=[{"host": endpoint, "port": 443}],
        http_auth=auth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        pool_maxsize=20
    )
    
    return _opensearch_client
