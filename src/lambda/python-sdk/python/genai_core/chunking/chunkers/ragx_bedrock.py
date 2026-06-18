from dataclasses import dataclass
import inspect
import os
import sys
import copy
import logging
import json

# Pipmaster for dynamic library install
import numpy as np
import pipmaster as pm
if not pm.is_installed("aioboto3"):
    pm.install("aioboto3")
import aioboto3
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type,
    before_sleep_log,
    after_log,
    RetryCallState,
)
# Import botocore exceptions for proper exception handling
try:
    from botocore.exceptions import (
        ClientError,
        ConnectionError as BotocoreConnectionError,
        ReadTimeoutError,
    )
except ImportError:
    # If botocore is not installed, define placeholders
    ClientError = Exception
    BotocoreConnectionError = Exception
    ReadTimeoutError = Exception

if sys.version_info < (3, 9):
    from typing import AsyncIterator
else:
    from collections.abc import AsyncIterator
from typing import Union

RETRY_STOP_AFTER_ATTEMPT = 10  # Maximum number of retry attempts
RETRY_WAIT_INITIAL = 10      # Initial wait time in seconds
RETRY_WAIT_MAX = 600        # Maximum wait time in seconds
RETRY_JITTER_MAX = 30       # Maximum jitter time in seconds

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
class BedrockError(Exception):
    """Generic error for issues related to Amazon Bedrock"""


class BedrockRateLimitError(BedrockError):
    """Error for rate limiting and throttling issues"""


class BedrockConnectionError(BedrockError):
    """Error for network and connection issues"""


class BedrockTimeoutError(BedrockError):
    """Error for timeout issues"""


def _set_env_if_present(key: str, value):
    """Set environment variable only if a non-empty value is provided."""
    if value is not None and value != "":
        os.environ[key] = value


def _log_retry_attempt(retry_state: RetryCallState) -> None:
    """Custom callback to log retry attempts with detailed information.

    Args:
        retry_state: The retry state containing information about the attempt
    """
    if retry_state.outcome is None:
        return

    exception = retry_state.outcome.exception()
    if exception is None:
        return

    attempt_number = retry_state.attempt_number
    total_attempts = RETRY_STOP_AFTER_ATTEMPT  # Max attempts configured in @retry decorator
    remaining_attempts = total_attempts - attempt_number

    # Calculate approximate wait time for next retry (exponential with jitter)
    wait_time = 0
    if remaining_attempts > 0 and retry_state.next_action:
        # Get actual wait time from retry_state if available
        wait_time = retry_state.next_action.sleep

    exception_type = type(exception).__name__
    exception_msg = str(exception)

    if remaining_attempts > 0:
        logger.warning(
            f"Bedrock API call failed (Attempt {attempt_number}/{total_attempts}): "
            f"{exception_type} - {exception_msg}. "
            f"Retrying in ~{wait_time:.1f} seconds (with jitter)... "
            f"({remaining_attempts} retry attempt(s) remaining)"
        )
    else:
        logger.error(
            f"Bedrock API call failed after {attempt_number} attempts: "
            f"{exception_type} - {exception_msg}. "
            f"No more retries available. Final failure."
        )


def _handle_bedrock_exception(e: Exception, operation: str = "Bedrock API") -> None:
    """Convert AWS Bedrock exceptions to appropriate custom exceptions.

    Args:
        e: The exception to handle
        operation: Description of the operation for error messages

    Raises:
        BedrockRateLimitError: For rate limiting and throttling issues (retryable)
        BedrockConnectionError: For network and server issues (retryable)
        BedrockTimeoutError: For timeout issues (retryable)
        BedrockError: For validation and other non-retryable errors
    """
    error_message = str(e)

    # Handle botocore ClientError with specific error codes
    if isinstance(e, ClientError):
        error_code = e.response.get("Error", {}).get("Code", "")
        error_msg = e.response.get("Error", {}).get("Message", error_message)

        # Rate limiting and throttling errors (retryable)
        if error_code in [
            "ThrottlingException",
            "ProvisionedThroughputExceededException",
        ]:
            logger.debug(f"{operation} rate limit error (will retry): {error_msg}")
            raise BedrockRateLimitError(f"Rate limit error: {error_msg}")

        # Server errors (retryable)
        elif error_code in ["ServiceUnavailableException", "InternalServerException"]:
            logger.debug(f"{operation} connection error (will retry): {error_msg}")
            raise BedrockConnectionError(f"Service error: {error_msg}")

        # Check for 5xx HTTP status codes (retryable)
        elif e.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0) >= 500:
            logger.debug(f"{operation} server error (will retry): {error_msg}")
            raise BedrockConnectionError(f"Server error: {error_msg}")

        # Validation and other client errors (non-retryable)
        else:
            logger.error(f"{operation} client error (non-retryable): {error_msg}")
            raise BedrockError(f"Client error: {error_msg}")

    # Connection errors (retryable)
    elif isinstance(e, BotocoreConnectionError):
        logger.debug(f"{operation} connection error (will retry): {error_message}")
        raise BedrockConnectionError(f"Connection error: {error_message}")

    # Timeout errors (retryable)
    elif isinstance(e, (ReadTimeoutError, TimeoutError)):
        logger.debug(f"{operation} timeout error (will retry): {error_message}")
        raise BedrockTimeoutError(f"Timeout error: {error_message}")

    # Custom Bedrock errors (already properly typed)
    elif isinstance(
        e,
        (
            BedrockRateLimitError,
            BedrockConnectionError,
            BedrockTimeoutError,
            BedrockError,
        ),
    ):
        raise

    # Unknown errors (non-retryable)
    else:
        logger.error(f"{operation} unexpected error (non-retryable): {error_message}")
        raise BedrockError(f"Unexpected error: {error_message}")

@retry(
    stop=stop_after_attempt(RETRY_STOP_AFTER_ATTEMPT),
    wait=wait_exponential_jitter(initial=RETRY_WAIT_INITIAL, max=RETRY_WAIT_MAX, jitter=RETRY_JITTER_MAX),
    retry=(
        retry_if_exception_type(BedrockRateLimitError)
        | retry_if_exception_type(BedrockConnectionError)
        | retry_if_exception_type(BedrockTimeoutError)
    ),
    before_sleep=_log_retry_attempt,
    reraise=True,
)
async def bedrock_inference(
    model,
    prompt,
    system_prompt=None,
    history_messages=[],
    enable_cot: bool = False,
    aws_access_key_id=None,
    aws_secret_access_key=None,
    aws_session_token=None,
    aws_bedrock_region=None,
    messages=None,
    **kwargs,
) -> Union[str, AsyncIterator[str]]:
    """Invoke Bedrock model asynchronously."""

    if enable_cot:
        # import logging
        logger.debug(
            "enable_cot=True is not supported for Bedrock and will be ignored."
        )
    # 현재 설정된 환경 변수 우선
    access_key = os.environ.get("AWS_ACCESS_KEY_ID") or aws_access_key_id
    secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY") or aws_secret_access_key
    session_token = os.environ.get("AWS_SESSION_TOKEN") or aws_session_token
    _set_env_if_present("AWS_ACCESS_KEY_ID", access_key)
    _set_env_if_present("AWS_SECRET_ACCESS_KEY", secret_key)
    _set_env_if_present("AWS_SESSION_TOKEN", session_token)
    # Amazon Bedrock region은 지정된 파라미터로 우선 설정 -> 환경 변수 AWS_BEDROCK_REGION으로 설정 -> 여기에도 없으면 "us-west-2"로 기본 설정
    aws_bedrock_region = (
        aws_bedrock_region or os.environ.get("AWS_BEDROCK_REGION") or "us-west-2"
    )
    kwargs.pop("hashing_kv", None)
    # Capture stream flag (if provided) and remove from kwargs since it's not a Bedrock API parameter
    # We'll use this to determine whether to call converse_stream or converse
    stream = bool(kwargs.pop("stream", False))
    logger.info(f"📌 Using Amazon Bedrock region: {aws_bedrock_region}, Streaming={stream}")
    # Remove unsupported args for Bedrock Converse API
    for k in [
        "response_format",
        "tools",
        "tool_choice",
        "seed",
        "presence_penalty",
        "frequency_penalty",
        "n",
        "logprobs",
        "top_logprobs",
        "max_completion_tokens",
        "response_format",
    ]:
        kwargs.pop(k, None)

    # If messages are provided directly, use them
    if messages is not None:
        # Filter out None messages and format them properly
        formatted_messages = []
        for msg in messages:
            if msg is None:
                continue

            msg = copy.copy(msg)

            # Convert content to proper Bedrock format
            if isinstance(msg.get("content"), str):
                # Simple string content -> convert to text format
                msg["content"] = [{"text": msg["content"]}]
            elif isinstance(msg.get("content"), list):
                # List content -> convert each item
                new_content = []
                for item in msg["content"]:
                    if isinstance(item, dict):
                        # Check for OpenAI image format and convert to Bedrock format
                        if item.get("type") == "image_url":
                            image_url = item.get("image_url", {}).get("url", "")
                            if image_url.startswith("data:image"):
                                # Extract base64 data and format
                                import base64
                                import re

                                # Parse data URL: data:image/jpeg;base64,<base64_data>
                                match = re.match(r'data:image/(\w+);base64,(.+)', image_url)
                                if match:
                                    image_format = match.group(1).lower()
                                    base64_data = match.group(2)
                                    image_bytes = base64.b64decode(base64_data)

                                    # Convert to Bedrock image format
                                    new_content.append({
                                        "image": {
                                            "format": image_format,
                                            "source": {"bytes": image_bytes}
                                        }
                                    })
                        elif item.get("type") == "text":
                            # OpenAI text format -> Bedrock text format
                            new_content.append({"text": item.get("text", "")})
                        elif "text" in item:
                            # Already in Bedrock format
                            new_content.append(item)
                        elif "image" in item:
                            # Already in Bedrock format
                            new_content.append(item)
                    elif isinstance(item, str):
                        # String item -> convert to text format
                        new_content.append({"text": item})

                msg["content"] = new_content if new_content else [{"text": ""}]

            formatted_messages.append(msg)

        # Separate system messages from user/assistant messages
        system_messages = [m for m in formatted_messages if m.get("role") == "system"]
        conversation_messages = [m for m in formatted_messages if m.get("role") != "system"]

        # Format history messages and prepend them
        history_formatted = []
        for history_message in history_messages:
            message = copy.copy(history_message)
            if isinstance(message.get("content"), str):
                message["content"] = [{"text": message["content"]}]
            history_formatted.append(message)

        # Combine history with new messages
        final_messages = history_formatted + conversation_messages
        final_system_prompt = system_messages[0]["content"][0]["text"] if system_messages else None
    else:
        # Fix message history format
        final_messages = []
        for history_message in history_messages:
            message = copy.copy(history_message)
            message["content"] = [{"text": message["content"]}]
            final_messages.append(message)

        # Add user prompt
        final_messages.append({"role": "user", "content": [{"text": prompt}]})
        final_system_prompt = system_prompt

    # Initialize Converse API arguments
    args = {"modelId": model, "messages": final_messages}

    # Define system prompt
    if final_system_prompt:
        args["system"] = [{"text": final_system_prompt}]

    # Map and set up inference parameters
    inference_params_map = {
        "max_tokens": "maxTokens",
        "top_p": "topP",
        "stop_sequences": "stopSequences",
    }
    if inference_params := list(
        set(kwargs) & set(["max_tokens", "temperature", "top_p", "stop_sequences"])
    ):
        args["inferenceConfig"] = {}
        for param in inference_params:
            args["inferenceConfig"][inference_params_map.get(param, param)] = (
                kwargs.pop(param)
            )

    # Import logging for error handling
    import logging

    # For streaming responses, we need a different approach to keep the connection open
    if stream:
        # Create a session that will be used throughout the streaming process
        session = aioboto3.Session()
        client = None

        # Define the generator function that will manage the client lifecycle
        async def stream_generator():
            nonlocal client

            # Create the client outside the generator to ensure it stays open
            client = await session.client(
                "bedrock-runtime",
                region_name=aws_bedrock_region
            ).__aenter__()
            event_stream = None
            iteration_started = False

            try:
                # Make the API call
                response = await client.converse_stream(**args, **kwargs)
                event_stream = response.get("stream")
                iteration_started = True

                # Process the stream
                async for event in event_stream:
                    # Validate event structure
                    if not event or not isinstance(event, dict):
                        continue

                    if "contentBlockDelta" in event:
                        delta = event["contentBlockDelta"].get("delta", {})
                        text = delta.get("text")
                        if text:
                            yield text
                    # Handle other event types that might indicate stream end
                    elif "messageStop" in event:
                        break

            except Exception as e:
                # Try to clean up resources if possible
                if (
                    iteration_started
                    and event_stream
                    and hasattr(event_stream, "aclose")
                    and callable(getattr(event_stream, "aclose", None))
                ):
                    try:
                        await event_stream.aclose()
                    except Exception as close_error:
                        logging.warning(
                            f"Failed to close Bedrock event stream: {close_error}"
                        )

                # Convert to appropriate exception type
                _handle_bedrock_exception(e, "Bedrock streaming")

            finally:
                # Clean up the event stream
                if (
                    iteration_started
                    and event_stream
                    and hasattr(event_stream, "aclose")
                    and callable(getattr(event_stream, "aclose", None))
                ):
                    try:
                        await event_stream.aclose()
                    except Exception as close_error:
                        logging.warning(
                            f"Failed to close Bedrock event stream in finally block: {close_error}"
                        )

                # Clean up the client
                if client:
                    try:
                        await client.__aexit__(None, None, None)
                    except Exception as client_close_error:
                        logging.warning(
                            f"Failed to close Bedrock client: {client_close_error}"
                        )

        # Return the generator that manages its own lifecycle
        return stream_generator()

    # For non-streaming responses, use the standard async context manager pattern
    # 비동기 병렬 처리를 위해 aioboto3 사용
    session = aioboto3.Session()
    async with session.client(
        "bedrock-runtime", region_name=aws_bedrock_region
    ) as bedrock_async_client:
        try:
            # Use converse for non-streaming responses
            response = await bedrock_async_client.converse(**args, **kwargs)

            # Validate response structure
            if (
                not response
                or "output" not in response
                or "message" not in response["output"]
                or "content" not in response["output"]["message"]
                or not response["output"]["message"]["content"]
            ):
                raise BedrockError("Invalid response structure from Bedrock API")

            content = response["output"]["message"]["content"][0]["text"]

            if not content or content.strip() == "":
                raise BedrockError("Received empty content from Bedrock API")

            return content

        except Exception as e:
            # Convert to appropriate exception type
            _handle_bedrock_exception(e, "Bedrock converse")

def llm_model_func(prompt, system_prompt=None, history_messages=[], **kwargs):
    """LLM model function that supports Bedrock models."""
    # Acquire language preference from kwargs.
    lang = kwargs.pop("lang", "korean")

    # 🔥 더 강력하고 명시적인 언어 지시
    if lang == "korean":
        lang_instruction = """
===== LANGUAGE REQUIREMENT =====
CRITICAL INSTRUCTION: You MUST respond ONLY in Korean (한국어).
- Write ALL text in Korean
- Use Korean for descriptions, summaries, and analysis
- Translate any English content to Korean in your response
- This is a MANDATORY requirement - DO NOT use English in your response
================================
"""
    elif lang:
        lang_instruction = f"\n===== MANDATORY: Respond ONLY in {lang} language ====="
    else:
        lang_instruction = ""

    if system_prompt:
        # 🔥 언어 지시를 맨 앞에 배치 (더 높은 우선순위)
        enhanced_system_prompt = f"{lang_instruction}\n{system_prompt}" if lang_instruction else system_prompt
    else:
        enhanced_system_prompt = lang_instruction if lang_instruction else None

    # Get model ID from environment variable or use default
    # model_id = os.environ.get("RAGX_INFERENCE_MODEL", "global.anthropic.claude-haiku-4-5-20251001-v1:0")
    model_id = os.environ.get("RAGX_INFERENCE_MODEL", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")

    inferenc_result = bedrock_inference(
        model_id,
        prompt,
        system_prompt=enhanced_system_prompt,
        history_messages=history_messages,
        **kwargs,
    )

    logger.info(f"💬 llm_model_func() completed!")

    return inferenc_result

def vision_model_func(
    prompt,
    system_prompt=None,
    history_messages=[],
    image_data=None,
    messages=None,
    **kwargs,
):
    """Vision model function that supports image input for Bedrock models."""
    # Acquire language preference from kwargs.
    lang = kwargs.pop("lang", "korean")

    # 🔥 더 강력하고 명시적인 언어 지시
    if lang == "korean":
        lang_instruction = """
===== LANGUAGE REQUIREMENT =====
CRITICAL INSTRUCTION: You MUST respond ONLY in Korean (한국어).
- Write ALL text in Korean
- Use Korean for descriptions, summaries, and analysis
- Translate any English content to Korean in your response
- This is a MANDATORY requirement - DO NOT use English in your response
================================
"""
    elif lang:
        lang_instruction = f"\n===== MANDATORY: Respond ONLY in {lang} language ====="
    else:
        lang_instruction = ""

    # Get model ID from environment variable or use default
    # model_id = os.environ.get("RAGX_INFERENCE_MODEL", "global.anthropic.claude-haiku-4-5-20251001-v1:0")
    model_id = os.environ.get("RAGX_INFERENCE_MODEL", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")

    # If messages format is provided (for multimodal VLM enhanced query), use it directly
    if messages:
        # Inject language instruction into messages if needed
        enhanced_messages = messages.copy() if messages else []
        if lang_instruction and enhanced_messages:
            # Add language instruction to the first user message or as system message
            if enhanced_messages and enhanced_messages[0].get("role") == "system":
                # 🔥 언어 지시를 맨 앞에 배치 (더 높은 우선순위)
                enhanced_messages[0]["content"] = f"{lang_instruction}\n{enhanced_messages[0]['content']}"
            elif enhanced_messages:
                # Insert system message at the beginning
                enhanced_messages.insert(0, {"role": "system", "content": lang_instruction})

        inference_result = bedrock_inference(
            model_id,
            "",
            system_prompt=None,
            history_messages=[],
            messages=enhanced_messages,
            **kwargs,
        )

        logger.info(f"💬 vision_model_func() completed for messages!")
        return inference_result
    # Traditional single image format
    elif image_data:
        # 🔥 system prompt에도 언어 지시를 맨 앞에 배치
        if system_prompt:
            enhanced_system_prompt = f"{lang_instruction}\n{system_prompt}" if lang_instruction else system_prompt
        else:
            enhanced_system_prompt = lang_instruction if lang_instruction else None

        messages_list = [
            {"role": "system", "content": enhanced_system_prompt}
            if enhanced_system_prompt
            else None,
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_data}"
                        },
                    },
                ],
            }
            if image_data
            else {"role": "user", "content": prompt},
        ]
        # Filter out None values
        messages_list = [m for m in messages_list if m is not None]

        inference_result = bedrock_inference(
            model_id,
            "",
            system_prompt=None,
            history_messages=[],
            messages=messages_list,
            **kwargs,
        )

        logger.info(f"💬 vision_model_func() completed for image data!")
        return inference_result

    # Pure text format
    else:
        return llm_model_func(prompt, system_prompt, history_messages, **kwargs)

@dataclass
class EmbeddingFunc:
    """Embedding function wrapper with dimension validation

    This class wraps an embedding function to ensure that the output embeddings have the correct dimension.
    If wrapped multiple times, the inner wrappers will be automatically unwrapped to prevent
    configuration conflicts where inner wrapper settings would override outer wrapper settings.

    Using functools.partial for parameter binding:
        A common pattern is to use functools.partial to pre-bind model and host parameters
        to an embedding function. When the base embedding function is already decorated with
        @wrap_embedding_func_with_attrs (e.g., ollama_embed), use `.func` to access the
        original unwrapped function to avoid double wrapping:

        Example:
            from functools import partial

            # ❌ Wrong - causes double wrapping (inner EmbeddingFunc still executes)
            func=partial(ollama_embed, embed_model="bge-m3:latest", host="http://localhost:11434")

            # ✅ Correct - access the unwrapped function via .func
            func=partial(ollama_embed.func, embed_model="bge-m3:latest", host="http://localhost:11434")

    Args:
        embedding_dim: Expected dimension of the embeddings(For dimension checking and workspace data isolation in vector DB)
        func: The actual embedding function to wrap
        max_token_size: Enable embedding token limit checking for description summarization(Set embedding_token_limit in LightRAG)
        send_dimensions: Whether to inject embedding_dim argument to underlying function
        model_name: Model name for implementing workspace data isolation in vector DB
    """

    embedding_dim: int
    func: callable
    max_token_size: int | None = None
    send_dimensions: bool = False
    model_name: str | None = (
        None  # Model name for implementing workspace data isolation in vector DB
    )

    def __post_init__(self):
        """Unwrap nested EmbeddingFunc to prevent double wrapping issues.

        When an EmbeddingFunc wraps another EmbeddingFunc, the inner wrapper's
        __call__ preprocessing would override the outer wrapper's settings.
        This method detects and unwraps nested EmbeddingFunc instances to ensure
        that only the outermost wrapper's configuration is applied.
        """
        # Check if func is already an EmbeddingFunc instance and unwrap it
        max_unwrap_depth = 3  # Safety limit to prevent infinite loops
        unwrap_count = 0
        while isinstance(self.func, EmbeddingFunc):
            unwrap_count += 1
            if unwrap_count > max_unwrap_depth:
                raise ValueError(
                    f"EmbeddingFunc unwrap depth exceeded {max_unwrap_depth}. "
                    "Possible circular reference detected."
                )
            # Unwrap to get the original function
            self.func = self.func.func

        if unwrap_count > 0:
            logger.warning(
                f"Detected nested EmbeddingFunc wrapping (depth: {unwrap_count}), "
                "auto-unwrapped to prevent configuration conflicts. "
                "Consider using .func to access the unwrapped function directly."
            )

    async def __call__(self, *args, **kwargs) -> np.ndarray:
        # Only inject embedding_dim when send_dimensions is True
        if self.send_dimensions:
            # Check if user provided embedding_dim parameter
            if "embedding_dim" in kwargs:
                user_provided_dim = kwargs["embedding_dim"]
                # If user's value differs from class attribute, output warning
                if (
                    user_provided_dim is not None
                    and user_provided_dim != self.embedding_dim
                ):
                    logger.warning(
                        f"Ignoring user-provided embedding_dim={user_provided_dim}, "
                        f"using declared embedding_dim={self.embedding_dim} from decorator"
                    )

            # Inject embedding_dim from decorator
            kwargs["embedding_dim"] = self.embedding_dim

        # Check if underlying function supports max_token_size and inject if not provided
        if self.max_token_size is not None and "max_token_size" not in kwargs:
            sig = inspect.signature(self.func)
            if "max_token_size" in sig.parameters:
                kwargs["max_token_size"] = self.max_token_size

        # Call the actual embedding function
        result = await self.func(*args, **kwargs)

        # Validate embedding dimensions using total element count
        total_elements = result.size  # Total number of elements in the numpy array
        expected_dim = self.embedding_dim

        # Check if total elements can be evenly divided by embedding_dim
        if total_elements % expected_dim != 0:
            raise ValueError(
                f"Embedding dimension mismatch detected: "
                f"total elements ({total_elements}) cannot be evenly divided by "
                f"expected dimension ({expected_dim}). "
            )

        # Optional: Verify vector count matches input text count
        actual_vectors = total_elements // expected_dim
        if args and isinstance(args[0], (list, tuple)):
            expected_vectors = len(args[0])
            if actual_vectors != expected_vectors:
                raise ValueError(
                    f"Vector count mismatch: "
                    f"expected {expected_vectors} vectors but got {actual_vectors} vectors (from embedding result)."
                )

        return result

def wrap_embedding_func_with_attrs(**kwargs):
    """Decorator to add embedding dimension and token limit attributes to embedding functions.

    This decorator wraps an async embedding function and returns an EmbeddingFunc instance
    that automatically handles dimension parameter injection and attribute management.

    WARNING: DO NOT apply this decorator to wrapper functions that call other
    decorated embedding functions. This will cause double decoration and parameter
    injection conflicts.

    Correct usage patterns:

    1. Direct decoration:
        ```python
        @wrap_embedding_func_with_attrs(embedding_dim=1536, max_token_size=8192, model_name="my_embedding_model")
        async def my_embed(texts, embedding_dim=None):
            # Direct implementation
            return embeddings
        ```
    2. Double decoration:
        ```python
        @wrap_embedding_func_with_attrs(embedding_dim=1536, max_token_size=8192, model_name="my_embedding_model")
        @retry(...)
        async def openai_embed(texts, ...):
            # Base implementation
            pass

        @wrap_embedding_func_with_attrs(embedding_dim=1024, max_token_size=4096, model_name="another_embedding_model")
        # Note: No @retry here!
        async def new_openai_embed(texts, ...):
            # CRITICAL: Call .func to access unwrapped function
            return await openai_embed.func(texts, ...)  # ✅ Correct
            # return await openai_embed(texts, ...)     # ❌ Wrong - double decoration!
        ```

    The decorated function becomes an EmbeddingFunc instance with:
    - embedding_dim: The embedding dimension
    - max_token_size: Maximum token limit (optional)
    - model_name: Model name (optional)
    - func: The original unwrapped function (access via .func)
    - __call__: Wrapper that injects embedding_dim parameter

    Args:
        embedding_dim: The dimension of embedding vectors
        max_token_size: Maximum number of tokens (optional)
        send_dimensions: Whether to inject embedding_dim as a keyword argument (optional)

    Returns:
        A decorator that wraps the function as an EmbeddingFunc instance
    """

    def final_decro(func) -> EmbeddingFunc:
        new_func = EmbeddingFunc(**kwargs, func=func)
        return new_func

    return final_decro

@wrap_embedding_func_with_attrs(
    embedding_dim=1024, max_token_size=8192, model_name="amazon.titan-embed-text-v2:0"
)
@retry(
    stop=stop_after_attempt(RETRY_STOP_AFTER_ATTEMPT),
    wait=wait_exponential_jitter(initial=RETRY_WAIT_INITIAL, max=RETRY_WAIT_MAX, jitter=RETRY_JITTER_MAX),
    retry=(
        retry_if_exception_type(BedrockRateLimitError)
        | retry_if_exception_type(BedrockConnectionError)
        | retry_if_exception_type(BedrockTimeoutError)
    ),
)
async def bedrock_embed(
    texts: list[str],
    model: str = "amazon.titan-embed-text-v2:0",
    aws_access_key_id=None,
    aws_secret_access_key=None,
    aws_session_token=None,
    aws_bedrock_region=None
) -> np.ndarray:
    # Respect existing env; only set if a non-empty value is available
    access_key = os.environ.get("AWS_ACCESS_KEY_ID") or aws_access_key_id
    secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY") or aws_secret_access_key
    session_token = os.environ.get("AWS_SESSION_TOKEN") or aws_session_token
    _set_env_if_present("AWS_ACCESS_KEY_ID", access_key)
    _set_env_if_present("AWS_SECRET_ACCESS_KEY", secret_key)
    _set_env_if_present("AWS_SESSION_TOKEN", session_token)
    # Amazon Bedrock region은 지정된 파라미터로 우선 설정 -> 환경 변수 AWS_REGION으로 설정 -> 여기에도 없으면 "us-west-2"로 기본 설정
    aws_bedrock_region = (
        aws_bedrock_region
        or os.environ.get("AWS_REGION")
        or "us-west-2"
    )

    session = aioboto3.Session()
    async with session.client(
        "bedrock-runtime", region_name=aws_bedrock_region
    ) as bedrock_async_client:
        try:
            if (model_provider := model.split(".")[0]) == "amazon":
                embed_texts = []
                for text in texts:
                    try:
                        if "v2" in model:
                            body = json.dumps(
                                {
                                    "inputText": text,
                                    # 'dimensions': embedding_dim,
                                    "embeddingTypes": ["float"],
                                }
                            )
                        elif "v1" in model:
                            body = json.dumps({"inputText": text})
                        else:
                            raise BedrockError(f"Model {model} is not supported!")

                        response = await bedrock_async_client.invoke_model(
                            modelId=model,
                            body=body,
                            accept="application/json",
                            contentType="application/json",
                        )

                        response_body = await response.get("body").json()

                        # Validate response structure
                        if not response_body or "embedding" not in response_body:
                            raise BedrockError(
                                f"Invalid embedding response structure for text: {text[:50]}..."
                            )

                        embedding = response_body["embedding"]
                        if not embedding:
                            raise BedrockError(
                                f"Received empty embedding for text: {text[:50]}..."
                            )

                        embed_texts.append(embedding)

                    except Exception as e:
                        # Convert to appropriate exception type
                        _handle_bedrock_exception(
                            e, "Bedrock embedding (amazon, text chunk)"
                        )

            elif model_provider == "cohere":
                try:
                    body = json.dumps(
                        {
                            "texts": texts,
                            "input_type": "search_document",
                            "truncate": "NONE",
                        }
                    )

                    response = await bedrock_async_client.invoke_model(
                        model=model,
                        body=body,
                        accept="application/json",
                        contentType="application/json",
                    )

                    response_body = json.loads(response.get("body").read())

                    # Validate response structure
                    if not response_body or "embeddings" not in response_body:
                        raise BedrockError(
                            "Invalid embedding response structure from Cohere"
                        )

                    embeddings = response_body["embeddings"]
                    if not embeddings or len(embeddings) != len(texts):
                        raise BedrockError(
                            f"Invalid embeddings count: expected {len(texts)}, got {len(embeddings) if embeddings else 0}"
                        )

                    embed_texts = embeddings

                except Exception as e:
                    # Convert to appropriate exception type
                    _handle_bedrock_exception(e, "Bedrock embedding (cohere)")

            else:
                raise BedrockError(
                    f"Model provider '{model_provider}' is not supported!"
                )

            # Final validation
            if not embed_texts:
                raise BedrockError("No embeddings generated")

            return np.array(embed_texts)

        except Exception as e:
            # Convert to appropriate exception type
            _handle_bedrock_exception(e, "Bedrock embedding")
