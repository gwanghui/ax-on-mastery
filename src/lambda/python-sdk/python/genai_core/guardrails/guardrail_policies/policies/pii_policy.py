"""
PII Policy implementation.
"""
import logging
from typing import List
from guardrails import Guard, AsyncGuard
from guardrails.types import OnFailAction

from .policy import Policy
from genai_core.guardrails.guardrail_policies.validators.pii import PII

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class PIIPolicy(Policy):
    """
    4. PII Policy
    A policy that checks for personally identifiable information (PII) in the text.
    This policy denies any text that contains patterns matching PII, such as social security numbers.
    For example, if the text contains a pattern like "123-45-6789",
    it will be considered PII and will not pass the policy check.
    """

    _display_name_ko = "개인정보 보호 정책"
    _display_name_en = "PII Policy"
    _description_ko = (
        "이메일, 전화번호, 주민등록번호, 은행계좌, 신용카드 등 개인을 식별할 수 있는 "
        "민감 정보를 탐지하여 마스킹하거나 차단합니다. Microsoft Presidio 기반 패턴 매칭과 "
        "한국어 전용 인식기(주민번호, 휴대폰, 은행계좌, 신용카드)를 함께 사용합니다."
    )
    _description_en = (
        "Detects and masks personally identifiable information such as emails, phone numbers, "
        "Korean RRN, bank accounts, and credit cards. Uses Microsoft Presidio with custom Korean recognizers."
    )
    _short_description_ko = "개인정보(PII)를 탐지하고 마스킹합니다."
    _short_description_en = "Detects and masks personally identifiable information."
    _sources = ("output",)
    _uses_llm_as_a_judge = False
    _additional_info = (
        "기본 탐지 항목: US_SSN, EMAIL_ADDRESS, PHONE_NUMBER, KO_MOBILE_PHONE, "
        "KO_RRN, KO_BANK_ACCOUNT, KO_CREDIT_CARD"
    )

    def __init__(self, entities: List[str] = None, mode: str = "mask", validate_checksum: bool = False, **kwargs):
        self.entities = entities or [
            "US_SSN",
            "EMAIL_ADDRESS",
            "PHONE_NUMBER",
            "KO_MOBILE_PHONE",
            "KO_RRN",
            "KO_BANK_ACCOUNT",
            "KO_CREDIT_CARD"
        ]
        self.mode = mode
        self.validate_checksum = validate_checksum
        super().__init__(**kwargs)

    def _setup_guard(self):
        """
        PII 검출을 위한 Guard 설정
        📌 (참고) PII 검증은 Output에 대해서만 수행하므로 Output용 Guard만 설정
        """
        pii_validator = PII(
            entities=self.entities,
            model_name=None,
            on_fail=OnFailAction.FIX if self.mode == "mask" else OnFailAction.EXCEPTION,
            validate_checksum=self.validate_checksum
        )

        # # Output용 동기/비동기 Guard 설정
        # self.guards["output"]["sync"] = Guard().use(pii_validator)
        # self.guards["output"]["async"] = AsyncGuard().use(pii_validator)

        # Output에 대해서만 검증기 설정
        self._setup_guards_for_sources(["output"], pii_validator)

        logger.info(f"[{self.get_policy_name()}] Guard 설정 완료: entities={self.entities}")
