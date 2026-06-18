from presidio_analyzer import Pattern, PatternRecognizer

"""
한국 은행 계좌번호 인식기
개인정보에 관한 정규표현식 참고 사이트
- https://info-lab.tistory.com/292 
"""

class KoreaBankAccountRecognizer(PatternRecognizer):
    """한국 은행 계좌번호 인식기"""

    PATTERNS = [
        Pattern(
            "KO_BANK_ACCOUNT_PATTERN",
            r"(\d{10,14}|(\d{1,6}(-\d{1,6}){1,3}))",
            0.6
        ),
    ]

    CONTEXT = ["계좌번호", "계좌", "은행", "예금", "적금", "account"]

    def __init__(self, supported_language="ko", validate_checksum: bool = False):
        super().__init__(
            supported_entity="KO_BANK_ACCOUNT",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum
