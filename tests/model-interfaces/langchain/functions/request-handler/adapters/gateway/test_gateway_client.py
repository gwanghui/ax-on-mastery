"""Tests for GatewayClient."""

import pytest
import requests
from unittest.mock import Mock, patch, MagicMock
from adapters.gateway.gateway_client import GatewayClient
from adapters.gateway.exceptions import (
    GatewayConnectionError,
    GatewayAuthenticationError,
    GatewayProviderError
)


class TestGatewayClientInit:
    """Tests for GatewayClient initialization."""

    def test_client_initialization(self):
        """Test client initializes with correct parameters."""
        client = GatewayClient(
            gateway_url="http://test-gateway",
            api_key="test-key-123",
            timeout=60,
            max_retries=2
        )

        assert client.gateway_url == "http://test-gateway"
        assert client.api_key == "test-key-123"
        assert client.timeout == 60
        assert client.max_retries == 2

    def test_client_strips_trailing_slash(self):
        """Test gateway URL trailing slash is removed."""
        client = GatewayClient(
            gateway_url="http://test-gateway/",
            api_key="key"
        )

        assert client.gateway_url == "http://test-gateway"

    def test_client_sets_auth_header(self):
        """Test Authorization header is set on session."""
        client = GatewayClient(
            gateway_url="http://test",
            api_key="test-key"
        )

        assert "Authorization" in client.session.headers
        assert client.session.headers["Authorization"] == "Bearer test-key"

    def test_client_sets_content_type_header(self):
        """Test Content-Type header is set on session."""
        client = GatewayClient(
            gateway_url="http://test",
            api_key="key"
        )

        assert "Content-Type" in client.session.headers
        assert client.session.headers["Content-Type"] == "application/json"


class TestGatewayClientAuthentication:
    """Tests for authentication handling."""

    def test_auth_header_in_request(self):
        """Test Authorization header is included in requests."""
        client = GatewayClient(
            gateway_url="http://test-gateway",
            api_key="test-key-123"
        )

        with patch.object(client.session, 'request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"output": "test"}
            mock_request.return_value = mock_response

            client.invoke_bedrock_converse("claude-3", {})

            # Verify request was made
            assert mock_request.called
            # Headers are set on session, not per-request
            assert client.session.headers["Authorization"] == "Bearer test-key-123"

    def test_401_raises_authentication_error(self):
        """Test 401 status raises GatewayAuthenticationError."""
        client = GatewayClient("http://test", "invalid-key")

        with patch.object(client.session, 'request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = 401
            mock_request.return_value = mock_response

            with pytest.raises(GatewayAuthenticationError, match="Invalid or missing API key"):
                client.invoke_bedrock_converse("model", {})


class TestGatewayClientErrorHandling:
    """Tests for error handling."""

    def test_connection_error_raises_gateway_connection_error(self):
        """Test ConnectionError is wrapped in GatewayConnectionError."""
        client = GatewayClient("http://test", "key")

        with patch.object(client.session, 'request', side_effect=requests.ConnectionError("Connection failed")):
            with pytest.raises(GatewayConnectionError, match="Unable to connect"):
                client.invoke_bedrock_converse("model", {})

    def test_timeout_raises_gateway_connection_error(self):
        """Test Timeout is wrapped in GatewayConnectionError."""
        client = GatewayClient("http://test", "key", timeout=1)

        with patch.object(client.session, 'request', side_effect=requests.Timeout("Timeout")):
            with pytest.raises(GatewayConnectionError, match="timeout"):
                client.invoke_bedrock_converse("model", {})

    @pytest.mark.parametrize("status_code,expected_message", [
        (403, "접근 권한"),
        (404, "찾을 수 없습니다"),
        (429, "너무 많습니다"),
        (500, "일시적인 문제"),
    ])
    def test_provider_errors(self, status_code, expected_message):
        """Test provider error status codes raise GatewayProviderError."""
        client = GatewayClient("http://test", "key")

        with patch.object(client.session, 'request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = status_code
            mock_response.text = "Error details"
            mock_request.return_value = mock_response

            with pytest.raises(GatewayProviderError) as exc_info:
                client.invoke_bedrock_converse("model", {})

            assert exc_info.value.status_code == status_code
            assert expected_message in str(exc_info.value)


class TestGatewayClientRetry:
    """Tests for retry logic."""

    def test_retries_on_connection_error(self):
        """Test client retries on transient connection errors."""
        client = GatewayClient("http://test", "key")

        with patch.object(client.session, 'request') as mock_request:
            # First 2 attempts fail, 3rd succeeds
            mock_success = Mock()
            mock_success.status_code = 200
            mock_success.json.return_value = {"output": "success"}

            mock_request.side_effect = [
                requests.ConnectionError(),
                requests.ConnectionError(),
                mock_success
            ]

            result = client.invoke_bedrock_converse("model", {})

            assert result["output"] == "success"
            assert mock_request.call_count == 3

    def test_retries_on_timeout(self):
        """Test client retries on timeout."""
        client = GatewayClient("http://test", "key")

        with patch.object(client.session, 'request') as mock_request:
            mock_success = Mock()
            mock_success.status_code = 200
            mock_success.json.return_value = {"output": "success"}

            mock_request.side_effect = [
                requests.Timeout(),
                mock_success
            ]

            result = client.invoke_bedrock_converse("model", {})

            assert result["output"] == "success"
            assert mock_request.call_count == 2

    def test_no_retry_on_client_errors(self):
        """Test client does not retry on 4xx errors."""
        client = GatewayClient("http://test", "key")

        with patch.object(client.session, 'request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = 400
            mock_response.text = "Bad request"
            mock_request.return_value = mock_response

            with pytest.raises(GatewayProviderError):
                client.invoke_bedrock_converse("model", {})

            # Should only be called once (no retry)
            assert mock_request.call_count == 1
