"""LangChain BaseChatModel implementation backed by pycaesar."""

from typing import Any, Iterator, List, Optional

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from pycaesar import CaesarClient


class CaesarChatModel(BaseChatModel):
    """LangChain ChatModel that sends requests through AX on Mastery's AppSync API.

    Example:
        >>> from pycaesar import CaesarClient
        >>> from langchain_caesar import CaesarChatModel
        >>>
        >>> client = CaesarClient(username="user", password="pass")
        >>> llm = CaesarChatModel(client=client)
        >>> llm.invoke("안녕하세요")
    """

    client: Any  # CaesarClient instance
    model_name: str = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    provider: str = "bedrock"
    workspace_id: Optional[str] = None
    max_tokens: int = 2000
    temperature: float = 0.7
    top_p: float = 0.9
    timeout: float = 120

    class Config:
        arbitrary_types_allowed = True

    @property
    def _llm_type(self) -> str:
        return "caesar"

    @property
    def _identifying_params(self) -> dict:
        return {
            "model_name": self.model_name,
            "provider": self.provider,
            "workspace_id": self.workspace_id,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
        }

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Generate a response from the model."""
        text = self._messages_to_text(messages)

        response = self.client.chat(
            text=text,
            model=kwargs.get("model", self.model_name),
            provider=kwargs.get("provider", self.provider),
            workspace_id=kwargs.get("workspace_id", self.workspace_id),
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
            temperature=kwargs.get("temperature", self.temperature),
            top_p=kwargs.get("top_p", self.top_p),
            timeout=kwargs.get("timeout", self.timeout),
        )

        message = AIMessage(content=response.content)
        generation = ChatGeneration(message=message)
        return ChatResult(generations=[generation])

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        """Stream response tokens from the model."""
        text = self._messages_to_text(messages)

        for token in self.client.chat_stream(
            text=text,
            model=kwargs.get("model", self.model_name),
            provider=kwargs.get("provider", self.provider),
            workspace_id=kwargs.get("workspace_id", self.workspace_id),
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
            temperature=kwargs.get("temperature", self.temperature),
            top_p=kwargs.get("top_p", self.top_p),
            timeout=kwargs.get("timeout", self.timeout),
        ):
            chunk = ChatGenerationChunk(
                message=AIMessageChunk(content=token)
            )
            if run_manager:
                run_manager.on_llm_new_token(token, chunk=chunk)
            yield chunk

    @staticmethod
    def _messages_to_text(messages: List[BaseMessage]) -> str:
        """Convert LangChain messages to a single text prompt.

        The AX on Mastery backend handles its own conversation history
        via session_id, so we primarily use the last human message.
        System messages are prepended as context.
        """
        parts = []
        for msg in messages:
            if msg.type == "system":
                parts.append(f"[System] {msg.content}")
            elif msg.type == "human":
                parts.append(msg.content)
            elif msg.type == "ai":
                # Include AI messages for context if needed
                parts.append(f"[Assistant] {msg.content}")

        return "\n".join(parts)
