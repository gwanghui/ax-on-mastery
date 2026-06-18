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
