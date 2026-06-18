import re
from presidio_analyzer import Pattern, PatternRecognizer

"""
한국 주민등록번호 인식기
"""

class KoreaRRNRecognizer(PatternRecognizer):
    """한국 주민등록번호 인식기"""
    PATTERNS = [
        Pattern(
            "KO_RRN_PATTERN",
            r"\d{6}[-\s]?[1-4]\d{6}",
            0.95
        ),
    ]

    CONTEXT = ["주민등록번호", "주민번호", "생년월일", "RRN"]

    def __init__(self, supported_language="ko", validate_checksum=False):
        super().__init__(
            supported_entity="KO_RRN",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum

    def validate_result(self, pattern_text):
        clean_text = re.sub(r'[-\s]', '', pattern_text)
        if len(clean_text) != 13:
            return False
        if not self.validate_checksum:
            return True
        try:
            weights = [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5]
            total = sum(int(clean_text[i]) * weights[i] for i in range(12))
            check_digit = (11 - (total % 11)) % 10
            return int(clean_text[12]) == check_digit
        except (ValueError, IndexError):
            return False
