"""
Utility functions for supervisor agent MCP client with AWS IAM authentication.

Uses mcp-proxy-for-aws package for SigV4 authentication, which automatically handles:
- AWS credential management from boto3 session
- Region extraction from Gateway URL
- Request signing with SigV4
- Streamable HTTP transport

Reference: https://strandsagents.com/latest/documentation/docs/user-guide/concepts/tools/mcp-tools/
"""

import re
from mcp_proxy_for_aws.client import aws_iam_streamablehttp_client


def streamablehttp_sigv4_temp_credentials(mcp_url: str):
    """
    Create a streamable HTTP transport with SigV4 authentication using mcp-proxy-for-aws.
    
    This function uses the officially recommended mcp-proxy-for-aws package which:
    - Automatically extracts region from the Gateway URL
    - Handles AWS credential management from boto3 session
    - Signs requests with SigV4 for bedrock-agentcore service
    
    Args:
        mcp_url: Gateway MCP URL in format:
                https://{gateway-id}.gateway.bedrock-agentcore.{region}.amazonaws.com/mcp
    
    Returns:
        Streamable HTTP client with SigV4 authentication
    
    Example:
        >>> client = streamablehttp_sigv4_temp_credentials(
        ...     "https://abc123.gateway.bedrock-agentcore.us-west-2.amazonaws.com/mcp"
        ... )
    """
    # Extract region from Gateway URL
    # Format: https://{gateway-id}.gateway.bedrock-agentcore.{region}.amazonaws.com/mcp
    region_match = re.search(r'bedrock-agentcore\.([a-z0-9-]+)\.amazonaws\.com', mcp_url)
    
    if not region_match:
        raise ValueError(
            f"Could not extract AWS region from Gateway URL: {mcp_url}. "
            f"Expected format: https://{{gateway-id}}.gateway.bedrock-agentcore.{{region}}.amazonaws.com/mcp"
        )
    
    aws_region = region_match.group(1)
    
    print(f"Extracted region from Gateway URL: {aws_region}")
    
    # Use mcp-proxy-for-aws for SigV4 authentication
    # This package handles credential management and request signing automatically
    return aws_iam_streamablehttp_client(
        endpoint=mcp_url,
        aws_region=aws_region,
        aws_service="bedrock-agentcore"
    )
