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
            return self._make_request_with_retry(method, url, json_data, stream)
        except requests.ConnectionError as e:
            logger.error(f"Gateway connection failed: {e}")
            raise GatewayConnectionError(f"Unable to connect to Gateway at {url}")
        except requests.Timeout as e:
            logger.error(f"Gateway request timeout: {e}")
            raise GatewayConnectionError(f"Gateway request timeout after {self.timeout}s")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((requests.Timeout, requests.ConnectionError)),
        reraise=True
    )
    def _make_request_with_retry(
        self,
        method: str,
        url: str,
        json_data: Optional[Dict] = None,
        stream: bool = False
    ) -> Union[Dict[str, Any], requests.Response]:
        """Internal method with retry decorator applied."""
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

    def _is_rate_limit_error(self, response: requests.Response) -> bool:
        """
        Rate Limit 또는 Throttling 에러 여부 판단.

        Args:
            response: HTTP 응답 객체

        Returns:
            Rate Limit 에러인 경우 True
        """
        # HTTP 상태 코드 체크
        if response.status_code in (429, 503):
            # 503의 경우 응답 바디도 확인 필요 (Throttling인지 일반 장애인지)
            if response.status_code == 429:
                return True

        # 응답 바디에서 에러 타입 확인
        try:
            body = response.json()
            error_type = body.get("error", {}).get("type", "")
            error_code = body.get("error", {}).get("code", "")
            error_message = body.get("message", "").lower()

            # 알려진 Throttling/Rate Limit 에러 패턴
            throttling_patterns = [
                "throttlingexception",
                "toomanyrequestsexception",
                "ratelimitexceeded",
                "quotaexceeded",
                "rate limit",
                "throttle",
                "quota"
            ]

            for pattern in throttling_patterns:
                if pattern in error_type.lower() or \
                   pattern in error_code.lower() or \
                   pattern in error_message:
                    return True

        except (ValueError, AttributeError, KeyError):
            # JSON 파싱 실패 시 상태 코드만으로 판단
            pass

        return False

    def _handle_error_response(self, response: requests.Response):
        """Handle HTTP error responses."""
        status_code = response.status_code

        # Rate Limit/Throttling 우선 체크
        if self._is_rate_limit_error(response):
            logger.warning(
                f"Gateway rate limit exceeded: status_code={status_code}, "
                f"response={response.text[:200]}"  # 처음 200자만 로깅
            )
            from .exceptions import GatewayRateLimitError
            raise GatewayRateLimitError(
                status_code=status_code,
                message="허용된 호출 횟수나 비용을 초과하였습니다.",
                details=response.text
            )

        # 기존 에러 처리
        error_messages = {
            403: "이 모델에 대한 접근 권한이 없습니다.",
            404: "요청한 모델을 찾을 수 없습니다.",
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
