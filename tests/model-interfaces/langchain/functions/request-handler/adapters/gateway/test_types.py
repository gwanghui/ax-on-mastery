"""Tests for Gateway types."""

import pytest
from adapters.gateway.types import GatewayConfig, GatewayRequest


def test_gateway_config_creation():
    """Test GatewayConfig dataclass creation."""
    config = GatewayConfig(
        gateway_url="http://test-gateway",
        api_key="test-key",
        timeout=60,
        max_retries=2
    )

    assert config.gateway_url == "http://test-gateway"
    assert config.api_key == "test-key"
    assert config.timeout == 60
    assert config.max_retries == 2


def test_gateway_config_defaults():
    """Test GatewayConfig default values."""
    config = GatewayConfig(
        gateway_url="http://test",
        api_key="key"
    )

    assert config.timeout == 120
    assert config.max_retries == 3


def test_gateway_request_creation():
    """Test GatewayRequest dataclass creation."""
    request = GatewayRequest(
        provider="bedrock",
        model_id="claude-3-sonnet",
        streaming=True
    )

    assert request.provider == "bedrock"
    assert request.model_id == "claude-3-sonnet"
    assert request.streaming is True


def test_gateway_request_defaults():
    """Test GatewayRequest default values."""
    request = GatewayRequest(
        provider="openai",
        model_id="gpt-4"
    )

    assert request.streaming is False
