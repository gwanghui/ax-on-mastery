"""
Word Filter Policy implementation.
"""

from typing import List

from .policy import Policy


class WordFilterPolicy(Policy):
    """
    6. Word Filter Policy
    A policy that checks for specific forbidden keywords in the text.
    """

    _display_name_ko = "금지 단어 필터 정책"
    _display_name_en = "Word Filter Policy"
    _description_ko = (
        "사전에 정의된 금지 단어 목록을 기반으로 단순 키워드 매칭으로 입력 텍스트의 부적절한 표현을 빠르게 차단합니다. "
        "(현재 구현은 스캐폴드 단계로 실제 검증 동작은 비활성 상태)"
    )
    _description_en = (
        "Blocks inappropriate expressions via simple keyword matching against a predefined "
        "forbidden-word list. (Current implementation is a scaffold; validation is not yet active.)"
    )
    _short_description_ko = "금지 단어를 매칭하여 차단합니다 (구현 진행 중)."
    _short_description_en = "Matches and blocks forbidden words (work-in-progress)."
    _sources = ("input",)
    _uses_llm_as_a_judge = False
    _additional_info = "현재는 스캐폴드 — _setup_guard 미구현"

    def __init__(self, forbidden_keywords: List[str] = None, **kwargs):
        self.forbidden_keywords = forbidden_keywords or []
        super().__init__(**kwargs)

    def _setup_guard(self):
        # TODO: Implement word filter guard setup
        pass