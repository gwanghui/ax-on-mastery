class CaesarError(Exception):
    """Base exception for pycaesar."""


class AuthenticationError(CaesarError):
    """Raised when authentication fails."""


class GraphQLError(CaesarError):
    """Raised when a GraphQL request returns errors."""

    def __init__(self, errors: list, message: str = "GraphQL request failed"):
        self.errors = errors
        super().__init__(f"{message}: {errors}")


class WebSocketError(CaesarError):
    """Raised when a WebSocket operation fails."""


class TimeoutError(CaesarError):
    """Raised when an operation times out."""
