"""Tests for Gateway adapter registry registration."""

import pytest
from genai_core.registry import registry
import adapters.gateway  # noqa: F401 Needed to register the adapters


def test_gateway_bedrock_registry():
    """Test Bedrock gateway adapter is registered."""
    adapter_class = registry.get_adapter("gateway.bedrock.claude-3-sonnet")

    from adapters.gateway.adapter import GatewayAdapter
    assert adapter_class == GatewayAdapter


def test_gateway_openai_registry():
    """Test OpenAI gateway adapter is registered."""
    adapter_class = registry.get_adapter("gateway.openai.gpt-4")

    from adapters.gateway.adapter import GatewayAdapter
    assert adapter_class == GatewayAdapter


def test_gateway_bedrock_long_model_id():
    """Test registry with long Bedrock model ID."""
    adapter_class = registry.get_adapter(
        "gateway.bedrock.anthropic.claude-3-5-sonnet-20241022-v2:0"
    )

    from adapters.gateway.adapter import GatewayAdapter
    assert adapter_class == GatewayAdapter
