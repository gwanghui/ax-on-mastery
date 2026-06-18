"""Pytest fixtures for Gateway adapter tests."""

import pytest
from unittest.mock import Mock


@pytest.fixture
def mock_bedrock_response():
    """Standard Bedrock API response."""
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": "This is a test response"}]
            }
        },
        "usage": {
            "inputTokens": 15,
            "outputTokens": 8,
            "totalTokens": 23
        }
    }


@pytest.fixture
def mock_openai_response():
    """Standard OpenAI API response."""
    return {
        "choices": [{
            "message": {
                "role": "assistant",
                "content": "This is a test response"
            }
        }],
        "usage": {
            "prompt_tokens": 15,
            "completion_tokens": 8,
            "total_tokens": 23
        }
    }


@pytest.fixture
def mock_gateway_client():
    """Mock GatewayClient."""
    from adapters.gateway.gateway_client import GatewayClient
    client = Mock(spec=GatewayClient)
    client.gateway_url = "http://test-gateway"
    client.api_key = "test-key"
    return client


@pytest.fixture
def mock_bedrock_provider_handler():
    """Mock BedrockProviderHandler."""
    from adapters.gateway.providers.bedrock import BedrockProviderHandler
    handler = Mock(spec=BedrockProviderHandler)
    return handler


@pytest.fixture
def mock_openai_provider_handler():
    """Mock OpenAIProviderHandler."""
    from adapters.gateway.providers.openai import OpenAIProviderHandler
    handler = Mock(spec=OpenAIProviderHandler)
    return handler
