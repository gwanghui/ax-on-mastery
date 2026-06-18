"""Tests for Gateway adapter."""

import os
import pytest
from unittest.mock import patch, MagicMock

from adapters.gateway.adapter import GatewayAdapter
from adapters.gateway.gateway_llm import GatewayLLM
from adapters.gateway.providers.bedrock import BedrockProviderHandler
from adapters.gateway.providers.openai import OpenAIProviderHandler


class TestGatewayAdapterInit:
    """Test GatewayAdapter initialization."""

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_init_bedrock_model(self):
        """Test initialization with Bedrock model."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.claude-3-sonnet",
            session_id="test-session",
            user_id="test-user",
        )

        assert adapter.model_id == "gateway.bedrock.claude-3-sonnet"
        assert adapter.provider == "bedrock"
        assert adapter.provider_model_name == "claude-3-sonnet"
        assert isinstance(adapter.provider_handler, BedrockProviderHandler)
        assert adapter.gateway_client is not None

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_init_openai_model(self):
        """Test initialization with OpenAI model."""
        adapter = GatewayAdapter(
            model_id="gateway.openai.gpt-4",
            session_id="test-session",
            user_id="test-user",
        )

        assert adapter.model_id == "gateway.openai.gpt-4"
        assert adapter.provider == "openai"
        assert adapter.provider_model_name == "gpt-4"
        assert isinstance(adapter.provider_handler, OpenAIProviderHandler)

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_init_long_model_id(self):
        """Test initialization with long Bedrock model ID."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.anthropic.claude-3-5-sonnet-20241022-v2:0",
            session_id="test-session",
            user_id="test-user",
        )

        assert adapter.provider == "bedrock"
        assert adapter.provider_model_name == "anthropic.claude-3-5-sonnet-20241022-v2:0"

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_init_invalid_prefix(self):
        """Test initialization with model ID not starting with 'gateway.'"""
        with pytest.raises(ValueError) as exc_info:
            GatewayAdapter(
                model_id="bedrock.claude-3-sonnet",
                session_id="test-session",
                user_id="test-user",
            )

        assert "Invalid gateway model ID" in str(exc_info.value)
        assert "must start with 'gateway.'" in str(exc_info.value)

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_init_insufficient_parts(self):
        """Test initialization with insufficient parts in model ID."""
        with pytest.raises(ValueError) as exc_info:
            GatewayAdapter(
                model_id="gateway.bedrock",
                session_id="test-session",
                user_id="test-user",
            )

        assert "Invalid gateway model ID format" in str(exc_info.value)

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_init_unsupported_provider(self):
        """Test initialization with unsupported provider."""
        with pytest.raises(ValueError) as exc_info:
            GatewayAdapter(
                model_id="gateway.unsupported.model-name",
                session_id="test-session",
                user_id="test-user",
            )

        assert "Unsupported provider: unsupported" in str(exc_info.value)

    @patch.dict(os.environ, {"SESSIONS_TABLE_NAME": "test-sessions"}, clear=True)
    def test_init_missing_gateway_url(self):
        """Test initialization without BIFROST_GATEWAY_URL."""
        with pytest.raises(ValueError) as exc_info:
            GatewayAdapter(
                model_id="gateway.bedrock.claude-3-sonnet",
                session_id="test-session",
                user_id="test-user",
            )

        assert "Gateway not configured" in str(exc_info.value)
        assert "BIFROST_GATEWAY_URL" in str(exc_info.value)

    @patch.dict(
        os.environ,
        {"BIFROST_GATEWAY_URL": "https://gateway.example.com", "SESSIONS_TABLE_NAME": "test-sessions"},
        clear=True,
    )
    def test_init_missing_api_key(self):
        """Test initialization without BIFROST_API_KEY."""
        with pytest.raises(ValueError) as exc_info:
            GatewayAdapter(
                model_id="gateway.bedrock.claude-3-sonnet",
                session_id="test-session",
                user_id="test-user",
            )

        assert "Gateway not configured" in str(exc_info.value)
        assert "BIFROST_API_KEY" in str(exc_info.value)


class TestGatewayAdapterGetLLM:
    """Test GatewayAdapter.get_llm method."""

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_get_llm_returns_gateway_llm(self):
        """Test that get_llm returns GatewayLLM instance."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.claude-3-sonnet",
            session_id="test-session",
            user_id="test-user",
        )

        llm = adapter.get_llm()

        assert isinstance(llm, GatewayLLM)
        assert llm.provider == "bedrock"
        assert llm.model_id == "claude-3-sonnet"

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_get_llm_merges_model_kwargs(self):
        """Test that get_llm merges model_kwargs correctly."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.claude-3-sonnet",
            session_id="test-session",
            user_id="test-user",
            model_kwargs={"temperature": 0.5},
        )

        llm = adapter.get_llm(model_kwargs={"max_tokens": 1000})

        assert llm.model_kwargs["temperature"] == 0.5
        assert llm.model_kwargs["max_tokens"] == 1000

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://gateway.example.com",
            "BIFROST_API_KEY": "test-key",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    def test_get_llm_kwargs_override(self):
        """Test that get_llm kwargs override instance kwargs."""
        adapter = GatewayAdapter(
            model_id="gateway.openai.gpt-4",
            session_id="test-session",
            user_id="test-user",
            model_kwargs={"temperature": 0.5, "max_tokens": 500},
        )

        llm = adapter.get_llm(model_kwargs={"temperature": 0.8})

        # get_llm kwargs should override instance kwargs
        assert llm.model_kwargs["temperature"] == 0.8
        assert llm.model_kwargs["max_tokens"] == 500


class TestGatewayAdapterAWSServices:
    """Test Gateway adapter loading config from AWS services."""

    @patch.dict(
        os.environ,
        {
            "AWS_REGION": "ap-northeast-2",
            "API_KEYS_SECRETS_ARN": "arn:aws:secretsmanager:ap-northeast-2:123456789012:secret:api-keys",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
        clear=True,
    )
    @patch("adapters.gateway.adapter.boto3")
    def test_load_from_ssm_and_secrets_manager(self, mock_boto3):
        """Test loading Gateway config from SSM and Secrets Manager."""
        # Mock SSM client
        mock_ssm = MagicMock()
        mock_ssm.get_parameter.return_value = {
            "Parameter": {"Value": "https://gateway-from-ssm.example.com"}
        }

        # Mock Secrets Manager client
        mock_secrets = MagicMock()
        mock_secrets.get_secret_value.return_value = {
            "SecretString": '{"BIFROST_API_KEY": "key-from-secrets"}'
        }

        # Configure boto3.client to return appropriate mocks
        def client_side_effect(service, **kwargs):
            if service == "ssm":
                return mock_ssm
            elif service == "secretsmanager":
                return mock_secrets
            raise ValueError(f"Unexpected service: {service}")

        mock_boto3.client.side_effect = client_side_effect

        adapter = GatewayAdapter(
            model_id="gateway.bedrock.claude-3-sonnet",
            session_id="test-session",
            user_id="test-user",
        )

        # Verify SSM was called
        mock_ssm.get_parameter.assert_called_once_with(
            Name="/axonmastery/bifrost/gateway-url"
        )

        # Verify Secrets Manager was called
        mock_secrets.get_secret_value.assert_called_once()

        # Verify gateway client was initialized with loaded values
        assert adapter.gateway_client.gateway_url == "https://gateway-from-ssm.example.com"
        assert adapter.gateway_client.api_key == "key-from-secrets"

    @patch.dict(
        os.environ,
        {
            "BIFROST_GATEWAY_URL": "https://env-gateway.example.com",
            "BIFROST_API_KEY": "env-key",
            "AWS_REGION": "ap-northeast-2",
            "API_KEYS_SECRETS_ARN": "arn:aws:secretsmanager:ap-northeast-2:123456789012:secret:api-keys",
            "SESSIONS_TABLE_NAME": "test-sessions",
        },
    )
    @patch("adapters.gateway.adapter.boto3")
    def test_env_vars_take_precedence(self, mock_boto3):
        """Test that environment variables take precedence over AWS services."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.claude-3-sonnet",
            session_id="test-session",
            user_id="test-user",
        )

        # boto3 should not be called when env vars are set
        mock_boto3.client.assert_not_called()

        # Verify gateway client uses env var values
        assert adapter.gateway_client.gateway_url == "https://env-gateway.example.com"
        assert adapter.gateway_client.api_key == "env-key"
