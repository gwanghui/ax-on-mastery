"""Tests for OpenAIProviderHandler."""

import pytest
from langchain_core.messages import AIMessage
from adapters.gateway.providers.openai import OpenAIProviderHandler


class TestOpenAIBuildRequest:
    """Tests for build_request method."""

    def test_build_request_basic(self):
        """Test basic message conversion to OpenAI format."""
        handler = OpenAIProviderHandler()

        messages = [{"role": "user", "content": "Hello"}]
        model_kwargs = {"temperature": 0.7, "max_tokens": 1000}

        request = handler.build_request(messages, model_kwargs)

        assert request["messages"] == messages
        assert request["temperature"] == 0.7
        assert request["max_tokens"] == 1000

    def test_build_request_with_streaming(self):
        """Test streaming parameter mapping."""
        handler = OpenAIProviderHandler()

        messages = [{"role": "user", "content": "Test"}]
        model_kwargs = {"streaming": True}

        request = handler.build_request(messages, model_kwargs)

        assert request["stream"] is True

    def test_build_request_with_top_p(self):
        """Test top_p parameter."""
        handler = OpenAIProviderHandler()

        messages = [{"role": "user", "content": "Test"}]
        model_kwargs = {"top_p": 0.9}

        request = handler.build_request(messages, model_kwargs)

        assert request["top_p"] == 0.9

    def test_build_request_multiple_messages(self):
        """Test multiple messages."""
        handler = OpenAIProviderHandler()

        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi!"},
            {"role": "user", "content": "How are you?"}
        ]
        model_kwargs = {}

        request = handler.build_request(messages, model_kwargs)

        assert request["messages"] == messages


class TestOpenAIParseResponse:
    """Tests for parse_response method."""

    def test_parse_response_basic(self):
        """Test basic response parsing."""
        handler = OpenAIProviderHandler()

        response = {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": "Hello there!"
                }
            }],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 5,
                "total_tokens": 15
            }
        }

        ai_message = handler.parse_response(response)

        assert isinstance(ai_message, AIMessage)
        assert ai_message.content == "Hello there!"
        assert ai_message.usage_metadata["input_tokens"] == 10
        assert ai_message.usage_metadata["output_tokens"] == 5
        assert ai_message.usage_metadata["total_tokens"] == 15

    def test_parse_response_empty_choices(self):
        """Test parsing response with empty choices."""
        handler = OpenAIProviderHandler()

        response = {
            "choices": [],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        }

        with pytest.raises(ValueError, match="Empty response from OpenAI API"):
            handler.parse_response(response)

    def test_parse_response_missing_usage(self):
        """Test parsing response with missing usage data."""
        handler = OpenAIProviderHandler()

        response = {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": "Test"
                }
            }],
            "usage": {}
        }

        ai_message = handler.parse_response(response)

        assert ai_message.content == "Test"
        assert ai_message.usage_metadata["input_tokens"] == 0
        assert ai_message.usage_metadata["output_tokens"] == 0
        assert ai_message.usage_metadata["total_tokens"] == 0


class TestOpenAIParseStreamChunk:
    """Tests for parse_stream_chunk method."""

    def test_parse_stream_chunk_basic(self):
        """Test basic streaming chunk parsing."""
        handler = OpenAIProviderHandler()

        chunk_line = 'data: {"choices":[{"delta":{"content":"Hello"}}]}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text == "Hello"

    def test_parse_stream_chunk_done(self):
        """Test [DONE] chunk handling."""
        handler = OpenAIProviderHandler()

        chunk_line = 'data: [DONE]'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None

    def test_parse_stream_chunk_empty_content(self):
        """Test chunk with empty content."""
        handler = OpenAIProviderHandler()

        chunk_line = 'data: {"choices":[{"delta":{"content":""}}]}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None

    def test_parse_stream_chunk_no_choices(self):
        """Test chunk with no choices."""
        handler = OpenAIProviderHandler()

        chunk_line = 'data: {"choices":[]}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None

    def test_parse_stream_chunk_invalid_json(self):
        """Test invalid JSON chunk handling."""
        handler = OpenAIProviderHandler()

        chunk_line = 'data: {invalid json}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None

    def test_parse_stream_chunk_no_data_prefix(self):
        """Test chunk without data: prefix."""
        handler = OpenAIProviderHandler()

        chunk_line = '{"choices":[{"delta":{"content":"Hello"}}]}'

        text = handler.parse_stream_chunk(chunk_line)

        assert text is None
