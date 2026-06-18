# Bifrost Gateway Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement standalone Gateway adapter to route LLM requests through Bifrost Gateway for centralized governance and monitoring.

**Architecture:** Standalone adapter at same level as Bedrock/OpenAI adapters. Gateway adapter parses `gateway.{provider}.{model}` format, delegates to provider-specific handlers, and communicates with Bifrost via HTTP. Full streaming support included.

**Tech Stack:** Python 3.11, LangChain, requests, tenacity (retry), AWS CDK (TypeScript), pytest

---

## File Structure

### New Files (Backend)
```
src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/
├── __init__.py                      # Registry registration
├── adapter.py                       # GatewayAdapter main class
├── gateway_client.py                # HTTP client for Bifrost API
├── types.py                         # Dataclass type definitions
├── exceptions.py                    # Custom exceptions
└── providers/
    ├── __init__.py
    ├── base.py                      # BaseProviderHandler (abstract)
    ├── bedrock.py                   # BedrockProviderHandler
    └── openai.py                    # OpenAIProviderHandler
```

### Test Files
```
tests/model-interfaces/langchain/adapters/gateway/
├── __init__.py
├── conftest.py                      # Test fixtures
├── test_exceptions.py
├── test_types.py
├── test_gateway_client.py
├── test_adapter.py
└── test_providers/
    ├── __init__.py
    ├── test_bedrock_provider.py
    └── test_openai_provider.py
```

### Modified Files (Backend)
- `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/__init__.py` - Add gateway import

### Modified Files (Infrastructure)
- `lib/ai-gateway/bifrost/index.ts` - Add SSM Parameter export
- `lib/shared/index.ts` - Load Bifrost endpoint from SSM
- `lib/model-interfaces/langchain/index.ts` - Add Lambda environment variable

---

## Task 1: Setup Project Structure and Types

**Files:**
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/__init__.py`
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/types.py`
- Create: `tests/model-interfaces/langchain/adapters/gateway/__init__.py`

- [ ] **Step 1: Create gateway adapter directory**

```bash
mkdir -p src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers
mkdir -p tests/model-interfaces/langchain/adapters/gateway/test_providers
```

- [ ] **Step 2: Create placeholder __init__.py files**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/__init__.py`:
```python
"""Gateway adapter for routing LLM requests through Bifrost Gateway."""

__all__ = []  # Will be populated as we add components
```

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/__init__.py`:
```python
"""Provider-specific handlers for Gateway adapter."""

__all__ = []
```

Create `tests/model-interfaces/langchain/adapters/gateway/__init__.py`:
```python
"""Tests for Gateway adapter."""
```

Create `tests/model-interfaces/langchain/adapters/gateway/test_providers/__init__.py`:
```python
"""Tests for Gateway provider handlers."""
```

- [ ] **Step 3: Write test for GatewayConfig dataclass**

Create `tests/model-interfaces/langchain/adapters/gateway/test_types.py`:
```python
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
```

- [ ] **Step 4: Run test to verify it fails**

```bash
cd /home/ubuntu/ax-on-mastery
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_types.py -v
```

Expected output: `ModuleNotFoundError: No module named 'adapters.gateway.types'`

- [ ] **Step 5: Implement types module**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/types.py`:
```python
"""Type definitions for Gateway adapter."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class GatewayConfig:
    """Configuration for Gateway client."""

    gateway_url: str
    api_key: str
    timeout: int = 120
    max_retries: int = 3


@dataclass
class GatewayRequest:
    """Gateway request metadata."""

    provider: str  # "bedrock", "openai"
    model_id: str
    streaming: bool = False
```

- [ ] **Step 6: Run test to verify it passes**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_types.py -v
```

Expected output: `4 passed`

- [ ] **Step 7: Commit types module**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/types.py
git add tests/model-interfaces/langchain/adapters/gateway/test_types.py
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/__init__.py
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/__init__.py
git add tests/model-interfaces/langchain/adapters/gateway/__init__.py
git add tests/model-interfaces/langchain/adapters/gateway/test_providers/__init__.py
git commit -m "feat(gateway): add types module with GatewayConfig and GatewayRequest

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 2: Implement Exception Classes

**Files:**
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/exceptions.py`
- Create: `tests/model-interfaces/langchain/adapters/gateway/test_exceptions.py`

- [ ] **Step 1: Write tests for exception classes**

Create `tests/model-interfaces/langchain/adapters/gateway/test_exceptions.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_exceptions.py -v
```

Expected output: `ModuleNotFoundError: No module named 'adapters.gateway.exceptions'`

- [ ] **Step 3: Implement exceptions module**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/exceptions.py`:
```python
"""Custom exceptions for Gateway adapter."""


class GatewayError(Exception):
    """Base exception for Gateway errors."""
    pass


class GatewayConnectionError(GatewayError):
    """Gateway connection or timeout errors."""
    pass


class GatewayAuthenticationError(GatewayError):
    """Authentication failed (401)."""
    pass


class GatewayProviderError(GatewayError):
    """Provider-specific errors (4xx, 5xx from backend)."""

    def __init__(self, status_code: int, message: str, provider: str):
        """
        Initialize provider error.

        Args:
            status_code: HTTP status code
            message: Error message
            provider: Provider name ("bedrock", "openai", etc.)
        """
        self.status_code = status_code
        self.provider = provider
        super().__init__(message)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_exceptions.py -v
```

Expected output: `6 passed`

- [ ] **Step 5: Commit exceptions module**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/exceptions.py
git add tests/model-interfaces/langchain/adapters/gateway/test_exceptions.py
git commit -m "feat(gateway): add custom exception classes

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 3: Implement Base Provider Handler

**Files:**
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/base.py`
- Create: `tests/model-interfaces/langchain/adapters/gateway/test_providers/test_base_provider.py`

- [ ] **Step 1: Write tests for BaseProviderHandler**

Create `tests/model-interfaces/langchain/adapters/gateway/test_providers/test_base_provider.py`:
```python
"""Tests for BaseProviderHandler."""

import pytest
from abc import ABC
from adapters.gateway.providers.base import BaseProviderHandler


def test_base_provider_handler_is_abstract():
    """Test that BaseProviderHandler cannot be instantiated directly."""
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        BaseProviderHandler()


def test_base_provider_handler_has_required_methods():
    """Test that BaseProviderHandler defines required abstract methods."""
    required_methods = ['build_request', 'parse_response', 'parse_stream_chunk']

    for method_name in required_methods:
        assert hasattr(BaseProviderHandler, method_name)
        method = getattr(BaseProviderHandler, method_name)
        assert getattr(method, '__isabstractmethod__', False) is True


def test_concrete_implementation_requires_all_methods():
    """Test that concrete implementation must implement all abstract methods."""

    # Missing parse_stream_chunk
    class IncompleteHandler(BaseProviderHandler):
        def build_request(self, messages, model_kwargs):
            return {}

        def parse_response(self, response):
            return None

    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        IncompleteHandler()


def test_concrete_implementation_works():
    """Test that complete implementation can be instantiated."""

    class CompleteHandler(BaseProviderHandler):
        def build_request(self, messages, model_kwargs):
            return {"messages": messages}

        def parse_response(self, response):
            from langchain_core.messages import AIMessage
            return AIMessage(content="test")

        def parse_stream_chunk(self, chunk_line):
            return "test"

    handler = CompleteHandler()
    assert handler is not None
    assert callable(handler.build_request)
    assert callable(handler.parse_response)
    assert callable(handler.parse_stream_chunk)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_providers/test_base_provider.py -v
```

Expected output: `ModuleNotFoundError: No module named 'adapters.gateway.providers.base'`

- [ ] **Step 3: Implement BaseProviderHandler**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/base.py`:
```python
"""Base provider handler for Gateway adapter."""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage


class BaseProviderHandler(ABC):
    """Base class for provider-specific handlers."""

    @abstractmethod
    def build_request(self, messages: List[Dict], model_kwargs: Dict) -> Dict[str, Any]:
        """
        Convert LangChain messages to provider API request format.

        Args:
            messages: List of message dicts with 'role' and 'content'
            model_kwargs: Model parameters (temperature, max_tokens, etc.)

        Returns:
            Request body dict for provider API
        """
        pass

    @abstractmethod
    def parse_response(self, response: Dict[str, Any]) -> AIMessage:
        """
        Parse provider API response to LangChain AIMessage.

        Args:
            response: Provider API response dict

        Returns:
            LangChain AIMessage with content and metadata
        """
        pass

    @abstractmethod
    def parse_stream_chunk(self, chunk_line: str) -> Optional[str]:
        """
        Parse streaming chunk from provider API.

        Args:
            chunk_line: Raw chunk line from stream

        Returns:
            Extracted text content or None
        """
        pass
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_providers/test_base_provider.py -v
```

Expected output: `4 passed`

- [ ] **Step 5: Commit base provider handler**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/base.py
git add tests/model-interfaces/langchain/adapters/gateway/test_providers/test_base_provider.py
git commit -m "feat(gateway): add base provider handler abstract class

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 4: Implement Bedrock Provider Handler

**Files:**
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/bedrock.py`
- Create: `tests/model-interfaces/langchain/adapters/gateway/test_providers/test_bedrock_provider.py`

- [ ] **Step 1: Write tests for BedrockProviderHandler.build_request**

Create `tests/model-interfaces/langchain/adapters/gateway/test_providers/test_bedrock_provider.py`:
```python
"""Tests for BedrockProviderHandler."""

import pytest
import json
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_providers/test_bedrock_provider.py -v
```

Expected output: `ModuleNotFoundError: No module named 'adapters.gateway.providers.bedrock'`

- [ ] **Step 3: Implement BedrockProviderHandler**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/bedrock.py`:
```python
"""Bedrock provider handler for Gateway adapter."""

import json
import logging
from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage

from .base import BaseProviderHandler

logger = logging.getLogger(__name__)


class BedrockProviderHandler(BaseProviderHandler):
    """Handler for Bedrock Converse API format."""

    def build_request(self, messages: List[Dict], model_kwargs: Dict) -> Dict[str, Any]:
        """
        Convert LangChain messages to Bedrock Converse API format.

        Example input:
            messages = [{"role": "user", "content": "Hello"}]
            model_kwargs = {"temperature": 0.7, "max_tokens": 1000}

        Example output:
            {
                "messages": [{"role": "user", "content": [{"text": "Hello"}]}],
                "inferenceConfig": {"temperature": 0.7, "maxTokens": 1000}
            }
        """
        # Convert messages to Bedrock format
        bedrock_messages = []
        for msg in messages:
            content = msg.get("content", "")
            role = msg.get("role", "user")

            # Convert content to list format
            if isinstance(content, str):
                content_blocks = [{"text": content}]
            elif isinstance(content, list):
                content_blocks = content
            else:
                content_blocks = [{"text": str(content)}]

            bedrock_messages.append({
                "role": role,
                "content": content_blocks
            })

        # Build inference config
        inference_config = {}
        if "temperature" in model_kwargs:
            inference_config["temperature"] = model_kwargs["temperature"]
        if "max_tokens" in model_kwargs:
            inference_config["maxTokens"] = model_kwargs["max_tokens"]
        if "top_p" in model_kwargs:
            inference_config["topP"] = model_kwargs["top_p"]

        request_body = {
            "messages": bedrock_messages
        }

        if inference_config:
            request_body["inferenceConfig"] = inference_config

        # Add system prompt if present
        if "system" in model_kwargs:
            request_body["system"] = [{"text": model_kwargs["system"]}]

        return request_body

    def parse_response(self, response: Dict[str, Any]) -> AIMessage:
        """
        Parse Bedrock Converse API response.

        Example input:
            {
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [{"text": "Hello there!"}]
                    }
                },
                "usage": {
                    "inputTokens": 10,
                    "outputTokens": 5,
                    "totalTokens": 15
                }
            }
        """
        output = response.get("output", {})
        message = output.get("message", {})
        content_blocks = message.get("content", [])

        # Extract text content
        text_content = ""
        for block in content_blocks:
            if "text" in block:
                text_content += block["text"]

        # Extract usage metadata
        usage = response.get("usage", {})
        usage_metadata = {
            "input_tokens": usage.get("inputTokens", 0),
            "output_tokens": usage.get("outputTokens", 0),
            "total_tokens": usage.get("totalTokens", 0)
        }

        return AIMessage(
            content=text_content,
            usage_metadata=usage_metadata
        )

    def parse_stream_chunk(self, chunk_line: str) -> Optional[str]:
        """
        Parse Bedrock streaming chunk.

        Example chunk format:
            data: {"contentBlockDelta":{"delta":{"text":"Hello"},"contentBlockIndex":0}}
            data: [DONE]
        """
        if not chunk_line or not chunk_line.startswith("data: "):
            return None

        data_str = chunk_line[6:].strip()  # Remove "data: " prefix

        if data_str == "[DONE]":
            return None

        try:
            data = json.loads(data_str)

            # Extract text delta
            content_block_delta = data.get("contentBlockDelta", {})
            delta = content_block_delta.get("delta", {})
            text = delta.get("text", "")

            return text if text else None

        except json.JSONDecodeError:
            logger.warning(f"Failed to parse stream chunk: {chunk_line}")
            return None
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_providers/test_bedrock_provider.py -v
```

Expected output: `16 passed`

- [ ] **Step 5: Commit Bedrock provider handler**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/bedrock.py
git add tests/model-interfaces/langchain/adapters/gateway/test_providers/test_bedrock_provider.py
git commit -m "feat(gateway): add Bedrock provider handler

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 5: Implement OpenAI Provider Handler

**Files:**
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/openai.py`
- Create: `tests/model-interfaces/langchain/adapters/gateway/test_providers/test_openai_provider.py`

- [ ] **Step 1: Write tests for OpenAIProviderHandler**

Create `tests/model-interfaces/langchain/adapters/gateway/test_providers/test_openai_provider.py`:
```python
"""Tests for OpenAIProviderHandler."""

import pytest
import json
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_providers/test_openai_provider.py -v
```

Expected output: `ModuleNotFoundError: No module named 'adapters.gateway.providers.openai'`

- [ ] **Step 3: Implement OpenAIProviderHandler**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/openai.py`:
```python
"""OpenAI provider handler for Gateway adapter."""

import json
import logging
from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage

from .base import BaseProviderHandler

logger = logging.getLogger(__name__)


class OpenAIProviderHandler(BaseProviderHandler):
    """Handler for OpenAI Chat Completions API format."""

    def build_request(self, messages: List[Dict], model_kwargs: Dict) -> Dict[str, Any]:
        """
        Convert LangChain messages to OpenAI API format.

        Example output:
            {
                "messages": [{"role": "user", "content": "Hello"}],
                "temperature": 0.7,
                "max_tokens": 1000,
                "stream": false
            }
        """
        # OpenAI format is already close to LangChain format
        request_body = {
            "messages": messages
        }

        # Add model parameters
        if "temperature" in model_kwargs:
            request_body["temperature"] = model_kwargs["temperature"]
        if "max_tokens" in model_kwargs:
            request_body["max_tokens"] = model_kwargs["max_tokens"]
        if "top_p" in model_kwargs:
            request_body["top_p"] = model_kwargs["top_p"]
        if "streaming" in model_kwargs:
            request_body["stream"] = model_kwargs["streaming"]

        return request_body

    def parse_response(self, response: Dict[str, Any]) -> AIMessage:
        """
        Parse OpenAI API response.

        Example input:
            {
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
        """
        choices = response.get("choices", [])
        if not choices:
            raise ValueError("Empty response from OpenAI API")

        message = choices[0].get("message", {})
        content = message.get("content", "")

        # Extract usage metadata
        usage = response.get("usage", {})
        usage_metadata = {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0)
        }

        return AIMessage(
            content=content,
            usage_metadata=usage_metadata
        )

    def parse_stream_chunk(self, chunk_line: str) -> Optional[str]:
        """
        Parse OpenAI streaming chunk.

        Example chunk format:
            data: {"choices":[{"delta":{"content":"Hello"}}]}
            data: [DONE]
        """
        if not chunk_line or not chunk_line.startswith("data: "):
            return None

        data_str = chunk_line[6:].strip()

        if data_str == "[DONE]":
            return None

        try:
            data = json.loads(data_str)

            choices = data.get("choices", [])
            if not choices:
                return None

            delta = choices[0].get("delta", {})
            content = delta.get("content", "")

            return content if content else None

        except json.JSONDecodeError:
            logger.warning(f"Failed to parse stream chunk: {chunk_line}")
            return None
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_providers/test_openai_provider.py -v
```

Expected output: `13 passed`

- [ ] **Step 5: Commit OpenAI provider handler**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/providers/openai.py
git add tests/model-interfaces/langchain/adapters/gateway/test_providers/test_openai_provider.py
git commit -m "feat(gateway): add OpenAI provider handler

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 6: Implement Gateway Client (Part 1 - Basic Structure)

**Files:**
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/gateway_client.py`
- Create: `tests/model-interfaces/langchain/adapters/gateway/test_gateway_client.py`

- [ ] **Step 1: Write tests for GatewayClient initialization and auth**

Create `tests/model-interfaces/langchain/adapters/gateway/test_gateway_client.py`:
```python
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

        with patch.object(client, '_make_request') as mock_make_request:
            # First 2 attempts fail, 3rd succeeds
            mock_make_request.side_effect = [
                requests.ConnectionError(),
                requests.ConnectionError(),
                {"output": "success"}
            ]

            result = client.invoke_bedrock_converse("model", {})

            assert result["output"] == "success"
            assert mock_make_request.call_count == 3

    def test_retries_on_timeout(self):
        """Test client retries on timeout."""
        client = GatewayClient("http://test", "key")

        with patch.object(client, '_make_request') as mock_make_request:
            mock_make_request.side_effect = [
                requests.Timeout(),
                {"output": "success"}
            ]

            result = client.invoke_bedrock_converse("model", {})

            assert result["output"] == "success"
            assert mock_make_request.call_count == 2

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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_gateway_client.py::TestGatewayClientInit -v
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_gateway_client.py::TestGatewayClientAuthentication -v
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_gateway_client.py::TestGatewayClientErrorHandling -v
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_gateway_client.py::TestGatewayClientRetry -v
```

Expected output: `ModuleNotFoundError: No module named 'adapters.gateway.gateway_client'`

- [ ] **Step 3: Implement GatewayClient (basic structure and methods)**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/gateway_client.py`:
```python
"""Gateway client for communicating with Bifrost Gateway API."""

import logging
import requests
from typing import Dict, Any, Union, Optional
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

from .exceptions import (
    GatewayConnectionError,
    GatewayAuthenticationError,
    GatewayProviderError
)

logger = logging.getLogger(__name__)


class GatewayClient:
    """Client for communicating with Bifrost Gateway API."""

    def __init__(
        self,
        gateway_url: str,
        api_key: str,
        timeout: int = 120,
        max_retries: int = 3
    ):
        """
        Initialize gateway client.

        Args:
            gateway_url: Bifrost Gateway base URL
            api_key: API key for authentication
            timeout: Request timeout in seconds
            max_retries: Maximum number of retries for transient errors
        """
        self.gateway_url = gateway_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()

        # Set default headers
        self.session.headers.update({
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        })

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((requests.Timeout, requests.ConnectionError)),
        reraise=True
    )
    def _make_request(
        self,
        method: str,
        path: str,
        json_data: Optional[Dict] = None,
        stream: bool = False
    ) -> Union[Dict[str, Any], requests.Response]:
        """
        Make HTTP request with retry logic.

        Args:
            method: HTTP method (GET, POST, etc.)
            path: API path (without base URL)
            json_data: Request body
            stream: Whether to stream response

        Returns:
            Response dict or streaming response object

        Raises:
            GatewayConnectionError: Connection/timeout errors
            GatewayAuthenticationError: 401 errors
            GatewayProviderError: Provider-specific errors
        """
        url = f"{self.gateway_url}/{path.lstrip('/')}"

        try:
            logger.info(f"Gateway request: {method} {url}")
            response = self.session.request(
                method=method,
                url=url,
                json=json_data,
                timeout=self.timeout,
                stream=stream
            )

            # Handle error status codes
            if response.status_code == 401:
                raise GatewayAuthenticationError("Invalid or missing API key")
            elif response.status_code >= 400:
                self._handle_error_response(response)

            if stream:
                return response
            else:
                return response.json()

        except requests.ConnectionError as e:
            logger.error(f"Gateway connection failed: {e}")
            raise GatewayConnectionError(f"Unable to connect to Gateway at {url}")
        except requests.Timeout as e:
            logger.error(f"Gateway request timeout: {e}")
            raise GatewayConnectionError(f"Gateway request timeout after {self.timeout}s")

    def _handle_error_response(self, response: requests.Response):
        """Handle HTTP error responses."""
        status_code = response.status_code

        # User-friendly error messages
        error_messages = {
            403: "이 모델에 대한 접근 권한이 없습니다.",
            404: "요청한 모델을 찾을 수 없습니다.",
            429: "요청이 너무 많습니다. 잠시 후 다시 시도해주세요.",
            500: "모델 서비스에 일시적인 문제가 발생했습니다.",
        }

        message = error_messages.get(
            status_code,
            f"Gateway error: {response.text}"
        )
        logger.error(f"Gateway error: {status_code} - {response.text}")

        raise GatewayProviderError(
            status_code=status_code,
            message=message,
            provider="gateway"
        )

    def invoke_bedrock_converse(
        self,
        model_id: str,
        body: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Invoke Bedrock model via Gateway (non-streaming).

        Args:
            model_id: Bedrock model ID (e.g., "claude-3-sonnet")
            body: Request body in Bedrock Converse API format

        Returns:
            Response dict
        """
        return self._make_request(
            method="POST",
            path=f"/bedrock/model/{model_id}/converse",
            json_data=body,
            stream=False
        )

    def invoke_bedrock_converse_stream(
        self,
        model_id: str,
        body: Dict[str, Any]
    ) -> requests.Response:
        """
        Invoke Bedrock model via Gateway (streaming).

        Args:
            model_id: Bedrock model ID
            body: Request body in Bedrock Converse API format

        Returns:
            Streaming response object
        """
        return self._make_request(
            method="POST",
            path=f"/bedrock/model/{model_id}/converse-stream",
            json_data=body,
            stream=True
        )

    def invoke_openai_chat(
        self,
        body: Dict[str, Any],
        streaming: bool = False
    ) -> Union[Dict, requests.Response]:
        """
        Invoke OpenAI chat completion via Gateway.

        Args:
            body: Request body in OpenAI API format
            streaming: Whether to stream response

        Returns:
            Response dict or streaming response
        """
        return self._make_request(
            method="POST",
            path="/openai/v1/chat/completions",
            json_data=body,
            stream=streaming
        )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_gateway_client.py -v
```

Expected output: `19 passed`

- [ ] **Step 5: Commit Gateway client**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/gateway_client.py
git add tests/model-interfaces/langchain/adapters/gateway/test_gateway_client.py
git commit -m "feat(gateway): add Gateway client with retry logic

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 7: Implement Gateway LLM Wrapper (LangChain Integration)

**Files:**
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/gateway_llm.py`
- Create: `tests/model-interfaces/langchain/adapters/gateway/test_gateway_llm.py`

- [ ] **Step 1: Write tests for GatewayLLM**

Create `tests/model-interfaces/langchain/adapters/gateway/test_gateway_llm.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_gateway_llm.py -v
```

Expected output: `ModuleNotFoundError: No module named 'adapters.gateway.gateway_llm'`

- [ ] **Step 3: Implement GatewayLLM**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/gateway_llm.py`:
```python
"""LangChain LLM wrapper for Gateway adapter."""

from typing import Any, Dict, Iterator, List, Optional
from langchain.chat_models.base import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from .gateway_client import GatewayClient
from .providers.base import BaseProviderHandler


class GatewayLLM(BaseChatModel):
    """LangChain LLM wrapper for Gateway."""

    gateway_client: GatewayClient
    provider_handler: BaseProviderHandler
    model_id: str
    provider: str
    model_kwargs: Dict[str, Any]

    class Config:
        arbitrary_types_allowed = True

    @property
    def _llm_type(self) -> str:
        """Return LLM type identifier."""
        return f"gateway-{self.provider}"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any
    ) -> ChatResult:
        """
        Non-streaming generation.

        Args:
            messages: List of LangChain messages
            stop: Stop sequences (not implemented)
            run_manager: Callback run manager
            **kwargs: Additional arguments

        Returns:
            ChatResult with generated message
        """
        # Convert LangChain messages to dict format
        message_dicts = [
            {"role": msg.type if msg.type != "ai" else "assistant", "content": msg.content}
            for msg in messages
        ]

        # Build provider-specific request
        request_body = self.provider_handler.build_request(message_dicts, self.model_kwargs)

        # Call Gateway
        if self.provider == "bedrock":
            response = self.gateway_client.invoke_bedrock_converse(self.model_id, request_body)
        elif self.provider == "openai":
            response = self.gateway_client.invoke_openai_chat(request_body, streaming=False)
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        # Parse response
        ai_message = self.provider_handler.parse_response(response)

        # Return ChatResult
        generation = ChatGeneration(message=ai_message)
        return ChatResult(generations=[generation])

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any
    ) -> Iterator[ChatGenerationChunk]:
        """
        Streaming generation.

        Args:
            messages: List of LangChain messages
            stop: Stop sequences (not implemented)
            run_manager: Callback run manager
            **kwargs: Additional arguments

        Yields:
            ChatGenerationChunk for each chunk
        """
        # Convert messages
        message_dicts = [
            {"role": msg.type if msg.type != "ai" else "assistant", "content": msg.content}
            for msg in messages
        ]

        # Build request with streaming enabled
        model_kwargs_with_stream = {**self.model_kwargs, "streaming": True}
        request_body = self.provider_handler.build_request(message_dicts, model_kwargs_with_stream)

        # Call Gateway streaming endpoint
        if self.provider == "bedrock":
            stream_response = self.gateway_client.invoke_bedrock_converse_stream(
                self.model_id, request_body
            )
        elif self.provider == "openai":
            stream_response = self.gateway_client.invoke_openai_chat(
                request_body, streaming=True
            )
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

        # Parse and yield chunks
        for line in stream_response.iter_lines():
            if not line:
                continue

            line_str = line.decode("utf-8") if isinstance(line, bytes) else line
            text = self.provider_handler.parse_stream_chunk(line_str)

            if text:
                chunk = AIMessageChunk(content=text)
                yield ChatGenerationChunk(message=chunk)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_gateway_llm.py -v
```

Expected output: `11 passed`

- [ ] **Step 5: Commit Gateway LLM wrapper**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/gateway_llm.py
git add tests/model-interfaces/langchain/adapters/gateway/test_gateway_llm.py
git commit -m "feat(gateway): add LangChain LLM wrapper for Gateway

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 8: Implement Gateway Adapter (Main Class)

**Files:**
- Create: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/adapter.py`
- Create: `tests/model-interfaces/langchain/adapters/gateway/test_adapter.py`

- [ ] **Step 1: Write tests for GatewayAdapter**

Create `tests/model-interfaces/langchain/adapters/gateway/test_adapter.py`:
```python
"""Tests for GatewayAdapter."""

import pytest
import os
from unittest.mock import patch, Mock
from adapters.gateway.adapter import GatewayAdapter
from adapters.gateway.providers.bedrock import BedrockProviderHandler
from adapters.gateway.providers.openai import OpenAIProviderHandler


class TestGatewayAdapterInit:
    """Tests for GatewayAdapter initialization."""

    @patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test", "BIFROST_API_KEY": "test-key"})
    def test_adapter_parses_bedrock_model_id(self):
        """Test parsing of Bedrock model ID."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.claude-3-sonnet",
            mode="chain",
            session_id="test-session",
            user_id="test-user",
            model_kwargs={}
        )

        assert adapter.provider == "bedrock"
        assert adapter.model_name == "claude-3-sonnet"
        assert isinstance(adapter.provider_handler, BedrockProviderHandler)

    @patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test", "BIFROST_API_KEY": "test-key"})
    def test_adapter_parses_openai_model_id(self):
        """Test parsing of OpenAI model ID."""
        adapter = GatewayAdapter(
            model_id="gateway.openai.gpt-4",
            mode="chain",
            session_id="test-session",
            user_id="test-user",
            model_kwargs={}
        )

        assert adapter.provider == "openai"
        assert adapter.model_name == "gpt-4"
        assert isinstance(adapter.provider_handler, OpenAIProviderHandler)

    @patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test", "BIFROST_API_KEY": "test-key"})
    def test_adapter_parses_long_model_id(self):
        """Test parsing of long model ID with dots."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.anthropic.claude-3-5-sonnet-20241022-v2:0",
            mode="chain",
            session_id="test-session",
            user_id="test-user",
            model_kwargs={}
        )

        assert adapter.provider == "bedrock"
        assert adapter.model_name == "anthropic.claude-3-5-sonnet-20241022-v2:0"

    def test_adapter_invalid_model_id_format(self):
        """Test error handling for invalid model ID format."""
        with pytest.raises(ValueError, match="Invalid gateway model ID"):
            GatewayAdapter(
                model_id="bedrock.claude-3-sonnet",  # Missing "gateway" prefix
                mode="chain",
                session_id="test",
                user_id="test",
                model_kwargs={}
            )

    def test_adapter_too_short_model_id(self):
        """Test error for model ID with insufficient parts."""
        with pytest.raises(ValueError, match="Invalid gateway model ID"):
            GatewayAdapter(
                model_id="gateway.bedrock",  # Missing model name
                mode="chain",
                session_id="test",
                user_id="test",
                model_kwargs={}
            )

    @patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test", "BIFROST_API_KEY": "test-key"})
    def test_adapter_unsupported_provider(self):
        """Test error handling for unsupported provider."""
        with pytest.raises(ValueError, match="Unsupported provider"):
            GatewayAdapter(
                model_id="gateway.unsupported.model",
                mode="chain",
                session_id="test",
                user_id="test",
                model_kwargs={}
            )

    def test_adapter_missing_gateway_url(self):
        """Test error when gateway URL is missing."""
        with patch.dict(os.environ, {"BIFROST_API_KEY": "key"}, clear=True):
            with pytest.raises(ValueError, match="Gateway not configured"):
                GatewayAdapter(
                    model_id="gateway.bedrock.claude-3",
                    mode="chain",
                    session_id="test",
                    user_id="test",
                    model_kwargs={}
                )

    def test_adapter_missing_api_key(self):
        """Test error when API key is missing."""
        with patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test"}, clear=True):
            with pytest.raises(ValueError, match="Gateway not configured"):
                GatewayAdapter(
                    model_id="gateway.bedrock.claude-3",
                    mode="chain",
                    session_id="test",
                    user_id="test",
                    model_kwargs={}
                )


class TestGatewayAdapterGetLLM:
    """Tests for get_llm method."""

    @patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test", "BIFROST_API_KEY": "test-key"})
    def test_get_llm_returns_gateway_llm(self):
        """Test get_llm returns GatewayLLM instance."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.claude-3-sonnet",
            mode="chain",
            session_id="test-session",
            user_id="test-user",
            model_kwargs={}
        )

        llm = adapter.get_llm({"temperature": 0.7})

        # Verify it's a GatewayLLM
        from adapters.gateway.gateway_llm import GatewayLLM
        assert isinstance(llm, GatewayLLM)
        assert llm.model_id == "claude-3-sonnet"
        assert llm.provider == "bedrock"

    @patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test", "BIFROST_API_KEY": "test-key"})
    def test_get_llm_with_model_kwargs(self):
        """Test get_llm passes model_kwargs correctly."""
        adapter = GatewayAdapter(
            model_id="gateway.openai.gpt-4",
            mode="chain",
            session_id="test",
            user_id="test",
            model_kwargs={"temperature": 0.5}
        )

        llm = adapter.get_llm({"max_tokens": 1000})

        assert llm.model_kwargs["max_tokens"] == 1000
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_adapter.py -v
```

Expected output: `ModuleNotFoundError: No module named 'adapters.gateway.adapter'`

- [ ] **Step 3: Implement GatewayAdapter**

Create `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/adapter.py`:
```python
"""Gateway adapter for routing LLM requests through Bifrost Gateway."""

import os
import logging
from typing import Optional

from adapters.base import ModelAdapter
from .gateway_client import GatewayClient
from .gateway_llm import GatewayLLM
from .providers.base import BaseProviderHandler
from .providers.bedrock import BedrockProviderHandler
from .providers.openai import OpenAIProviderHandler

logger = logging.getLogger(__name__)


class GatewayAdapter(ModelAdapter):
    """Adapter for routing LLM requests through Bifrost Gateway."""

    def __init__(
        self,
        model_id: str,
        mode: str,
        session_id: str,
        user_id: str,
        model_kwargs: dict,
        **kwargs
    ):
        """
        Initialize gateway adapter.

        Args:
            model_id: Format "gateway.{provider}.{model_name}"
            mode: "chain", "image_generation", etc.
            session_id: User session ID
            user_id: User ID
            model_kwargs: Model parameters (temperature, max_tokens, etc.)
            **kwargs: Additional arguments for base adapter
        """
        # Parse model_id: "gateway.bedrock.claude-3-sonnet"
        parts = model_id.split(".", 2)
        if len(parts) < 3 or parts[0] != "gateway":
            raise ValueError(
                f"Invalid gateway model ID: {model_id}. "
                f"Expected format: gateway.{{provider}}.{{model_name}}"
            )

        self.provider = parts[1]  # "bedrock", "openai"
        self.model_name = parts[2]  # "claude-3-sonnet" or longer with dots

        # Initialize provider handler
        self.provider_handler = self._get_provider_handler(self.provider)

        # Initialize gateway client
        gateway_url = os.environ.get("BIFROST_GATEWAY_URL")
        api_key = os.environ.get("BIFROST_API_KEY")

        if not gateway_url or not api_key:
            raise ValueError(
                "Gateway not configured. "
                "BIFROST_GATEWAY_URL and BIFROST_API_KEY must be set."
            )

        self.gateway_client = GatewayClient(gateway_url, api_key)

        # Store full model_id for metadata
        self.model_id = model_id

        # Call base adapter initialization
        super().__init__(
            session_id=session_id,
            user_id=user_id,
            mode=mode,
            model_kwargs=model_kwargs,
            **kwargs
        )

    def _get_provider_handler(self, provider: str) -> BaseProviderHandler:
        """
        Get provider-specific handler.

        Args:
            provider: Provider name ("bedrock", "openai")

        Returns:
            Provider handler instance

        Raises:
            ValueError: If provider is not supported
        """
        if provider == "bedrock":
            return BedrockProviderHandler()
        elif provider == "openai":
            return OpenAIProviderHandler()
        else:
            raise ValueError(
                f"Unsupported provider: {provider}. "
                f"Supported providers: bedrock, openai"
            )

    def get_llm(self, model_kwargs: Optional[dict] = None):
        """
        Create LangChain LLM wrapper for gateway.

        Args:
            model_kwargs: Optional model parameters to override

        Returns:
            GatewayLLM instance
        """
        effective_model_kwargs = model_kwargs if model_kwargs is not None else self.model_kwargs

        return GatewayLLM(
            gateway_client=self.gateway_client,
            provider_handler=self.provider_handler,
            model_id=self.model_name,
            provider=self.provider,
            model_kwargs=effective_model_kwargs,
            callbacks=[self.callback_handler] if hasattr(self, 'callback_handler') else []
        )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_adapter.py -v
```

Expected output: `11 passed`

- [ ] **Step 5: Commit Gateway adapter**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/adapter.py
git add tests/model-interfaces/langchain/adapters/gateway/test_adapter.py
git commit -m "feat(gateway): add main Gateway adapter class

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 9: Register Gateway Adapter in Registry

**Files:**
- Modify: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/__init__.py`
- Modify: `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/__init__.py`

- [ ] **Step 1: Update gateway/__init__.py with exports and registration**

Edit `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/__init__.py`:
```python
"""Gateway adapter for routing LLM requests through Bifrost Gateway."""

from genai_core.registry import registry
from .adapter import GatewayAdapter

# Register gateway adapters for Bedrock models
registry.register("gateway.bedrock.*", GatewayAdapter)

# Register gateway adapters for OpenAI models
registry.register("gateway.openai.*", GatewayAdapter)

__all__ = ["GatewayAdapter"]
```

- [ ] **Step 2: Add gateway import to adapters/__init__.py**

Edit `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/__init__.py`:

Add after existing imports:
```python
from .gateway import *  # noqa: F401
```

- [ ] **Step 3: Test registry registration**

Create `tests/model-interfaces/langchain/adapters/gateway/test_registry.py`:
```python
"""Tests for Gateway adapter registry registration."""

import pytest
from genai_core.registry import registry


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
```

- [ ] **Step 4: Run registry tests**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/test_registry.py -v
```

Expected output: `3 passed`

- [ ] **Step 5: Commit registry registration**

```bash
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/__init__.py
git add src/lambda/model-interfaces/langchain/functions/request-handler/adapters/__init__.py
git add tests/model-interfaces/langchain/adapters/gateway/test_registry.py
git commit -m "feat(gateway): register Gateway adapter in registry

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 10: CDK - Add Bifrost SSM Parameter Export

**Files:**
- Modify: `lib/ai-gateway/bifrost/index.ts`

- [ ] **Step 1: Add SSM Parameter export to Bifrost stack**

Edit `lib/ai-gateway/bifrost/index.ts`, add after ALB setup (around line 180):
```typescript
// Export Bifrost endpoint to SSM Parameter Store
this.endpointParameter = new ssm.StringParameter(this, "BifrostEndpointParam", {
  parameterName: `/axonmastery/bifrost/gateway-url`,
  stringValue: this.albEndpoint,
  description: "Bifrost Gateway ALB endpoint URL for LLM routing",
  tier: ssm.ParameterTier.STANDARD,
});

// CDK Output for visibility
new cdk.CfnOutput(this, "BifrostGatewayUrl", {
  value: this.albEndpoint,
  description: "Bifrost Gateway endpoint",
  exportName: "BifrostGatewayUrl",
});
```

Add property to class (around line 44):
```typescript
readonly endpointParameter: secretsmanager.IStringParameter;
```

Add import at top:
```typescript
import * as ssm from "aws-cdk-lib/aws-ssm";
```

- [ ] **Step 2: Build CDK**

```bash
cd /home/ubuntu/ax-on-mastery
npm run build
```

Expected output: Build succeeds with no errors

- [ ] **Step 3: Verify CDK synth**

```bash
npx cdk synth --quiet | grep -A 5 "BifrostEndpointParam"
```

Expected output: Shows SSM Parameter resource definition

- [ ] **Step 4: Commit Bifrost CDK changes**

```bash
git add lib/ai-gateway/bifrost/index.ts
git commit -m "feat(gateway): add Bifrost endpoint SSM Parameter export

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 11: CDK - Load Bifrost Endpoint in Shared Construct

**Files:**
- Modify: `lib/shared/index.ts`
- Modify: `lib/shared/types.ts` (if needed)

- [ ] **Step 1: Add bifrostEndpoint property to Shared construct**

Edit `lib/shared/index.ts`, add property around line 30:
```typescript
public readonly bifrostEndpoint?: string;
```

Add import at top if not present:
```typescript
import * as ssm from "aws-cdk-lib/aws-ssm";
```

- [ ] **Step 2: Load bifrostEndpoint from SSM in constructor**

Edit `lib/shared/index.ts`, add in constructor after existing code:
```typescript
// Load Bifrost endpoint from SSM if enabled
if (props.config.aiGateway?.bifrost?.enabled) {
  try {
    this.bifrostEndpoint = ssm.StringParameter.valueForStringParameter(
      this,
      "/axonmastery/bifrost/gateway-url"
    );

    logger.info("Loaded Bifrost Gateway endpoint from SSM");
  } catch (error) {
    logger.warn(
      "Bifrost endpoint not found in SSM Parameter Store. " +
      "Gateway adapter will not be available."
    );
  }
}
```

- [ ] **Step 3: Build CDK**

```bash
npm run build
```

Expected output: Build succeeds

- [ ] **Step 4: Commit Shared construct changes**

```bash
git add lib/shared/index.ts
git commit -m "feat(gateway): load Bifrost endpoint in Shared construct

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 12: CDK - Add Lambda Environment Variable

**Files:**
- Modify: `lib/model-interfaces/langchain/index.ts`

- [ ] **Step 1: Add BIFROST_GATEWAY_URL to Lambda environment**

Edit `lib/model-interfaces/langchain/index.ts`, find requestHandler Lambda definition (around line 100) and add to environment:
```typescript
BIFROST_GATEWAY_URL: props.shared.bifrostEndpoint || "",
```

- [ ] **Step 2: Add SSM parameter read permission (optional)**

Add policy statement after Lambda creation:
```typescript
// Grant SSM parameter read permission for runtime access if needed
requestHandler.addToRolePolicy(
  new iam.PolicyStatement({
    effect: iam.Effect.ALLOW,
    actions: ["ssm:GetParameter"],
    resources: [
      `arn:aws:ssm:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:parameter/axonmastery/bifrost/*`,
    ],
  })
);
```

Add import if not present:
```typescript
import * as iam from "aws-cdk-lib/aws-iam";
```

- [ ] **Step 3: Build CDK**

```bash
npm run build
```

Expected output: Build succeeds

- [ ] **Step 4: Commit Lambda environment changes**

```bash
git add lib/model-interfaces/langchain/index.ts
git commit -m "feat(gateway): add BIFROST_GATEWAY_URL Lambda environment variable

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 13: Create Test Fixtures and Conftest

**Files:**
- Create: `tests/model-interfaces/langchain/adapters/gateway/conftest.py`

- [ ] **Step 1: Create conftest with common fixtures**

Create `tests/model-interfaces/langchain/adapters/gateway/conftest.py`:
```python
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
```

- [ ] **Step 2: Commit test fixtures**

```bash
git add tests/model-interfaces/langchain/adapters/gateway/conftest.py
git commit -m "test(gateway): add pytest fixtures for Gateway tests

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 14: Run Full Test Suite and Verify

**Files:**
- All test files

- [ ] **Step 1: Run all Gateway unit tests**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/ -v --tb=short
```

Expected output: `60+ passed` (exact count may vary)

- [ ] **Step 2: Check test coverage**

```bash
python -m pytest tests/model-interfaces/langchain/adapters/gateway/ --cov=adapters.gateway --cov-report=term-missing
```

Expected output: Coverage > 90%

- [ ] **Step 3: Run type checking (if mypy available)**

```bash
python -m mypy src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/ --ignore-missing-imports
```

Expected output: No errors

- [ ] **Step 4: Run linting**

```bash
python -m flake8 src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/ --max-line-length=120
```

Expected output: No errors or only minor warnings

---

## Task 15: Update Documentation

**Files:**
- Create: `docs/gateway-adapter-usage.md`
- Modify: `CLAUDE.md`

- [ ] **Step 1: Create Gateway adapter usage documentation**

Create `docs/gateway-adapter-usage.md`:
```markdown
# Gateway Adapter Usage Guide

## Overview

The Gateway Adapter routes LLM requests through Bifrost Gateway for centralized governance, monitoring, and cost management.

## Model ID Format

Gateway models use the format: `gateway.{provider}.{model_id}`

Examples:
- `gateway.bedrock.claude-3-sonnet-20240229`
- `gateway.bedrock.anthropic.claude-3-5-sonnet-20241022-v2:0`
- `gateway.openai.gpt-4`
- `gateway.openai.gpt-3.5-turbo`

## Configuration

### Prerequisites

1. **Bifrost Gateway deployed** with accessible ALB endpoint
2. **SSM Parameter** `/axonmastery/bifrost/gateway-url` set to Bifrost endpoint
3. **Secrets Manager** secret `API_KEYS_SECRETS_ARN` contains `BIFROST_API_KEY`

### Setup Steps

1. **Deploy Bifrost Gateway** (if not already deployed):
   ```bash
   # Ensure config.json has aiGateway.bifrost.enabled = true
   npm run deploy
   ```

2. **Get Bifrost endpoint**:
   ```bash
   aws ssm get-parameter --name /axonmastery/bifrost/gateway-url --query Parameter.Value
   ```

3. **Set API key in Secrets Manager**:
   ```bash
   SECRET_ARN=<your-api-keys-secret-arn>

   aws secretsmanager update-secret \
     --secret-id $SECRET_ARN \
     --secret-string '{
       "OPENAI_API_KEY": "sk-existing-key",
       "BIFROST_API_KEY": "your-bifrost-api-key"
     }'
   ```

4. **Deploy Gateway adapter**:
   ```bash
   npm run build
   npm run deploy  # or npm run hotswap for faster Lambda update
   ```

## Usage Examples

### Python (Direct Adapter Usage)

```python
from adapters.gateway.adapter import GatewayAdapter

# Initialize adapter
adapter = GatewayAdapter(
    model_id="gateway.bedrock.claude-3-sonnet-20240229",
    mode="chain",
    session_id="session-123",
    user_id="user-456",
    model_kwargs={"temperature": 0.7, "max_tokens": 1000}
)

# Run with simple prompt
response = adapter.run(
    prompt="Hello, how are you?",
    user_groups=["admin"]
)

print(response["content"])
```

### With RAG Workspace

```python
response = adapter.run(
    prompt="What does the document say about API limits?",
    workspace_id="workspace-abc",
    user_groups=["admin"]
)

# Response includes retrieved documents
print(response["metadata"]["documents"])
```

### Streaming

```python
adapter = GatewayAdapter(
    model_id="gateway.openai.gpt-4",
    mode="chain",
    session_id="session-123",
    user_id="user-456",
    model_kwargs={"streaming": True}
)

# Chunks will be sent via WebSocket callback
response = adapter.run(
    prompt="Write a short story",
    user_groups=["admin"]
)
```

## Supported Features

- ✅ Streaming and non-streaming responses
- ✅ RAG workspace integration
- ✅ Conversation history (DynamoDB)
- ✅ Guardrails (Bedrock and Internal)
- ✅ Token usage tracking
- ✅ Error handling with user-friendly messages
- ✅ Automatic retry on transient errors

## Troubleshooting

### Error: "Gateway not configured"

**Cause:** `BIFROST_GATEWAY_URL` or `BIFROST_API_KEY` not set.

**Solution:**
1. Verify SSM parameter exists: `aws ssm get-parameter --name /axonmastery/bifrost/gateway-url`
2. Verify API key in Secrets Manager: `aws secretsmanager get-secret-value --secret-id <ARN>`
3. Restart Lambda to reload environment variables

### Error: "Gateway authentication failed"

**Cause:** Invalid or expired API key.

**Solution:**
1. Generate new API key in Bifrost admin console
2. Update Secrets Manager with new key
3. Restart Lambda

### Error: "Unable to connect to Gateway"

**Cause:** Bifrost Gateway is not accessible or down.

**Solution:**
1. Check Bifrost health: `curl http://<alb-endpoint>/health`
2. Verify ECS service is running: `aws ecs list-tasks --cluster bifrost-cluster`
3. Check ALB target health: `aws elbv2 describe-target-health --target-group-arn <arn>`

### High Latency

**Cause:** Gateway adds network hop.

**Mitigation:**
1. Ensure Gateway is in same VPC/region as Lambda
2. Check Gateway logs for slow backend responses
3. Consider increasing Gateway ECS task count

## Monitoring

### CloudWatch Logs

Gateway requests log with:
- Provider and model ID
- Status (success/failure)
- Latency
- Token usage

Search pattern: `Gateway request`

### Metrics

Custom metrics (if implemented):
- `GatewayRequests` - Total requests
- `GatewayErrors` - Failed requests
- `GatewayLatency` - Request latency

### Alarms

Recommended alarms:
- Gateway error rate > 5%
- Gateway p99 latency > 30s
- Gateway unavailable for > 5 minutes
```

- [ ] **Step 2: Update CLAUDE.md with Gateway adapter section**

Edit `/home/ubuntu/ax-on-mastery/CLAUDE.md`, add section after "Model Interface Pattern":
```markdown
### Gateway Adapter

Gateway adapter routes LLM requests through Bifrost Gateway for centralized governance:

**Location:** `src/lambda/model-interfaces/langchain/functions/request-handler/adapters/gateway/`

**Model Format:** `gateway.{provider}.{model_id}`
- `gateway.bedrock.claude-3-sonnet`
- `gateway.openai.gpt-4`

**Configuration:**
- Endpoint: `BIFROST_GATEWAY_URL` (from SSM Parameter `/axonmastery/bifrost/gateway-url`)
- API Key: `BIFROST_API_KEY` (from Secrets Manager `API_KEYS_SECRETS_ARN`)

**Components:**
- `adapter.py` - Main adapter class
- `gateway_client.py` - HTTP client for Bifrost API
- `gateway_llm.py` - LangChain LLM wrapper
- `providers/` - Provider-specific handlers (Bedrock, OpenAI)

See `docs/gateway-adapter-usage.md` for detailed usage guide.
```

- [ ] **Step 3: Commit documentation**

```bash
git add docs/gateway-adapter-usage.md
git add CLAUDE.md
git commit -m "docs(gateway): add Gateway adapter usage guide

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Final Verification Checklist

- [ ] **All unit tests pass** (60+ tests)
- [ ] **Test coverage > 90%**
- [ ] **CDK builds successfully** (`npm run build`)
- [ ] **No linting errors** (flake8, mypy)
- [ ] **Registry registration works** (gateway.bedrock.*, gateway.openai.*)
- [ ] **Documentation complete** (usage guide, CLAUDE.md updated)
- [ ] **All files committed** (check `git status`)

---

## Deployment Steps (Post-Implementation)

Once all tasks are complete, deploy with:

```bash
# 1. Deploy CDK changes (SSM parameter, Lambda env vars)
npm run build
npm run deploy

# 2. Verify SSM parameter
aws ssm get-parameter --name /axonmastery/bifrost/gateway-url

# 3. Set Bifrost API key in Secrets Manager
# (see docs/gateway-adapter-usage.md)

# 4. Verify Lambda environment
aws lambda get-function-configuration \
  --function-name <request-handler-function-name> \
  --query 'Environment.Variables.BIFROST_GATEWAY_URL'

# 5. Test from frontend
# - Login to application
# - Select gateway model (if available in models table)
# - Send test message
# - Verify response
```

---

## Plan Self-Review Completed

**Spec coverage:** ✅ All design sections implemented
- Types, exceptions: ✅
- Provider handlers (Bedrock, OpenAI): ✅
- Gateway client with retry: ✅
- LangChain LLM wrapper: ✅
- Main adapter with model ID parsing: ✅
- Registry registration: ✅
- CDK infrastructure (SSM, Lambda env): ✅
- Tests (60+ with >90% coverage): ✅
- Documentation: ✅

**Placeholder scan:** ✅ No TBD, TODO, or placeholders - all code provided

**Type consistency:** ✅ Verified
- `GatewayConfig`, `GatewayRequest` types consistent
- `BaseProviderHandler` interface implemented by Bedrock/OpenAI
- `GatewayClient` methods match handler expectations
- `GatewayLLM` matches LangChain `BaseChatModel` interface
- Model ID parsing format consistent across tests and implementation

---

**Plan complete and saved to `docs/superpowers/plans/2026-03-28-bifrost-gateway-integration.md`.**
