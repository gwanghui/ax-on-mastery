from pycaesar.chat import ChatStream
from pycaesar.client import CaesarClient
from pycaesar.exceptions import (
    CaesarError,
    AuthenticationError,
    GraphQLError,
    WebSocketError,
)

__version__ = "0.1.0"

__all__ = [
    "CaesarClient",
    "ChatStream",
    "CaesarError",
    "AuthenticationError",
    "GraphQLError",
    "WebSocketError",
]
