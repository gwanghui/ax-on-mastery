# flake8: noqa
from adapters.bedrock.base import *
from adapters.bedrock.media import *
from genai_core.registry import registry

# Register bedrock adapters
registry.register(r"^advanced_rag_bedrock.*.anthropic.claude*", BedrockChatAdapter)
