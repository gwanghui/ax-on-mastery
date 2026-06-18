"""Tests for GatewayLLM."""

import pytest
from unittest.mock import Mock, patch
from langchain_core.messages import HumanMessage, AIMessage, AIMessageChunk
from adapters.gateway.gateway_llm import GatewayLLM
from adapters.gateway.gateway_client import GatewayClient
from adapters.gateway.providers.bedrock import BedrockProviderHandler


class TestGatewayLLMProperties:
    """Tests for GatewayLLM properties."""

    def test_llm_type_bedrock(self):
        """Test _llm_type property for Bedrock."""
        mock_client = Mock(spec=GatewayClient)
        mock_handler = Mock(spec=BedrockProviderHandler)

        llm = GatewayLLM(
            gateway_client=mock_client,
            provider_handler=mock_handler,
            model_id="claude-3-sonnet",
            provider="bedrock",
            model_kwargs={}
        )

        assert llm._llm_type == "gateway-bedrock"

    def test_llm_type_openai(self):
        """Test _llm_type property for OpenAI."""
        mock_client = Mock(spec=GatewayClient)
        mock_handler = Mock()

        llm = GatewayLLM(
            gateway_client=mock_client,
            provider_handler=mock_handler,
            model_id="gpt-4",
            provider="openai",
            model_kwargs={}
        )

        assert llm._llm_type == "gateway-openai"


class TestGatewayLLMGenerate:
    """Tests for _generate method (non-streaming)."""

    def test_generate_bedrock_success(self):
        """Test successful Bedrock generation."""
        mock_client = Mock(spec=GatewayClient)
        mock_handler = Mock(spec=BedrockProviderHandler)

        # Mock handler methods
        mock_handler.build_request.return_value = {"messages": []}
        mock_handler.parse_response.return_value = AIMessage(
            content="Hello there!",
            usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}
        )

        # Mock client method
        mock_client.invoke_bedrock_converse.return_value = {
            "output": {"message": {"content": [{"text": "Hello there!"}]}}
        }

        llm = GatewayLLM(
            gateway_client=mock_client,
            provider_handler=mock_handler,
            model_id="claude-3-sonnet",
            provider="bedrock",
            model_kwargs={"temperature": 0.7}
        )

        messages = [HumanMessage(content="Hello")]
        result = llm._generate(messages)

        # Verify handler was called correctly
        mock_handler.build_request.assert_called_once()
        # Verify client was called
        mock_client.invoke_bedrock_converse.assert_called_once()
        # Verify result
        assert len(result.generations) == 1
        assert result.generations[0].message.content == "Hello there!"

    def test_generate_openai_success(self):
        """Test successful OpenAI generation."""
        mock_client = Mock(spec=GatewayClient)
        mock_handler = Mock()

        mock_handler.build_request.return_value = {"messages": []}
        mock_handler.parse_response.return_value = AIMessage(
            content="Test response",
            usage_metadata={"input_tokens": 5, "output_tokens": 3, "total_tokens": 8}
        )

        mock_client.invoke_openai_chat.return_value = {
            "choices": [{"message": {"content": "Test response"}}]
        }

        llm = GatewayLLM(
            gateway_client=mock_client,
            provider_handler=mock_handler,
            model_id="gpt-4",
            provider="openai",
            model_kwargs={}
        )

        messages = [HumanMessage(content="Test")]
        result = llm._generate(messages)

        mock_client.invoke_openai_chat.assert_called_once()
        assert result.generations[0].message.content == "Test response"

    def test_generate_unsupported_provider(self):
        """Test error for unsupported provider."""
        mock_client = Mock()
        mock_handler = Mock()

        llm = GatewayLLM(
            gateway_client=mock_client,
            provider_handler=mock_handler,
            model_id="model",
            provider="unsupported",
            model_kwargs={}
        )

        messages = [HumanMessage(content="Test")]

        with pytest.raises(ValueError, match="Unsupported provider"):
            llm._generate(messages)


class TestGatewayLLMStream:
    """Tests for _stream method."""

    def test_stream_bedrock_success(self):
        """Test successful Bedrock streaming."""
        mock_client = Mock(spec=GatewayClient)
        mock_handler = Mock(spec=BedrockProviderHandler)

        # Mock streaming response
        mock_response = Mock()
        mock_response.iter_lines.return_value = [
            b'data: {"contentBlockDelta":{"delta":{"text":"Hello"}}}',
            b'data: {"contentBlockDelta":{"delta":{"text":" there"}}}',
            b'data: [DONE]'
        ]

        mock_handler.build_request.return_value = {"messages": []}
        mock_handler.parse_stream_chunk.side_effect = ["Hello", " there", None]

        mock_client.invoke_bedrock_converse_stream.return_value = mock_response

        llm = GatewayLLM(
            gateway_client=mock_client,
            provider_handler=mock_handler,
            model_id="claude-3-sonnet",
            provider="bedrock",
            model_kwargs={"streaming": True}
        )

        messages = [HumanMessage(content="Test")]
        chunks = list(llm._stream(messages))

        assert len(chunks) == 2
        assert chunks[0].message.content == "Hello"
        assert chunks[1].message.content == " there"

    def test_stream_openai_success(self):
        """Test successful OpenAI streaming."""
        mock_client = Mock()
        mock_handler = Mock()

        mock_response = Mock()
        mock_response.iter_lines.return_value = [
            b'data: {"choices":[{"delta":{"content":"Test"}}]}',
            b'data: [DONE]'
        ]

        mock_handler.build_request.return_value = {"messages": []}
        mock_handler.parse_stream_chunk.side_effect = ["Test", None]

        mock_client.invoke_openai_chat.return_value = mock_response

        llm = GatewayLLM(
            gateway_client=mock_client,
            provider_handler=mock_handler,
            model_id="gpt-4",
            provider="openai",
            model_kwargs={"streaming": True}
        )

        messages = [HumanMessage(content="Test")]
        chunks = list(llm._stream(messages))

        assert len(chunks) == 1
        assert chunks[0].message.content == "Test"

    def test_stream_skips_empty_chunks(self):
        """Test streaming skips chunks with no text."""
        mock_client = Mock()
        mock_handler = Mock()

        mock_response = Mock()
        mock_response.iter_lines.return_value = [
            b'data: {"choices":[{"delta":{}}]}',
            b'data: {"choices":[{"delta":{"content":"Hello"}}]}',
            b'',
            b'data: [DONE]'
        ]

        mock_handler.build_request.return_value = {"messages": []}
        mock_handler.parse_stream_chunk.side_effect = [None, "Hello", None, None]

        mock_client.invoke_openai_chat.return_value = mock_response

        llm = GatewayLLM(
            gateway_client=mock_client,
            provider_handler=mock_handler,
            model_id="gpt-4",
            provider="openai",
            model_kwargs={"streaming": True}
        )

        messages = [HumanMessage(content="Test")]
        chunks = list(llm._stream(messages))

        # Only 1 chunk with actual content
        assert len(chunks) == 1
        assert chunks[0].message.content == "Hello"
