"""Tests for BedrockProviderHandler."""

import pytest
from langchain_core.messages import AIMessage
from adapters.gateway.providers.bedrock import BedrockProviderHandler


class TestBedrockBuildRequest:
    """Tests for build_request method."""

    def test_build_request_basic(self):
        """Test basic message conversion to Bedrock format."""
        handler = BedrockProviderHandler()

        messages = [{"role": "user", "content": "Hello"}]
        model_kwargs = {"temperature": 0.7, "max_tokens": 1000}

        request = handler.build_request(messages, model_kwargs)

        assert request["messages"] == [
            {"role": "user", "content": [{"text": "Hello"}]}
        ]
        assert request["inferenceConfig"]["temperature"] == 0.7
        assert request["inferenceConfig"]["maxTokens"] == 1000

    def test_build_request_no_inference_config(self):
        """Test request without inference config parameters."""
        handler = BedrockProviderHandler()

        messages = [{"role": "user", "content": "Hello"}]
        model_kwargs = {}

        request = handler.build_request(messages, model_kwargs)

        assert "inferenceConfig" not in request
        assert request["messages"] == [
            {"role": "user", "content": [{"text": "Hello"}]}
        ]

    def test_build_request_with_system_prompt(self):
        """Test system prompt inclusion."""
        handler = BedrockProviderHandler()

        messages = [{"role": "user", "content": "Hello"}]
        model_kwargs = {"system": "You are a helpful assistant."}

        request = handler.build_request(messages, model_kwargs)

        assert "system" in request
        assert request["system"] == [{"text": "You are a helpful assistant."}]

    def test_build_request_multiple_messages(self):
        """Test multiple message conversion."""
        handler = BedrockProviderHandler()

        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
            {"role": "user", "content": "How are you?"}
        ]
        model_kwargs = {}

        request = handler.build_request(messages, model_kwargs)

        assert len(request["messages"]) == 3
        assert request["messages"][0]["role"] == "user"
        assert request["messages"][1]["role"] == "assistant"
        assert request["messages"][2]["role"] == "user"

    def test_build_request_with_top_p(self):
        """Test top_p parameter mapping."""
        handler = BedrockProviderHandler()

        messages = [{"role": "user", "content": "Test"}]
        model_kwargs = {"top_p": 0.9}

        request = handler.build_request(messages, model_kwargs)

        assert request["inferenceConfig"]["topP"] == 0.9

    def test_build_request_list_content(self):
        """Test list-format content."""
        handler = BedrockProviderHandler()

        messages = [{"role": "user", "content": [{"text": "Hello"}]}]
        model_kwargs = {}

        request = handler.build_request(messages, model_kwargs)

        assert request["messages"][0]["content"] == [{"text": "Hello"}]


class TestBedrockParseResponse:
    """Tests for parse_response method."""

    def test_parse_response_basic(self):
        """Test basic response parsing."""
        handler = BedrockProviderHandler()

        response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Hi there!"}]
                }
            },
            "usage": {
                "inputTokens": 10,
                "outputTokens": 5,
                "totalTokens": 15
            }
        }

        ai_message = handler.parse_response(response)

        assert isinstance(ai_message, AIMessage)
        assert ai_message.content == "Hi there!"
        assert ai_message.usage_metadata["input_tokens"] == 10
        assert ai_message.usage_metadata["output_tokens"] == 5
        assert ai_message.usage_metadata["total_tokens"] == 15

    def test_parse_response_multiple_content_blocks(self):
        """Test parsing response with multiple content blocks."""
        handler = BedrockProviderHandler()

        response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {"text": "Hello "},
                        {"text": "World"}
                    ]
                }
            },
            "usage": {
                "inputTokens": 5,
                "outputTokens": 3,
                "totalTokens": 8
            }
        }

        ai_message = handler.parse_response(response)

        assert ai_message.content == "Hello World"

    def test_parse_response_empty_usage(self):
        """Test parsing response with missing usage data."""
        handler = BedrockProviderHandler()

        response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Test"}]
                }
            },
            "usage": {}
        }

        ai_message = handler.parse_response(response)

        assert ai_message.content == "Test"
        assert ai_message.usage_metadata["input_tokens"] == 0
        assert ai_message.usage_metadata["output_tokens"] == 0
        assert ai_message.usage_metadata["total_tokens"] == 0

    def test_parse_response_with_all_fields(self):
        """Test parsing response with all fields populated."""
        handler = BedrockProviderHandler()

        response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Complete response"}]
                }
            },
            "usage": {
                "inputTokens": 100,
                "outputTokens": 50,
                "totalTokens": 150
            },
            "stopReason": "endTurn"
        }

        ai_message = handler.parse_response(response)

        assert isinstance(ai_message, AIMessage)
        assert ai_message.content == "Complete response"
        assert ai_message.usage_metadata["input_tokens"] == 100
        assert ai_message.usage_metadata["output_tokens"] == 50
        assert ai_message.usage_metadata["total_tokens"] == 150


class TestBedrockParseStreamChunk:
    """Tests for parse_stream_chunk method."""

    def test_parse_stream_chunk_basic(self):
        """Test basic streaming chunk parsing."""
        handler = BedrockProviderHandler()

        chunk_line = 'data: {"contentBlockDelta":{"delta":{"text":"Hello"},"contentBlockIndex":0}}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text == "Hello"

    def test_parse_stream_chunk_done(self):
        """Test [DONE] chunk handling."""
        handler = BedrockProviderHandler()

        chunk_line = 'data: [DONE]'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None

    def test_parse_stream_chunk_empty_text(self):
        """Test chunk with empty text."""
        handler = BedrockProviderHandler()

        chunk_line = 'data: {"contentBlockDelta":{"delta":{"text":""},"contentBlockIndex":0}}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None

    def test_parse_stream_chunk_invalid_json(self):
        """Test invalid JSON chunk handling."""
        handler = BedrockProviderHandler()

        chunk_line = 'data: {invalid json}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None

    def test_parse_stream_chunk_no_data_prefix(self):
        """Test chunk without data: prefix."""
        handler = BedrockProviderHandler()

        chunk_line = '{"contentBlockDelta":{"delta":{"text":"Hello"}}}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None

    def test_parse_stream_chunk_empty_line(self):
        """Test empty line handling."""
        handler = BedrockProviderHandler()

        chunk_line = ''

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None
