from presidio_analyzer import PatternRecognizer, Pattern

"""
외국인 등록 번호
"""

class KoreaForeignResidentRegistrationRecognizer(PatternRecognizer):
    """한국 외국인 등록 번호 인식기"""
    PATTERNS = [
        Pattern(
            "KO_FOREIGN_RESIDENT_REGISTRATION_PATTERN",
            r"([01][0-9]{5}[[:space:]~-]+[1-8][0-9]{6}|[2-9][0-9]{5}[[:space:]~-]+[1256][0-9]{6})",
            0.6,
        ),
    ]

    CONTEXT = ["외국인등록번호", "외국인", "등록번호", "주민등록번호", "foreigner", "registration number"]

    def __init__(self, supported_language="ko", validate_checksum: bool = False):
        super().__init__(
            supported_entity="KO_FOREIGN_RESIDENT_REGISTRATION",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum
