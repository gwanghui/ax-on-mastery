from presidio_analyzer import PatternRecognizer, Pattern

"""
한국 주소 인식기
"""

class KoreaAddressRecognizer(PatternRecognizer):
    """한국 주소 인식기"""
    PATTERNS = [
        Pattern(
            "KO_ADDRESS_PATTERN",
            r"(([가-힣A-Za-z·\d~\-\.]{2,}(로|길).[\d]+)|([가-힣A-Za-z·\d~\-\.]+(읍|동)\s)[\d]+)",
            0.6
        ),
    ]

    CONTEXT = ["주소", "거주지", "location", "address"]

    def __init__(self, supported_language="ko", validate_checksum: bool = False):
        super().__init__(
            supported_entity="KO_ADDRESS",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum
