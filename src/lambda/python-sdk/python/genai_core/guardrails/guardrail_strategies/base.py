"""
Base interface for guardrail strategies.
"""

from abc import ABC, abstractmethod
from typing import Union, List, Literal

from genai_core.guardrails.models.validation_output import ValidationOutput

class GuardrailStrategy(ABC):
    """Base guardrail strategy interface that all strategies must implement."""

    @classmethod
    @abstractmethod
    def get_strategy_name(cls) -> str:
        """Return the name of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        """Return the display name of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        """Return the description of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_priority(cls) -> int:
        """Return the display priority of the strategy (lower number = higher priority)."""
        pass

    @abstractmethod
    def validate(self, text: str, *, context: Union[str, List[str]] = None, source: Literal['input', 'output'] = 'input', **kwargs) -> ValidationOutput:
        """
        Validate the given text against the guardrail strategy (Synchronous).
        가드레일 전략에 따라 주어진 텍스트를 검증합니다 (동기 방식).
        :param text: 검증할 텍스트, 사용자 입력 혹은 LLM 출력, LLM 출력일 경우 kwargs로 message={"user_message": "..."} 포함 가능
        :param context: 켄텍스트 (RAG 등에서 사용), 문자열 혹은 문자열 리스트
        :param source: 입력 혹은 출력 검증 여부, 'input' 혹은 'output'
        :param kwargs: 추가 파라미터
        :return:
        """
        pass

    @abstractmethod
    async def async_validate(self, text: str, *, context: Union[str, List[str]] = None, source: Literal['input', 'output'] = 'input', **kwargs) -> ValidationOutput:
        """
        Validate the given text against the guardrail strategy (Asynchronous).
        가드레일 전략에 따라 주어진 텍스트를 검증합니다 (비동기 방식).
        :param text: 검증할 텍스트, 사용자 입력 혹은 LLM 출력, LLM 출력일 경우 kwargs로 message={"user_message": "..."} 포함 가능
        :param context: 켄텍스트 (RAG 등에서 사용), 문자열 혹은 문자열 리스트
        :param source: 입력 혹은 출력 검증 여부, 'input' 혹은 'output'
        :param kwargs: 추가 파라미터
        :return:
        """
        pass
