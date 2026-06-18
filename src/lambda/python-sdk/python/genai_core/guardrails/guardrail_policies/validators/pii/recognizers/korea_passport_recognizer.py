from presidio_analyzer import PatternRecognizer, Pattern

"""
한국 여권 번호 인식기
"""

class KoreaPassportRecognizer(PatternRecognizer):
    """한국 여권 번호 인식기"""
    PATTERNS = [
        Pattern(
            "KO_PASSPORT_PATTERN",
            r"([a-zA-Z]{1}|[a-zA-Z]{2})\d{8}",
            0.7
        ),
    ]

    CONTEXT = ["여권번호", "여권", "passport"]

    def __init__(self, supported_language="ko", validate_checksum: bool = False):
        super().__init__(
            supported_entity="KO_PASSPORT",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum
