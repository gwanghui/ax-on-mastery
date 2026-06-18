"""Gateway adapter for routing LLM requests through Bifrost Gateway."""

from genai_core.registry import registry
from .adapter import GatewayAdapter
from .gateway_client import GatewayClient
from .gateway_llm import GatewayLLM
from .providers.bedrock import BedrockProviderHandler
from .providers.openai import OpenAIProviderHandler

# Register gateway adapters for Bedrock models
registry.register("gateway.bedrock.*", GatewayAdapter)

# Register gateway adapters for OpenAI models
registry.register("gateway.openai.*", GatewayAdapter)

__all__ = [
    "GatewayAdapter",
    "GatewayClient",
    "GatewayLLM",
    "BedrockProviderHandler",
    "OpenAIProviderHandler",
]
