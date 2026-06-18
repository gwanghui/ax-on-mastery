"""Provider implementation for Bedrock."""

import concurrent.futures
import json
import logging
import os

import boto3
import langextract as lx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type,
)
from botocore.exceptions import (
    ClientError,
    ConnectionError as BotocoreConnectionError,
    ReadTimeoutError,
)

AWS_DEFAULT_REGION = "us-west-2"

# Retry configuration (matching ragx_bedrock.py pattern)
RETRY_STOP_AFTER_ATTEMPT = 10  # Maximum number of retry attempts
RETRY_WAIT_INITIAL = 10        # Initial wait time in seconds
RETRY_WAIT_MAX = 600           # Maximum wait time in seconds
RETRY_JITTER_MAX = 30          # Maximum jitter time in seconds

logger = logging.getLogger(__name__)


# Custom exception classes for Bedrock API errors
class BedrockError(Exception):
    """Generic error for Bedrock API issues"""


class BedrockRateLimitError(BedrockError):
    """Rate limiting and throttling errors (retryable)"""


class BedrockConnectionError(BedrockError):
    """Network and server errors (retryable)"""


class BedrockTimeoutError(BedrockError):
    """Timeout errors (retryable)"""


def _handle_bedrock_exception(e: Exception) -> None:
    """Convert boto3 exceptions to custom Bedrock exceptions.

    Args:
        e: The exception to handle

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
        if error_code in ["ThrottlingException", "ProvisionedThroughputExceededException"]:
            logger.debug(f"Bedrock rate limit error (will retry): {error_msg}")
            raise BedrockRateLimitError(f"Rate limit: {error_msg}")

        # Server errors (retryable)
        elif error_code in ["ServiceUnavailableException", "InternalServerException"]:
            logger.debug(f"Bedrock server error (will retry): {error_msg}")
            raise BedrockConnectionError(f"Service error: {error_msg}")

        # Check for 5xx HTTP status codes (retryable)
        elif e.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0) >= 500:
            logger.debug(f"Bedrock 5xx error (will retry): {error_msg}")
            raise BedrockConnectionError(f"Server error: {error_msg}")

        # Validation and other client errors (non-retryable)
        else:
            logger.error(f"Bedrock client error (non-retryable): {error_msg}")
            raise BedrockError(f"Client error: {error_msg}")

    # Connection errors (retryable)
    elif isinstance(e, BotocoreConnectionError):
        logger.debug(f"Bedrock connection error (will retry): {error_message}")
        raise BedrockConnectionError(f"Connection error: {error_message}")

    # Timeout errors (retryable)
    elif isinstance(e, (ReadTimeoutError, TimeoutError)):
        logger.debug(f"Bedrock timeout error (will retry): {error_message}")
        raise BedrockTimeoutError(f"Timeout: {error_message}")

    # Custom Bedrock errors (already properly typed)
    elif isinstance(e, (BedrockRateLimitError, BedrockConnectionError, BedrockTimeoutError, BedrockError)):
        raise

    # Unknown errors (non-retryable)
    else:
        logger.error(f"Bedrock unexpected error (non-retryable): {error_message}")
        raise BedrockError(f"Unexpected error: {error_message}")


def _log_retry_attempt(retry_state):
    """Log retry attempts with details.

    Args:
        retry_state: The retry state containing information about the attempt
    """
    if retry_state.outcome is None:
        return

    exception = retry_state.outcome.exception()
    if exception is None:
        return

    attempt_number = retry_state.attempt_number
    total_attempts = RETRY_STOP_AFTER_ATTEMPT
    remaining_attempts = total_attempts - attempt_number

    # Calculate wait time for next retry
    wait_time = 0
    if remaining_attempts > 0 and retry_state.next_action:
        wait_time = retry_state.next_action.sleep

    exception_type = type(exception).__name__
    exception_msg = str(exception)

    if remaining_attempts > 0:
        logger.warning(
            f"Bedrock API retry {attempt_number}/{total_attempts}: "
            f"{exception_type} - {exception_msg}. "
            f"Retrying in ~{wait_time:.1f}s ({remaining_attempts} attempts remaining)"
        )
    else:
        logger.error(
            f"Bedrock API failed after {attempt_number} attempts: "
            f"{exception_type} - {exception_msg}. No more retries."
        )


@lx.providers.registry.register(r"^bedrock/", priority=10)
class BedrockLanguageModel(lx.inference.BaseLanguageModel):
    """LangExtract provider for Bedrock, and adapted to support different Amazon Bedrock region from the default AWS region.
    See: https://github.com/andyxhadji/langextract-bedrock/tree/main

    This provider handles model IDs matching: ['^bedrock/']
    """

    def __init__(
        self,
        model_id: str,
        api_method: str = "converse",
        max_workers: int = 1,
        **kwargs,
    ):
        """Initialize the Bedrock provider.

        Args:
            model_id: The model identifier.
            api_key: API key for authentication.
            max_workers: The maximum number of workers to use for parallel inference.
            **kwargs: Additional provider-specific parameters.
        """
        super().__init__()
        self.model_id = model_id.replace("bedrock/", "")
        self.process_prompt_fn = self.get_process_prompt_fn(api_method)
        self.max_workers = max_workers

        # Log max_workers configuration for debugging
        logger.info(f"BedrockLanguageModel initialized: model_id={self.model_id}, max_workers={self.max_workers}")

        # has_bearer_token = "AWS_BEARER_TOKEN_BEDROCK" in os.environ
        # has_aws_creds = (
        #     "AWS_ACCESS_KEY_ID" in os.environ and "AWS_SECRET_ACCESS_KEY" in os.environ
        # )

        aws_profile = os.environ.get("AWS_PROFILE", False)

        # if not (has_bearer_token or has_aws_creds or aws_profile):
        #     raise ValueError(
        #         "Either AWS_BEARER_TOKEN_BEDROCK,"
        #         " AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY or AWS_PROFILE must be set"
        #     )

        # Check if "aws_bedrock_region" is provided in kwargs.
        if "aws_bedrock_region" in kwargs:
            aws_bedrock_region = kwargs["aws_bedrock_region"]      
        else:
            # Set region, defaulting to us-west-2 if not specified
            # if "AWS_DEFAULT_REGION" in os.environ:
            #     region = os.environ["AWS_DEFAULT_REGION"]
            # else:
            #     region = AWS_DEFAULT_REGION
            aws_bedrock_region = os.getenv("AWS_BEDROCK_REGION", os.getenv("AWS_DEFAULT_REGION", AWS_DEFAULT_REGION))

        if aws_profile:
            session = boto3.Session(profile_name=aws_profile)
            self.client = session.client(
                service_name="bedrock-runtime", region_name=aws_bedrock_region
            )
        else:
            self.client = boto3.client(
                service_name="bedrock-runtime", region_name=aws_bedrock_region
            )

    def get_process_prompt_fn(self, api_method):
        if api_method == "converse":
            return self._process_prompt_converse
        elif api_method == "invoke":
            return self._process_prompt_invoke
        else:
            raise ValueError(f"Invalid API method: {api_method}")

    def set_config(self, kwargs):
        config = {}
        if "temperature" in kwargs:
            config["temperature"] = kwargs["temperature"]
        # (2026-02-06) KSH: Top_p는 Claude Sonnet 4.5 모델 이상에서 temperature와 함께 사용 불가
        # if "top_p" in kwargs:
        #     config["topP"] = kwargs["top_p"]
        if "max_tokens" in kwargs:
            config["maxTokens"] = kwargs["max_tokens"]
        if "max_tokens_to_sample" in kwargs:
            config["max_tokens_to_sample"] = kwargs["max_tokens_to_sample"]
        return config

    @retry(
        stop=stop_after_attempt(RETRY_STOP_AFTER_ATTEMPT),
        wait=wait_exponential_jitter(
            initial=RETRY_WAIT_INITIAL,
            max=RETRY_WAIT_MAX,
            jitter=RETRY_JITTER_MAX
        ),
        retry=(
            retry_if_exception_type(BedrockRateLimitError)
            | retry_if_exception_type(BedrockConnectionError)
            | retry_if_exception_type(BedrockTimeoutError)
        ),
        before_sleep=_log_retry_attempt,
        reraise=True,
    )
    def _process_prompt_converse(
        self,
        prompt,
        config,
        tools=None,
        tool_executor=None,
        tool_choice={"auto": {}},
    ):
        messages = [{"role": "user", "content": [{"text": prompt}]}]
        kwargs = {
            "modelId": self.model_id,
            "messages": messages,
            "inferenceConfig": config,
        }
        if tools:
            kwargs["toolConfig"] = {"tools": tools, "toolChoice": tool_choice}

        try:
            response = self.client.converse(**kwargs)
        except Exception as e:
            _handle_bedrock_exception(e)
        content = response.get("output", {}).get("message", {}).get("content", [])

        # If the model asks to use a tool, execute and send the result back
        tool_use_part = next(
            (
                p.get("toolUse")
                for p in content
                if isinstance(p, dict) and "toolUse" in p
            ),
            None,
        )
        if tool_use_part and tool_executor:
            tool_name = tool_use_part.get("toolName") or tool_use_part.get("name")
            tool_input = tool_use_part.get("input") or {}
            tool_use_id = tool_use_part.get("toolUseId") or tool_use_part.get(
                "id", "tool-1"
            )

            if tool_name in tool_executor:
                try:
                    tool_result = tool_executor[tool_name](tool_input)
                except Exception as exc:
                    tool_result = {"error": str(exc)}
            else:
                tool_result = {"error": f"No executor for tool '{tool_name}'"}

            followup_messages = [
                messages[0],
                {"role": "assistant", "content": [{"toolUse": tool_use_part}]},
                {
                    "role": "user",
                    "content": [
                        {
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"json": tool_result}],
                            }
                        }
                    ],
                },
            ]

            followup_kwargs = {
                "modelId": self.model_id,
                "messages": followup_messages,
                "inferenceConfig": config,
            }
            if tools:
                followup_kwargs["toolConfig"] = {"tools": tools}

            response = self.client.converse(**followup_kwargs)
            content = response.get("output", {}).get("message", {}).get("content", [])

        for part in content:
            if isinstance(part, dict) and "text" in part:
                return part["text"]
            if isinstance(part, dict) and "json" in part:
                return json.dumps(part["json"])
        return ""

    @retry(
        stop=stop_after_attempt(RETRY_STOP_AFTER_ATTEMPT),
        wait=wait_exponential_jitter(
            initial=RETRY_WAIT_INITIAL,
            max=RETRY_WAIT_MAX,
            jitter=RETRY_JITTER_MAX
        ),
        retry=(
            retry_if_exception_type(BedrockRateLimitError)
            | retry_if_exception_type(BedrockConnectionError)
            | retry_if_exception_type(BedrockTimeoutError)
        ),
        reraise=True,
    )
    def _process_prompt_invoke(self, prompt, config, **_):
        body = {
            "prompt": prompt,
        }
        body.update(config)
        try:
            response = self.client.invoke_model(
                modelId=self.model_id,
                body=json.dumps(body),
                contentType="application/json",
                accept="application/json",
            )
            return response.get("body").read()
        except Exception as e:
            _handle_bedrock_exception(e)

    def infer(self, batch_prompts, **kwargs):
        """Run inference on a batch of prompts.

        Args:
            batch_prompts: List of prompts to process.
            **kwargs: Additional inference parameters.

        Yields:
            Lists of ScoredOutput objects, one per prompt.
        """
        config = self.set_config(kwargs)

        tools = kwargs.get("tools", None)
        tool_choice = kwargs.get("tool_choice", {"auto": {}})
        tool_executor = kwargs.get("tool_executor", None)

        # Log batch processing details
        logger.info(f"BedrockLanguageModel.infer: batch_size={len(batch_prompts)}, max_workers={self.max_workers}, parallel={'YES' if len(batch_prompts) > 1 and self.max_workers > 1 else 'NO'}")

        if len(batch_prompts) > 1 and self.max_workers > 1:
            with concurrent.futures.ThreadPoolExecutor(
                max_workers=min(self.max_workers, len(batch_prompts))
            ) as executor:
                future_to_index = {
                    executor.submit(
                        self.process_prompt_fn,
                        prompt,
                        config,
                        tools,
                        tool_executor,
                        tool_choice,
                    ): i
                    for i, prompt in enumerate(batch_prompts)
                }

                results = [None] * len(batch_prompts)
                for future in concurrent.futures.as_completed(future_to_index):
                    index = future_to_index[future]
                    try:
                        output = future.result()
                        results[index] = lx.inference.ScoredOutput(
                            score=1.0, output=output
                        )
                    except Exception as e:
                        raise RuntimeError(f"Parallel inference error: {str(e)}") from e

                for result in results:
                    if result is None:
                        raise RuntimeError("Failed to process one or more prompts")
                    yield [result]
        else:
            for prompt in batch_prompts:
                output = self.process_prompt_fn(
                    prompt,
                    config,
                    tools=tools,
                    tool_executor=tool_executor,
                    tool_choice=tool_choice,
                )
                yield [lx.inference.ScoredOutput(score=1.0, output=output)]