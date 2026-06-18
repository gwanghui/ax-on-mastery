"""Tests for Gateway exceptions."""

import pytest
from adapters.gateway.exceptions import (
    GatewayError,
    GatewayConnectionError,
    GatewayAuthenticationError,
    GatewayProviderError
)


def test_gateway_error_base():
    """Test base GatewayError exception."""
    error = GatewayError("Base error message")
    assert str(error) == "Base error message"
    assert isinstance(error, Exception)


def test_gateway_connection_error():
    """Test GatewayConnectionError inherits from GatewayError."""
    error = GatewayConnectionError("Connection failed")
    assert str(error) == "Connection failed"
    assert isinstance(error, GatewayError)
    assert isinstance(error, Exception)


def test_gateway_authentication_error():
    """Test GatewayAuthenticationError inherits from GatewayError."""
    error = GatewayAuthenticationError("Auth failed")
    assert str(error) == "Auth failed"
    assert isinstance(error, GatewayError)


def test_gateway_provider_error_with_status_code():
    """Test GatewayProviderError stores status code and provider."""
    error = GatewayProviderError(
        status_code=403,
        message="Access denied",
        provider="bedrock"
    )

    assert error.status_code == 403
    assert error.provider == "bedrock"
    assert str(error) == "Access denied"
    assert isinstance(error, GatewayError)


def test_gateway_provider_error_attributes():
    """Test GatewayProviderError attributes are accessible."""
    error = GatewayProviderError(
        status_code=500,
        message="Server error",
        provider="openai"
    )

    assert hasattr(error, 'status_code')
    assert hasattr(error, 'provider')
    assert error.status_code == 500
    assert error.provider == "openai"
