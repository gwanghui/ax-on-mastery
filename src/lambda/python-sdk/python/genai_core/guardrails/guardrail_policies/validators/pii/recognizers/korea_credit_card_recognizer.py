from presidio_analyzer import Pattern, PatternRecognizer

"""
한국 신용카드번호 인식기
개인정보에 관한 정규표현식 참고 사이트
- https://info-lab.tistory.com/292 
"""

class KoreaCreditCardRecognizer(PatternRecognizer):
    """한국 신용카드번호 인식기"""

    PATTERNS = [
        Pattern(
            "KO_CREDIT_CARD_PATTERN",
            r"([0-9]{4}[-\s]?){3}[0-9]{4}",
            0.8
        ),
    ]

    CONTEXT = ["신용카드", "카드번호", "신용", "card"]

    def __init__(self, supported_language="ko", validate_checksum: bool = False):
        super().__init__(
            supported_entity="KO_CREDIT_CARD",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum
