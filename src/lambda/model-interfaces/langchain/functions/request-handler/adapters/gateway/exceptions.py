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


class GatewayRateLimitError(GatewayError):
    """
    Rate Limit 또는 Throttling 에러.

    허용된 호출 횟수나 비용을 초과한 경우 발생.
    재시도하지 않고 즉시 클라이언트에게 전달.
    """

    def __init__(self, status_code: int, message: str, details: str = None):
        """
        Initialize rate limit error.

        Args:
            status_code: HTTP 상태 코드 (429, 503 등)
            message: 사용자에게 표시할 메시지
            details: 원본 에러 상세 정보 (디버깅용)
        """
        self.status_code = status_code
        self.details = details
        super().__init__(message)
