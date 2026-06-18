from presidio_analyzer import Pattern, PatternRecognizer

"""
한국 운전면허번호 인식기
"""

class KoreaDriverLicenseRecognizer(PatternRecognizer):
    """한국 운전면허번호 인식기"""
    PATTERNS = [
        Pattern(
            "KO_DRIVER_LICENSE_PATTERN",
            r"(\d{2}-\d{2}-\d{6}-\d{2})",
            0.8
        ),
    ]

    CONTEXT = ["운전면허", "면허번호", "운전", "license", "driver"]

    def __init__(self, supported_language="ko", validate_checksum: bool = False):
        super().__init__(
            supported_entity="KO_DRIVER_LICENSE",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum
