import re
from presidio_analyzer import Pattern, PatternRecognizer

"""
한국 전화번호 인식기
개인정보에 관한 정규표현식 참고 사이트
- https://info-lab.tistory.com/292 
"""

class KoreaMobilePhoneRecognizer(PatternRecognizer):
    """한국 전화번호 인식기"""

    PATTERNS = [
        Pattern(
            "KO_MOBILE_GENERAL",
            # 🚨 (주의)
            # - 숫자와 "-" (Hyphen)아 앞뒤로 있을 경우 매칭되지 않음.
            # - 그 이외의 문자(공백, 콤마 등) 앞뒤로 있을 경우 매칭됨.
            r"(?<![0-9-])(\d{2,3}[ ,-]-?\d{2,4}[ ,-]-?\d{4})(?![0-9-])",
            0.7
        ),
    ]
    CONTEXT = ["전화", "번호", "핸드폰", "휴대폰", "연락처", "phone", "mobile", "cell", "telephone"]

    def __init__(self, supported_language: str = "ko", validate_checksum: bool = False):
        super().__init__(
            supported_entity="KO_MOBILE_PHONE",
            patterns=self.PATTERNS,
            context=self.CONTEXT,
            supported_language=supported_language
        )
        self.validate_checksum = validate_checksum

    def validate(self, phone_number: str) -> bool:
        clean_number = re.sub(r'[^\d]', '', phone_number)
        if clean_number.startswith('010') and len(clean_number) == 11:
            return True
        if clean_number.startswith('8210') and len(clean_number) == 12:
            return True
        return False
