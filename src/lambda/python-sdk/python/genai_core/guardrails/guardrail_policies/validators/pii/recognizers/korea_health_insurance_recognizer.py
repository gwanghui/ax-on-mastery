from presidio_analyzer import PatternRecognizer, Pattern

"""
한국 건강보험 번호 인식기
"""

class KoreaHealthInsuranceRecognizer(PatternRecognizer):
    """한국 건강보험 번호 인식기"""
    PATTERNS = [
        Pattern(
            "KO_HEALTH_INSURANCE_PATTERN",
            r"[1257][-~.[:space:]][0-9]{10}",
            0.7
        ),
    ]

    CONTEXT = ["건강보험", "보험번호", "보험", "health", "insurance"]

    def __init__(self, supported_language="ko", validate_checksum: bool = False):
        super().__init__(
            supported_entity="KO_HEALTH_INSURANCE",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum
