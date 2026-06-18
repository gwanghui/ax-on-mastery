# Bifrost Gateway Integration Design

**Date:** 2026-03-28
**Author:** Claude (with user collaboration)
**Status:** Design Approved - Ready for Implementation

## Executive Summary

This document describes the design for integrating Bifrost Gateway as a unified LLM routing layer in the AX on Mastery platform. The implementation adds a new standalone Gateway adapter that routes LLM requests through the deployed Bifrost Gateway, enabling centralized governance, monitoring, and cost management for all LLM providers.

**Key Decisions:**
- **Approach:** Standalone Gateway Adapter (independent from existing adapters)
- **Model Naming:** `gateway.{provider}.{model_id}` format (e.g., `gateway.bedrock.claude-3-sonnet`)
- **API Communication:** Native provider APIs (Bedrock Converse, OpenAI Chat Completions)
- **Authentication:** API Key (Bearer Token) via Secrets Manager
- **Configuration:** Endpoint URL via config.json → Parameter Store, credentials via Secrets Manager
- **Streaming:** Full streaming support from day one

---

## 1. Architecture Overview

### System Context

The Gateway Adapter sits at the same level as existing model adapters (Bedrock, OpenAI, SageMaker) and routes requests through Bifrost instead of directly to providers.

```
┌─────────────┐
│   User      │
└──────┬──────┘
       │
       v
┌─────────────────────────────────────────────────────────┐
│  Frontend (React)                                       │
│  - Model Selection: gateway.bedrock.claude-3-sonnet    │
└──────────────────────────┬──────────────────────────────┘
                           │
                           v
┌─────────────────────────────────────────────────────────┐
│  API Gateway → WebSocket → Lambda (request-handler)     │
└──────────────────────────┬──────────────────────────────┘
                           │
                           v
┌─────────────────────────────────────────────────────────┐
│  Registry.get_adapter("gateway.bedrock.claude-3-sonnet")│
└──────────────────────────┬──────────────────────────────┘
                           │
       ┌───────────────────┼───────────────────┐
       │                   │                   │
       v                   v                   v
┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│   Bedrock    │   │   OpenAI     │   │   Gateway    │  ← NEW
│   Adapter    │   │   Adapter    │   │   Adapter    │
└──────────────┘   └──────────────┘   └──────┬───────┘
                                              │
                                              v
                                   ┌─────────────────────┐
                                   │  GatewayClient      │
                                   │  (HTTP Client)      │
                                   └──────────┬──────────┘
                                              │
                                              v
                                   ┌─────────────────────┐
                                   │  Bifrost Gateway    │
                                   │  (ECS on ALB)       │
                                   └──────────┬──────────┘
                                              │
                       ┌──────────────────────┼──────────────────────┐
                       v                      v                      v
                ┌─────────────┐        ┌─────────────┐       ┌─────────────┐
                │   Bedrock   │        │   OpenAI    │       │   Others    │
                └─────────────┘        └─────────────┘       └─────────────┘
```

### Request Flow

#### Non-Streaming Request
```
1. User sends message → API Gateway → Lambda
2. index.py: registry.get_adapter("gateway.bedrock.claude-3-sonnet")
3. GatewayAdapter.__init__():
   - Parse: provider="bedrock", model="claude-3-sonnet"
   - Create BedrockProviderHandler
   - Create GatewayClient with endpoint + API key
4. GatewayAdapter.run():
   - Base adapter handles memory, RAG, guardrails
   - Calls get_llm() to create GatewayLLM
5. GatewayLLM._call():
   - Formats messages using BedrockProviderHandler.build_request()
   - Calls GatewayClient.invoke_bedrock_converse()
   - Parses response using BedrockProviderHandler.parse_response()
6. Return AIMessage → Base adapter → WebSocket → User
```

#### Streaming Request
```
1-4. Same as non-streaming
5. GatewayLLM._stream():
   - Calls GatewayClient.invoke_bedrock_converse_stream()
   - Returns generator that:
     a. Reads chunks from HTTP stream
     b. Parses with BedrockProviderHandler.parse_stream_chunk()
     c. Yields AIMessageChunk
6. Base adapter's on_llm_new_token callback:
   - Sends each chunk via WebSocket to user
```

### Model Identification Pattern

- **Format:** `gateway.{provider}.{model_id}`
- **Examples:**
  - `gateway.bedrock.claude-3-sonnet-20240229`
  - `gateway.bedrock.anthropic.claude-3-5-sonnet-20241022-v2:0`
  - `gateway.openai.gpt-4`
  - `gateway.openai.gpt-4o-mini`

### Configuration Management

| Configuration Item | Storage Location | Access Method |
|-------------------|------------------|---------------|
| Gateway Endpoint URL | `config.json` → Parameter Store | Lambda environment variable `BIFROST_GATEWAY_URL` |
| API Key | Secrets Manager (`API_KEYS_SECRETS_ARN`) | Auto-injected by Lambda handler (`BIFROST_API_KEY`) |
| Timeout / Retry Config | `config.json` (optional) | Hardcoded defaults or Lambda environment variable |

**Activation Logic:**
- Gateway models are available only when `BIFROST_API_KEY` is set in Secrets Manager
- Similar to existing OpenAI activation pattern

---

## 2. Component Design

### File Structure

```
src/lambda/model-interfaces/langchain/functions/request-handler/adapters/
└── gateway/
    ├── __init__.py                 # Adapter export and registry registration
    ├── adapter.py                  # GatewayAdapter main class
    ├── gateway_client.py           # GatewayClient HTTP client
    ├── types.py                    # Type definitions (dataclasses)
    ├── exceptions.py               # Custom exceptions
    └── providers/
        ├── __init__.py
        ├── base.py                 # BaseProviderHandler (abstract)
        ├── bedrock.py              # BedrockProviderHandler
        └── openai.py               # OpenAIProviderHandler
```

### 2.1 GatewayAdapter (`adapter.py`)

**Responsibilities:**
- Inherit from `base.ModelAdapter` to implement standard adapter interface
- Parse model ID (`gateway.bedrock.model-name` → provider + model)
- Select and delegate to appropriate provider handler
- Handle streaming/non-streaming modes
- Leverage base adapter features (memory, RAG, guardrails)

**Key Methods:**
```python
class GatewayAdapter(ModelAdapter):
    def __init__(self, model_id: str, mode: str, session_id: str, user_id: str,
                 model_kwargs: dict, **kwargs):
        """
        Initialize gateway adapter.

        Args:
            model_id: Format "gateway.{provider}.{model_name}"
            mode: "chain", "image_generation", etc.
            session_id: User session ID
            user_id: User ID
            model_kwargs: Model parameters (temperature, max_tokens, etc.)
        """
        # Parse model_id
        parts = model_id.split(".", 2)
        if len(parts) < 3 or parts[0] != "gateway":
            raise ValueError(f"Invalid gateway model ID: {model_id}")

        self.provider = parts[1]  # "bedrock", "openai"
        self.model_name = parts[2]  # "claude-3-sonnet"

        # Initialize provider handler
        self.provider_handler = self._get_provider_handler(self.provider)

        # Initialize gateway client
        gateway_url = os.environ.get("BIFROST_GATEWAY_URL")
        api_key = os.environ.get("BIFROST_API_KEY")
        if not gateway_url or not api_key:
            raise ValueError("Gateway not configured")

        self.gateway_client = GatewayClient(gateway_url, api_key)

        # Call base adapter initialization
        super().__init__(
            session_id=session_id,
            user_id=user_id,
            mode=mode,
            model_kwargs=model_kwargs,
            **kwargs
        )

        # Store full model_id for metadata
        self.model_id = model_id

    def _get_provider_handler(self, provider: str) -> BaseProviderHandler:
        """Get provider-specific handler."""
        if provider == "bedrock":
            from .providers.bedrock import BedrockProviderHandler
            return BedrockProviderHandler()
        elif provider == "openai":
            from .providers.openai import OpenAIProviderHandler
            return OpenAIProviderHandler()
        else:
            raise ValueError(f"Unsupported provider: {provider}")

    def get_llm(self, model_kwargs: dict = None) -> BaseChatModel:
        """Create LangChain LLM wrapper for gateway."""
        return GatewayLLM(
            gateway_client=self.gateway_client,
            provider_handler=self.provider_handler,
            model_id=self.model_name,
            provider=self.provider,
            model_kwargs=model_kwargs or {},
            callbacks=[self.callback_handler] if hasattr(self, 'callback_handler') else []
        )
```

### 2.2 GatewayClient (`gateway_client.py`)

**Responsibilities:**
- HTTP communication with Bifrost Gateway API
- API Key authentication (Bearer Token)
- Request timeout and retry logic
- Connection reuse (requests.Session)

**Implementation:**
```python
import logging
import requests
from typing import Dict, Any, Iterator, Union, Optional
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .exceptions import GatewayConnectionError, GatewayAuthenticationError, GatewayProviderError

logger = logging.getLogger(__name__)


class GatewayClient:
    """Client for communicating with Bifrost Gateway API."""

    def __init__(self, gateway_url: str, api_key: str, timeout: int = 120, max_retries: int = 3):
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
    def _make_request(self, method: str, path: str, json_data: Optional[Dict] = None,
                     stream: bool = False) -> Union[Dict[str, Any], requests.Response]:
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

        message = error_messages.get(status_code, f"Gateway error: {response.text}")
        logger.error(f"Gateway error: {status_code} - {response.text}")

        raise GatewayProviderError(
            status_code=status_code,
            message=message,
            provider="gateway"
        )

    def invoke_bedrock_converse(self, model_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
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

    def invoke_bedrock_converse_stream(self, model_id: str, body: Dict[str, Any]) -> requests.Response:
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

    def invoke_openai_chat(self, body: Dict[str, Any], streaming: bool = False) -> Union[Dict, requests.Response]:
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

### 2.3 Provider Handlers (`providers/`)

**Base Handler:**
```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage, AIMessageChunk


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

**Bedrock Handler:**
```python
import json
import logging
from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage, AIMessageChunk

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

**OpenAI Handler:**
```python
import json
import logging
from typing import Dict, Any, List, Optional
from langchain_core.messages import AIMessage, AIMessageChunk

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

### 2.4 LangChain LLM Wrapper

**GatewayLLM:**
```python
from typing import Any, Dict, Iterator, List, Optional
from langchain.chat_models.base import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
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
        return f"gateway-{self.provider}"

    def _generate(self, messages: List[BaseMessage], stop: Optional[List[str]] = None,
                  run_manager: Optional[Any] = None, **kwargs: Any) -> ChatResult:
        """Non-streaming generation."""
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

    def _stream(self, messages: List[BaseMessage], stop: Optional[List[str]] = None,
                run_manager: Optional[Any] = None, **kwargs: Any) -> Iterator[ChatGenerationChunk]:
        """Streaming generation."""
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

### 2.5 Types and Exceptions

**types.py:**
```python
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

**exceptions.py:**
```python
class GatewayError(Exception):
    """Base exception for Gateway errors."""
    pass


class GatewayConnectionError(GatewayError):
    """Gateway connection/timeout errors."""
    pass


class GatewayAuthenticationError(GatewayError):
    """Authentication failed (401)."""
    pass


class GatewayProviderError(GatewayError):
    """Provider-specific errors (4xx, 5xx from backend)."""

    def __init__(self, status_code: int, message: str, provider: str):
        self.status_code = status_code
        self.provider = provider
        super().__init__(message)
```

### 2.6 Registry Registration

**`__init__.py`:**
```python
from genai_core.registry import registry
from .adapter import GatewayAdapter

# Register gateway adapters
registry.register("gateway.bedrock.*", GatewayAdapter)
registry.register("gateway.openai.*", GatewayAdapter)

__all__ = ["GatewayAdapter"]
```

---

## 3. Data Flow & Integration

### Request Processing Flow

#### Non-Streaming Request Flow
```
┌──────────────────────────────────────────────────────────┐
│ 1. User Request                                          │
│    POST /api/chat                                        │
│    Body: {model: "gateway.bedrock.claude-3-sonnet", ... }│
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 2. Lambda Handler (index.py)                            │
│    - Deserialize SQS message                            │
│    - Extract provider="gateway.bedrock", model="..."    │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 3. Registry Lookup                                       │
│    adapter_class = registry.get_adapter(                │
│        "gateway.bedrock.claude-3-sonnet"                │
│    )                                                     │
│    # Returns GatewayAdapter class                       │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 4. GatewayAdapter Initialization                        │
│    adapter = GatewayAdapter(                            │
│        model_id="gateway.bedrock.claude-3-sonnet",      │
│        mode="chain",                                    │
│        session_id=..., user_id=...                      │
│    )                                                     │
│    - Parse: provider="bedrock", model="claude-3-sonnet" │
│    - Create BedrockProviderHandler                      │
│    - Create GatewayClient(url, api_key)                 │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 5. Adapter.run() (Base Adapter Logic)                   │
│    - Load conversation history (DynamoDB)               │
│    - Apply RAG if workspace_id provided                 │
│    - Apply guardrails (Bedrock/Internal)                │
│    - Call get_llm() to create GatewayLLM               │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 6. GatewayLLM._call()                                    │
│    messages = [HumanMessage("Hello")]                   │
│    request_body = provider_handler.build_request(       │
│        messages, model_kwargs                           │
│    )                                                     │
│    # {"messages": [{"role":"user","content":[...]}]}    │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 7. GatewayClient HTTP Request                           │
│    POST http://bifrost-alb/bedrock/model/claude-3/converse│
│    Headers: Authorization: Bearer {api_key}             │
│    Body: {request_body}                                 │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 8. Bifrost Gateway Processing                           │
│    - Authenticate request                               │
│    - Route to Bedrock provider                          │
│    - Call Bedrock Converse API                          │
│    - Return response                                    │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 9. Response Parsing                                      │
│    response = gateway_client.invoke_bedrock_converse()  │
│    ai_message = provider_handler.parse_response(response)│
│    # AIMessage(content="Hello there!", usage_metadata={...})│
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 10. Base Adapter Post-Processing                        │
│    - Save message to conversation history               │
│    - Apply output guardrails if configured              │
│    - Build response metadata                            │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 11. WebSocket Response                                   │
│    send_to_client({                                     │
│        "type": "text",                                  │
│        "action": "final_response",                      │
│        "data": {                                        │
│            "sessionId": "...",                          │
│            "content": "Hello there!",                   │
│            "metadata": {...}                            │
│        }                                                │
│    })                                                   │
└──────────────────────────────────────────────────────────┘
```

#### Streaming Request Flow
```
Steps 1-6: Same as non-streaming

┌──────────────────────────────────────────────────────────┐
│ 7. GatewayLLM._stream()                                  │
│    stream_response = gateway_client.                    │
│        invoke_bedrock_converse_stream(...)              │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 8. Streaming Response Loop                              │
│    for line in stream_response.iter_lines():            │
│        text = provider_handler.parse_stream_chunk(line) │
│        if text:                                         │
│            yield AIMessageChunk(content=text)           │
└────────────────────┬─────────────────────────────────────┘
                     │
                     v
┌──────────────────────────────────────────────────────────┐
│ 9. Callback Handler (on_llm_new_token)                  │
│    - Receives each chunk                                │
│    - Sends via WebSocket immediately                    │
│    send_to_client({                                     │
│        "type": "text",                                  │
│        "action": "llm_new_token",                       │
│        "data": {"token": {"value": "Hello"}}            │
│    })                                                   │
└──────────────────────────────────────────────────────────┘
```

### Environment Configuration Integration

#### CDK Changes

**1. Bifrost Stack (`lib/ai-gateway/bifrost/index.ts`):**
```typescript
export class BifrostStack extends Construct {
  readonly albEndpoint: string;
  readonly endpointParameter: ssm.StringParameter;

  constructor(scope: Construct, id: string, props: BifrostStackProps) {
    super(scope, id);

    // ... existing ECS/ALB setup ...

    this.albEndpoint = `http://${this.alb.loadBalancerDnsName}`;

    // Export endpoint to SSM Parameter Store
    this.endpointParameter = new ssm.StringParameter(this, "BifrostEndpointParam", {
      parameterName: `/axonmastery/bifrost/gateway-url`,
      stringValue: this.albEndpoint,
      description: "Bifrost Gateway ALB endpoint URL",
      tier: ssm.ParameterTier.STANDARD,
    });

    // CDK Output
    new cdk.CfnOutput(this, "BifrostGatewayUrl", {
      value: this.albEndpoint,
      description: "Bifrost Gateway endpoint",
      exportName: "BifrostGatewayUrl",
    });
  }
}
```

**2. Shared Construct (`lib/shared/index.ts`):**
```typescript
export class Shared extends Construct {
  public readonly bifrostEndpoint?: string;

  constructor(scope: Construct, id: string, props: SharedProps) {
    super(scope, id);

    // Load Bifrost endpoint if enabled
    if (props.config.aiGateway?.bifrost?.enabled) {
      this.bifrostEndpoint = ssm.StringParameter.valueForStringParameter(
        this,
        "/axonmastery/bifrost/gateway-url"
      );
    }
  }
}
```

**3. Model Interfaces Lambda (`lib/model-interfaces/langchain/index.ts`):**
```typescript
const requestHandler = new lambda.Function(this, "RequestHandler", {
  // ... existing config ...
  environment: {
    // ... existing env vars ...
    BIFROST_GATEWAY_URL: props.shared.bifrostEndpoint || "",
  },
});

// Grant SSM parameter read permission
requestHandler.addToRolePolicy(new iam.PolicyStatement({
  effect: iam.Effect.ALLOW,
  actions: ["ssm:GetParameter"],
  resources: [
    `arn:aws:ssm:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:parameter/axonmastery/bifrost/*`
  ],
}));
```

#### Runtime Configuration

**Lambda Handler (`index.py`):**
```python
# Existing pattern for loading API keys
api_keys = parameters.get_secret(API_KEYS_SECRETS_ARN, transform="json")
for key in api_keys:
    os.environ[key] = api_keys[key]

# Now BIFROST_API_KEY is available in environment
# BIFROST_GATEWAY_URL is already set by CDK

# GatewayAdapter initialization (in adapter.py):
gateway_url = os.environ.get("BIFROST_GATEWAY_URL")
api_key = os.environ.get("BIFROST_API_KEY")

if not gateway_url or not api_key:
    raise ValueError("Gateway configuration missing")
```

---

## 4. Error Handling & Resilience

### Error Classification

| Error Type | HTTP Status | Retry? | User Message |
|-----------|-------------|--------|--------------|
| Connection Error | N/A | Yes (3x) | "Gateway 서비스에 연결할 수 없습니다. 잠시 후 다시 시도해주세요." |
| Timeout | N/A | Yes (3x) | "Gateway 요청 시간이 초과되었습니다. 잠시 후 다시 시도해주세요." |
| Authentication | 401 | No | "Gateway 인증에 실패했습니다. 관리자에게 문의하세요." |
| Forbidden | 403 | No | "이 모델에 대한 접근 권한이 없습니다." |
| Not Found | 404 | No | "요청한 모델을 찾을 수 없습니다." |
| Rate Limit | 429 | Yes (with backoff) | "요청이 너무 많습니다. 잠시 후 다시 시도해주세요." |
| Server Error | 5xx | Yes (3x) | "모델 서비스에 일시적인 문제가 발생했습니다." |

### Retry Strategy

**Implementation using tenacity:**
```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((
        requests.Timeout,
        requests.ConnectionError
    )),
    reraise=True
)
def _make_request(self, ...):
    # HTTP request logic
```

**Retry Logic:**
- **Attempt 1:** Immediate
- **Attempt 2:** Wait 1 second
- **Attempt 3:** Wait 2 seconds
- **Attempt 4:** Wait 4 seconds
- **Max wait:** 10 seconds

**No Retry For:**
- 4xx client errors (except 429)
- Authentication failures
- Validation errors

### Streaming Error Handling

**Graceful Degradation:**
```python
def parse_stream(self, response: requests.Response):
    try:
        for line in response.iter_lines():
            if not line:
                continue

            try:
                chunk = self.provider_handler.parse_stream_chunk(line)
                if chunk:
                    yield chunk
            except json.JSONDecodeError:
                logger.warning(f"Invalid stream chunk: {line}")
                continue  # Skip invalid chunks

    except requests.ChunkedEncodingError as e:
        logger.error(f"Stream interrupted: {e}")
        # Send interruption message
        yield AIMessageChunk(content="\n\n[연결이 중단되었습니다]")
```

### Logging Strategy

**Log Levels:**
- **INFO:** Successful requests, token usage
- **WARNING:** Retries, partial failures, invalid chunks
- **ERROR:** Connection failures, authentication errors, provider errors

**Example Logs:**
```python
# INFO - Successful request
logger.info(
    "Gateway request successful",
    provider=self.provider,
    model=self.model_name,
    status_code=200,
    response_time_ms=1234
)

# INFO - Token usage (for CloudWatch metrics)
logger.info(
    "Usage Metric",
    model=self.model_id,
    metric_type="token_usage",
    value=response["usage"]["total_tokens"]
)

# WARNING - Retry
logger.warning(
    "Retrying gateway request",
    provider=self.provider,
    model=self.model_name,
    attempt=2,
    error=str(e)
)

# ERROR - Connection failure
logger.error(
    "Gateway connection failed",
    provider=self.provider,
    model=self.model_name,
    gateway_url=self.gateway_url,
    error=str(e)
)
```

**Sensitive Data Protection:**
- API keys are masked: `sk-***`
- User message content logged only at DEBUG level (disabled in production)

### No Fallback Strategy

Gateway adapter **does not** fallback to direct provider calls:
- User explicitly chose Gateway routing
- Fallback would bypass governance/monitoring
- Clear error messages inform users to contact admin

---

## 5. Testing Strategy

### Test Structure

```
tests/model-interfaces/langchain/adapters/gateway/
├── __init__.py
├── conftest.py                     # Fixtures
├── test_adapter.py                 # GatewayAdapter tests
├── test_gateway_client.py          # GatewayClient tests
├── test_providers/
│   ├── __init__.py
│   ├── test_bedrock_provider.py
│   └── test_openai_provider.py
└── fixtures/
    ├── bedrock_responses.json      # Mock response data
    └── openai_responses.json
```

### 5.1 Unit Tests

#### GatewayClient Tests (`test_gateway_client.py`)

**Coverage Areas:**
- Authentication header injection
- Timeout handling
- Retry logic (transient errors)
- Error response handling (4xx, 5xx)
- Streaming vs non-streaming

**Example Tests:**
```python
import pytest
from unittest.mock import Mock, patch
import requests
from adapters.gateway.gateway_client import GatewayClient
from adapters.gateway.exceptions import (
    GatewayConnectionError,
    GatewayAuthenticationError,
    GatewayProviderError
)


def test_gateway_client_adds_auth_header():
    """Verify API key is added to request headers."""
    client = GatewayClient(
        gateway_url="http://test-gateway",
        api_key="test-key-123"
    )

    with patch.object(client.session, 'request') as mock_request:
        mock_request.return_value.status_code = 200
        mock_request.return_value.json.return_value = {"output": "test"}

        client.invoke_bedrock_converse("claude-3", {})

        # Verify Authorization header
        call_kwargs = mock_request.call_args[1]
        assert call_kwargs['headers']['Authorization'] == 'Bearer test-key-123'


def test_gateway_client_timeout_raises_error():
    """Verify timeout raises GatewayConnectionError."""
    client = GatewayClient("http://test-gateway", "key", timeout=1)

    with patch.object(client.session, 'request', side_effect=requests.Timeout):
        with pytest.raises(GatewayConnectionError, match="timeout"):
            client.invoke_bedrock_converse("model", {})


def test_gateway_client_retries_on_connection_error():
    """Verify retry logic for transient errors."""
    client = GatewayClient("http://test-gateway", "key")

    with patch.object(client.session, 'request') as mock_request:
        # First 2 attempts fail, 3rd succeeds
        mock_request.side_effect = [
            requests.ConnectionError(),
            requests.ConnectionError(),
            Mock(status_code=200, json=lambda: {"output": "success"})
        ]

        result = client.invoke_bedrock_converse("model", {})

        assert result["output"] == "success"
        assert mock_request.call_count == 3


def test_gateway_client_handles_401_auth_error():
    """Verify 401 raises GatewayAuthenticationError."""
    client = GatewayClient("http://test-gateway", "invalid-key")

    with patch.object(client.session, 'request') as mock_request:
        mock_request.return_value.status_code = 401

        with pytest.raises(GatewayAuthenticationError):
            client.invoke_bedrock_converse("model", {})


def test_gateway_client_handles_provider_errors():
    """Verify provider errors (403, 404, 429, 5xx) raise GatewayProviderError."""
    client = GatewayClient("http://test-gateway", "key")

    test_cases = [
        (403, "접근 권한"),
        (404, "찾을 수 없습니다"),
        (429, "너무 많습니다"),
        (500, "일시적인 문제"),
    ]

    for status_code, expected_message in test_cases:
        with patch.object(client.session, 'request') as mock_request:
            mock_request.return_value.status_code = status_code
            mock_request.return_value.text = "Error details"

            with pytest.raises(GatewayProviderError) as exc_info:
                client.invoke_bedrock_converse("model", {})

            assert expected_message in str(exc_info.value)
            assert exc_info.value.status_code == status_code
```

#### Provider Handler Tests (`test_providers/test_bedrock_provider.py`)

**Coverage Areas:**
- Message format conversion (LangChain → Bedrock)
- Response parsing (Bedrock → LangChain)
- Streaming chunk parsing
- Edge cases (empty messages, missing fields)

**Example Tests:**
```python
import pytest
from adapters.gateway.providers.bedrock import BedrockProviderHandler
from langchain_core.messages import AIMessage


def test_bedrock_build_request_basic():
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


def test_bedrock_build_request_with_system_prompt():
    """Test system prompt inclusion."""
    handler = BedrockProviderHandler()

    messages = [{"role": "user", "content": "Hello"}]
    model_kwargs = {"system": "You are a helpful assistant."}

    request = handler.build_request(messages, model_kwargs)

    assert "system" in request
    assert request["system"] == [{"text": "You are a helpful assistant."}]


def test_bedrock_parse_response():
    """Test response parsing to LangChain AIMessage."""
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


def test_bedrock_parse_stream_chunk():
    """Test streaming chunk parsing."""
    handler = BedrockProviderHandler()

    chunk_line = 'data: {"contentBlockDelta":{"delta":{"text":"Hello"},"contentBlockIndex":0}}'

    text = handler.parse_stream_chunk(chunk_line)

    assert text == "Hello"


def test_bedrock_parse_stream_chunk_done():
    """Test [DONE] chunk handling."""
    handler = BedrockProviderHandler()

    chunk_line = 'data: [DONE]'

    text = handler.parse_stream_chunk(chunk_line)

    assert text is None


def test_bedrock_parse_stream_chunk_invalid_json():
    """Test invalid JSON chunk handling (should return None)."""
    handler = BedrockProviderHandler()

    chunk_line = 'data: {invalid json}'

    text = handler.parse_stream_chunk(chunk_line)

    assert text is None
```

#### GatewayAdapter Tests (`test_adapter.py`)

**Coverage Areas:**
- Model ID parsing
- Provider handler selection
- Client initialization
- LLM creation

**Example Tests:**
```python
import pytest
import os
from unittest.mock import patch, Mock
from adapters.gateway.adapter import GatewayAdapter
from adapters.gateway.providers.bedrock import BedrockProviderHandler
from adapters.gateway.providers.openai import OpenAIProviderHandler


@patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test", "BIFROST_API_KEY": "test-key"})
def test_adapter_parses_bedrock_model_id():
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
def test_adapter_parses_openai_model_id():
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


def test_adapter_invalid_model_id_format():
    """Test error handling for invalid model ID format."""
    with pytest.raises(ValueError, match="Invalid gateway model ID"):
        GatewayAdapter(
            model_id="bedrock.claude-3-sonnet",  # Missing "gateway" prefix
            mode="chain",
            session_id="test",
            user_id="test",
            model_kwargs={}
        )


def test_adapter_unsupported_provider():
    """Test error handling for unsupported provider."""
    with patch.dict(os.environ, {"BIFROST_GATEWAY_URL": "http://test", "BIFROST_API_KEY": "test-key"}):
        with pytest.raises(ValueError, match="Unsupported provider"):
            GatewayAdapter(
                model_id="gateway.unsupported.model",
                mode="chain",
                session_id="test",
                user_id="test",
                model_kwargs={}
            )


def test_adapter_missing_gateway_config():
    """Test error when gateway URL or API key is missing."""
    with patch.dict(os.environ, {}, clear=True):
        with pytest.raises(ValueError, match="Gateway not configured"):
            GatewayAdapter(
                model_id="gateway.bedrock.claude-3",
                mode="chain",
                session_id="test",
                user_id="test",
                model_kwargs={}
            )
```

#### Fixtures (`conftest.py`)

```python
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
    client = Mock()
    client.gateway_url = "http://test-gateway"
    client.api_key = "test-key"
    return client
```

### 5.2 Integration Tests

**Location:** `integtests/gateway/`

**Prerequisites:**
- Bifrost Gateway deployed and accessible
- `BIFROST_GATEWAY_URL` and `BIFROST_API_KEY` configured

**Example Integration Tests:**
```python
import pytest
import os
import uuid
from adapters.gateway.adapter import GatewayAdapter


@pytest.mark.skipif(
    not os.getenv("BIFROST_GATEWAY_URL") or not os.getenv("BIFROST_API_KEY"),
    reason="Gateway not configured for integration tests"
)
class TestGatewayIntegration:

    def test_bedrock_claude_integration(self):
        """Test actual Bedrock Claude call via Gateway."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.anthropic.claude-3-haiku-20240307-v1:0",
            mode="chain",
            session_id=str(uuid.uuid4()),
            user_id="integration-test",
            model_kwargs={"streaming": False, "temperature": 0.7}
        )

        response = adapter.run(
            prompt="Say 'Hello' in one word.",
            user_groups=["admin"]
        )

        assert response["type"] == "text"
        assert len(response["content"]) > 0
        assert "sessionId" in response
        assert "metadata" in response

        # Verify token usage
        metadata = response["metadata"]
        assert "usage" in metadata
        assert metadata["usage"]["total_tokens"] > 0

    def test_bedrock_streaming_integration(self):
        """Test streaming response from Bedrock via Gateway."""
        adapter = GatewayAdapter(
            model_id="gateway.bedrock.anthropic.claude-3-haiku-20240307-v1:0",
            mode="chain",
            session_id=str(uuid.uuid4()),
            user_id="integration-test",
            model_kwargs={"streaming": True, "temperature": 0.7}
        )

        chunks_received = []

        # Mock callback to capture chunks
        def mock_callback(self, token, run_id, chunk, parent_run_id):
            chunks_received.append(token)

        adapter.callback_handler.on_llm_new_token = mock_callback

        response = adapter.run(
            prompt="Count from 1 to 5.",
            user_groups=["admin"]
        )

        assert response["type"] == "text"
        assert len(chunks_received) > 0
        print(f"Received {len(chunks_received)} chunks")

    def test_openai_integration(self):
        """Test OpenAI GPT call via Gateway."""
        adapter = GatewayAdapter(
            model_id="gateway.openai.gpt-3.5-turbo",
            mode="chain",
            session_id=str(uuid.uuid4()),
            user_id="integration-test",
            model_kwargs={"streaming": False}
        )

        response = adapter.run(
            prompt="Say 'Hello' in one word.",
            user_groups=["admin"]
        )

        assert response["type"] == "text"
        assert len(response["content"]) > 0

    def test_rag_with_gateway(self):
        """Test RAG workflow with Gateway adapter."""
        # Assumes a test workspace exists
        test_workspace_id = os.getenv("TEST_WORKSPACE_ID")
        if not test_workspace_id:
            pytest.skip("No test workspace configured")

        adapter = GatewayAdapter(
            model_id="gateway.bedrock.anthropic.claude-3-haiku-20240307-v1:0",
            mode="chain",
            session_id=str(uuid.uuid4()),
            user_id="integration-test",
            model_kwargs={"streaming": False}
        )

        response = adapter.run(
            prompt="What is in the test document?",
            workspace_id=test_workspace_id,
            user_groups=["admin"]
        )

        assert response["type"] == "text"
        assert "metadata" in response

        # Verify documents were retrieved
        metadata = response["metadata"]
        assert "documents" in metadata
        assert len(metadata["documents"]) > 0
```

### 5.3 Test Coverage Goals

| Component | Target Coverage | Critical Paths |
|-----------|----------------|----------------|
| GatewayClient | 90%+ | HTTP communication, auth, error handling, retry logic |
| Provider Handlers | 95%+ | Format conversion (critical for correctness) |
| GatewayAdapter | 85%+ | Initialization, provider selection, LLM creation |
| Overall | 90%+ | All error paths, streaming, non-streaming |

### 5.4 Manual Testing Checklist

**Frontend Integration:**
- [ ] Select `gateway.bedrock.claude-3-sonnet` → Send message → Verify response
- [ ] Select Gateway model + RAG workspace → Verify document retrieval
- [ ] Enable streaming → Verify chunks arrive in real-time
- [ ] Send multimodal message (image + text) with Bedrock Gateway model
- [ ] Enable guardrails → Verify guardrails applied to Gateway responses
- [ ] Test error scenarios:
  - [ ] Invalid API key → User sees "인증 실패" message
  - [ ] Gateway unreachable → User sees "연결 실패" message
  - [ ] Model not found → User sees "모델 찾을 수 없음" message

**CloudWatch Monitoring:**
- [ ] Verify INFO logs for successful requests
- [ ] Verify token usage metrics appear in CloudWatch
- [ ] Verify ERROR logs for failed requests
- [ ] Verify retry logs for transient errors

---

## 6. Configuration & Deployment

### 6.1 Infrastructure Changes

#### CDK Stack Modifications

**Bifrost Stack (`lib/ai-gateway/bifrost/index.ts`):**
```typescript
export class BifrostStack extends Construct {
  readonly albDnsName: string;
  readonly albEndpoint: string;
  readonly endpointParameter: ssm.StringParameter;
  readonly configSecret: secretsmanager.Secret;

  constructor(scope: Construct, id: string, props: BifrostStackProps) {
    super(scope, id);

    // ... existing ECS/ALB setup ...

    this.albDnsName = this.alb.loadBalancerDnsName;
    this.albEndpoint = `http://${this.albDnsName}`;

    // Export endpoint to SSM Parameter Store
    this.endpointParameter = new ssm.StringParameter(this, "BifrostEndpointParam", {
      parameterName: `/axonmastery/bifrost/gateway-url`,
      stringValue: this.albEndpoint,
      description: "Bifrost Gateway ALB endpoint URL",
      tier: ssm.ParameterTier.STANDARD,
    });

    // CDK Output
    new cdk.CfnOutput(this, "BifrostGatewayUrl", {
      value: this.albEndpoint,
      description: "Bifrost Gateway endpoint for LLM routing",
      exportName: "BifrostGatewayUrl",
    });

    // Note: configSecret already exists in current implementation
  }
}
```

**Shared Construct (`lib/shared/index.ts`):**
```typescript
export interface SharedProps {
  readonly config: SystemConfig;
}

export class Shared extends Construct {
  // ... existing properties ...
  public readonly bifrostEndpoint?: string;

  constructor(scope: Construct, id: string, props: SharedProps) {
    super(scope, id);

    // ... existing code ...

    // Load Bifrost endpoint from SSM if enabled
    if (props.config.aiGateway?.bifrost?.enabled) {
      try {
        this.bifrostEndpoint = ssm.StringParameter.valueForStringParameter(
          this,
          "/axonmastery/bifrost/gateway-url"
        );
      } catch (error) {
        console.warn("Bifrost endpoint not found in SSM. Gateway adapter will not be available.");
      }
    }
  }
}
```

**Model Interfaces Lambda (`lib/model-interfaces/langchain/index.ts`):**
```typescript
const requestHandler = new lambda.Function(this, "RequestHandler", {
  // ... existing configuration ...
  environment: {
    // ... existing environment variables ...
    BIFROST_GATEWAY_URL: props.shared.bifrostEndpoint || "",
  },
});

// Grant SSM parameter read permission (if needed for runtime access)
requestHandler.addToRolePolicy(new iam.PolicyStatement({
  effect: iam.Effect.ALLOW,
  actions: ["ssm:GetParameter"],
  resources: [
    `arn:aws:ssm:${cdk.Stack.of(this).region}:${cdk.Stack.of(this).account}:parameter/axonmastery/bifrost/*`
  ],
}));
```

### 6.2 Secrets Manager Configuration

**API Key Storage:**

The `BIFROST_API_KEY` is added to the existing `API_KEYS_SECRETS_ARN` secret (same pattern as `OPENAI_API_KEY`).

**Secret Structure:**
```json
{
  "OPENAI_API_KEY": "sk-...",
  "BIFROST_API_KEY": "your-bifrost-api-key-here"
}
```

**Setting via AWS CLI:**
```bash
# Get current secret
CURRENT_SECRET=$(aws secretsmanager get-secret-value \
  --secret-id <API_KEYS_SECRETS_ARN> \
  --query SecretString \
  --output text)

# Update with BIFROST_API_KEY added
aws secretsmanager update-secret \
  --secret-id <API_KEYS_SECRETS_ARN> \
  --secret-string '{
    "OPENAI_API_KEY": "sk-...",
    "BIFROST_API_KEY": "your-bifrost-api-key"
  }'
```

**Runtime Loading (already implemented in `index.py`):**
```python
# Existing code in index.py
api_keys = parameters.get_secret(API_KEYS_SECRETS_ARN, transform="json")
for key in api_keys:
    os.environ[key] = api_keys[key]

# Now BIFROST_API_KEY is available
```

### 6.3 config.json Extension (Optional)

**Add Gateway-specific configuration:**
```json
{
  "aiGateway": {
    "bifrost": {
      "enabled": true,
      "imageTag": "latest",
      "containerPort": 8080,
      "cpu": 1024,
      "memory": 4096,
      "desiredCount": 1,
      "allowedCidrs": [],
      "gatewayModels": {
        "enabled": true,
        "timeout": 120,
        "maxRetries": 3
      }
    }
  }
}
```

### 6.4 Deployment Steps

#### Phase 1: Infrastructure Verification
```bash
# 1. Verify Bifrost is deployed
aws elbv2 describe-load-balancers --names axonma-bifro-*

# 2. Check config.json
cat bin/config.json | jq '.aiGateway.bifrost'
# Should show "enabled": true

# 3. Deploy CDK changes (SSM parameter, Lambda env vars)
npm run build
cdk diff  # Review changes
npm run deploy

# 4. Verify SSM parameter
aws ssm get-parameter --name /axonmastery/bifrost/gateway-url --query Parameter.Value
# Should output: http://<alb-dns-name>
```

#### Phase 2: Secrets Configuration
```bash
# 1. Get Bifrost API key (from Bifrost admin console or config)
# Bifrost default admin credentials: admin / Bifrost00#1
# Login to http://<alb-endpoint>/admin and generate API key

# 2. Update Secrets Manager
SECRET_ARN=$(aws cloudformation describe-stacks \
  --stack-name AxOnMasteryStack \
  --query "Stacks[0].Outputs[?OutputKey=='ApiKeysSecretArn'].OutputValue" \
  --output text)

aws secretsmanager update-secret \
  --secret-id $SECRET_ARN \
  --secret-string '{
    "OPENAI_API_KEY": "sk-existing-key",
    "BIFROST_API_KEY": "bf-your-new-key"
  }'

# 3. Restart Lambda (forces reload of secrets)
FUNCTION_NAME=$(aws cloudformation describe-stacks \
  --stack-name AxOnMasteryStack \
  --query "Stacks[0].Outputs[?OutputKey=='RequestHandlerFunctionName'].OutputValue" \
  --output text)

aws lambda update-function-configuration \
  --function-name $FUNCTION_NAME \
  --environment Variables={FORCE_RELOAD=true}
```

#### Phase 3: Backend Code Deployment
```bash
# 1. Deploy Gateway adapter code
npm run build
npm run deploy  # or npm run hotswap for faster Lambda-only deployment

# 2. Verify deployment
aws lambda get-function-configuration \
  --function-name $FUNCTION_NAME \
  --query 'Environment.Variables.BIFROST_GATEWAY_URL'

# 3. Check Lambda logs
aws logs tail /aws/lambda/$FUNCTION_NAME --follow
```

#### Phase 4: Model Registration
```bash
# Option 1: GraphQL API
# Use frontend or API client to create model entry

# Option 2: Direct DynamoDB write
aws dynamodb put-item \
  --table-name <MODELS_TABLE_NAME> \
  --item '{
    "id": {"S": "gateway.bedrock.anthropic.claude-3-sonnet-20240229-v1:0"},
    "name": {"S": "Claude 3 Sonnet (via Gateway)"},
    "provider": {"S": "gateway.bedrock"},
    "interface": {"S": "langchain"},
    "ragSupported": {"BOOL": true},
    "streaming": {"BOOL": true},
    "inputModalities": {"L": [{"S": "text"}, {"S": "image"}]},
    "outputModalities": {"L": [{"S": "text"}]}
  }'
```

#### Phase 5: Verification
```bash
# 1. Health check
curl http://<bifrost-alb-endpoint>/health

# 2. Test Gateway API (requires API key)
curl -X POST http://<bifrost-alb-endpoint>/bedrock/model/anthropic.claude-3-haiku-20240307-v1:0/converse \
  -H "Authorization: Bearer $BIFROST_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [{"role": "user", "content": [{"text": "Hello"}]}],
    "inferenceConfig": {"temperature": 0.7, "maxTokens": 100}
  }'

# 3. Test from frontend
# - Login to application
# - Select "Claude 3 Sonnet (via Gateway)" model
# - Send message: "Hello"
# - Verify response appears

# 4. Check CloudWatch Logs
aws logs tail /aws/lambda/$FUNCTION_NAME --follow --format short
# Look for: "Gateway request successful"
```

### 6.5 Rollback Plan

**If issues occur:**

1. **Disable Gateway models in frontend** (immediate):
   - Remove Gateway models from model selector
   - Users can still use direct Bedrock/OpenAI adapters

2. **Rollback Lambda code** (if backend issues):
   ```bash
   # Get previous version
   aws lambda list-versions-by-function --function-name $FUNCTION_NAME

   # Rollback to previous version
   aws lambda update-alias \
     --function-name $FUNCTION_NAME \
     --name live \
     --function-version <previous-version>
   ```

3. **Remove environment variables** (if needed):
   ```bash
   aws lambda update-function-configuration \
     --function-name $FUNCTION_NAME \
     --environment Variables={BIFROST_GATEWAY_URL=""}
   ```

4. **Existing adapters unaffected**:
   - Direct Bedrock/OpenAI adapters continue working
   - No downtime for existing functionality

### 6.6 Monitoring & Alerting

**CloudWatch Metrics:**

Create custom metrics in Lambda:
```python
# In adapter.py or gateway_client.py
logger.info(
    "Gateway request",
    metric_name="GatewayRequests",
    provider=self.provider,
    model=self.model_name,
    status="success"
)

logger.error(
    "Gateway error",
    metric_name="GatewayErrors",
    provider=self.provider,
    error_type=type(e).__name__
)
```

**CloudWatch Logs Insights Queries:**

```sql
-- Gateway request count by provider/model
fields @timestamp, provider, model
| filter @message like /Gateway request/
| stats count() by provider, model

-- Gateway error rate
fields @timestamp, error_type
| filter @message like /Gateway error/
| stats count() by error_type

-- Gateway latency (p50, p99)
fields @timestamp, response_time_ms
| filter @message like /Gateway request successful/
| stats pct(response_time_ms, 50) as p50, pct(response_time_ms, 99) as p99
```

**CloudWatch Alarms:**

```bash
# Gateway error rate > 5%
aws cloudwatch put-metric-alarm \
  --alarm-name gateway-high-error-rate \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2 \
  --metric-name GatewayErrors \
  --namespace AXonMastery \
  --period 300 \
  --statistic Sum \
  --threshold 5 \
  --alarm-description "Gateway error rate exceeds 5%"

# Gateway p99 latency > 30s
aws cloudwatch put-metric-alarm \
  --alarm-name gateway-high-latency \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2 \
  --metric-name GatewayLatency \
  --namespace AXonMastery \
  --period 300 \
  --statistic p99 \
  --threshold 30000 \
  --alarm-description "Gateway p99 latency exceeds 30 seconds"
```

---

## 7. Success Criteria

### Functional Requirements

- [ ] Gateway adapter successfully registered in adapter registry
- [ ] Models with `gateway.{provider}.{model_id}` format route through Gateway
- [ ] Bedrock Converse API integration works (non-streaming)
- [ ] Bedrock Converse Stream API integration works (streaming)
- [ ] OpenAI Chat Completions API integration works (streaming and non-streaming)
- [ ] Token usage metadata correctly extracted and logged
- [ ] Gateway adapter works with RAG workspaces (document retrieval)
- [ ] Gateway adapter works with conversation history (DynamoDB integration)
- [ ] Gateway adapter works with guardrails (Bedrock and internal)
- [ ] API Key authentication via Secrets Manager
- [ ] Gateway endpoint configuration via config.json → SSM Parameter

### Non-Functional Requirements

- [ ] **Performance:** Gateway latency adds < 500ms overhead vs direct API calls
- [ ] **Reliability:** Gateway error rate < 1% under normal conditions
- [ ] **Retry Logic:** Transient errors (timeout, connection) automatically retried up to 3 times
- [ ] **Error Handling:** User-friendly error messages for all failure modes
- [ ] **Streaming:** Chunks delivered with < 100ms delay
- [ ] **Logging:** All requests logged with provider, model, status, latency
- [ ] **Security:** API keys never logged in plaintext
- [ ] **Isolation:** Gateway adapter failures do not affect other adapters

### Testing Requirements

- [ ] Unit test coverage > 90% for all Gateway components
- [ ] Integration tests pass with real Bifrost Gateway
- [ ] Manual testing checklist completed (frontend integration, error scenarios)
- [ ] Load testing: Gateway handles 100 concurrent requests without degradation

### Deployment Requirements

- [ ] CDK changes deployed (SSM parameter, Lambda env vars)
- [ ] Secrets Manager configured with `BIFROST_API_KEY`
- [ ] Lambda can successfully read both Gateway URL and API key
- [ ] Models table updated with Gateway model entries
- [ ] Rollback plan tested and documented

### Documentation Requirements

- [ ] Design document completed and reviewed (this document)
- [ ] Implementation plan created via writing-plans skill
- [ ] README updated with Gateway adapter usage instructions
- [ ] Troubleshooting guide for common Gateway issues
- [ ] CloudWatch dashboard created for Gateway metrics

---

## 8. Future Enhancements (Out of Scope)

The following features are explicitly **out of scope** for the initial implementation but may be considered in future iterations:

1. **Additional Providers:**
   - Azure OpenAI
   - Anthropic direct API
   - Cohere
   - AI21

2. **Advanced Features:**
   - Model fallback on Gateway failure
   - Request caching (Gateway-level or adapter-level)
   - Cost tracking per user/model
   - Rate limiting per user

3. **Observability:**
   - Distributed tracing (X-Ray integration)
   - Custom CloudWatch dashboard for Gateway metrics
   - Real-time alerting dashboard

4. **Configuration:**
   - Dynamic Gateway endpoint switching (multi-region)
   - Per-model timeout configuration
   - Per-user Gateway routing rules

5. **Frontend:**
   - Gateway model grouping in UI
   - Gateway health status indicator
   - Gateway-specific model settings panel

---

## Appendix A: API Reference

### Bifrost Gateway API Endpoints (Assumed)

**Bedrock Converse (Non-Streaming):**
```http
POST /bedrock/model/{model_id}/converse
Authorization: Bearer {api_key}
Content-Type: application/json

{
  "messages": [
    {"role": "user", "content": [{"text": "Hello"}]}
  ],
  "inferenceConfig": {
    "temperature": 0.7,
    "maxTokens": 1000
  }
}
```

**Response:**
```json
{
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
```

**Bedrock Converse (Streaming):**
```http
POST /bedrock/model/{model_id}/converse-stream
Authorization: Bearer {api_key}
Content-Type: application/json

{
  "messages": [...],
  "inferenceConfig": {...}
}
```

**Streaming Response (Server-Sent Events):**
```
data: {"contentBlockDelta":{"delta":{"text":"Hello"},"contentBlockIndex":0}}
data: {"contentBlockDelta":{"delta":{"text":" there"},"contentBlockIndex":0}}
data: [DONE]
```

**OpenAI Chat Completions:**
```http
POST /openai/v1/chat/completions
Authorization: Bearer {api_key}
Content-Type: application/json

{
  "messages": [{"role": "user", "content": "Hello"}],
  "temperature": 0.7,
  "max_tokens": 1000,
  "stream": false
}
```

**Response:**
```json
{
  "choices": [{
    "message": {
      "role": "assistant",
      "content": "Hi there!"
    }
  }],
  "usage": {
    "prompt_tokens": 10,
    "completion_tokens": 5,
    "total_tokens": 15
  }
}
```

---

## Appendix B: Example Usage

### Example 1: Simple Chat with Gateway Model

**Frontend:**
```typescript
const response = await client.graphql({
  query: sendMessage,
  variables: {
    input: {
      modelId: "gateway.bedrock.anthropic.claude-3-sonnet-20240229-v1:0",
      sessionId: sessionId,
      content: "Hello, how are you?",
      streaming: true
    }
  }
});
```

**Backend Flow:**
1. Lambda receives request with `modelId: "gateway.bedrock.anthropic.claude-3-sonnet-20240229-v1:0"`
2. Registry routes to `GatewayAdapter`
3. GatewayAdapter parses: `provider=bedrock`, `model=anthropic.claude-3-sonnet-20240229-v1:0`
4. GatewayClient calls `POST /bedrock/model/anthropic.claude-3-sonnet-20240229-v1:0/converse-stream`
5. BedrockProviderHandler parses streaming chunks
6. Chunks sent via WebSocket to frontend

### Example 2: RAG with Gateway Model

**Frontend:**
```typescript
const response = await client.graphql({
  query: sendMessage,
  variables: {
    input: {
      modelId: "gateway.openai.gpt-4",
      sessionId: sessionId,
      workspaceId: "workspace-123",
      content: "What does the document say about API limits?",
      streaming: false
    }
  }
});
```

**Backend Flow:**
1. GatewayAdapter initialized with `provider=openai`, `model=gpt-4`
2. Base adapter retrieves documents from workspace (OpenSearch/Aurora)
3. Documents added to context
4. GatewayClient calls `POST /openai/v1/chat/completions` with context
5. Response parsed and returned with document metadata

### Example 3: Error Handling

**Scenario:** Gateway API key is invalid

**User Experience:**
1. User sends message with Gateway model
2. GatewayClient receives 401 from Gateway
3. GatewayAuthenticationError raised
4. Error caught in base adapter's error handler
5. User sees: "Gateway 인증에 실패했습니다. 관리자에게 문의하세요."
6. CloudWatch logs: `ERROR: Gateway authentication failed`

---

## Appendix C: Glossary

| Term | Definition |
|------|------------|
| **Gateway Adapter** | New model adapter that routes LLM requests through Bifrost Gateway |
| **Bifrost** | LiteLLM-based AI Gateway for unified LLM routing and governance |
| **Provider Handler** | Component that converts between LangChain format and provider-specific API format |
| **GatewayClient** | HTTP client for communicating with Bifrost Gateway API |
| **Model ID** | Identifier format: `gateway.{provider}.{model_name}` |
| **SSM Parameter Store** | AWS service for storing configuration values (used for Gateway endpoint URL) |
| **Secrets Manager** | AWS service for storing sensitive credentials (used for API keys) |
| **Registry** | Central adapter lookup system in `genai_core.registry` |
| **Base Adapter** | Abstract class providing common adapter functionality (memory, RAG, guardrails) |
| **Streaming** | Real-time delivery of LLM response chunks as they're generated |

---

## Document History

| Date | Version | Changes | Author |
|------|---------|---------|--------|
| 2026-03-28 | 1.0 | Initial design document | Claude (with user collaboration) |

---

**End of Design Document**
