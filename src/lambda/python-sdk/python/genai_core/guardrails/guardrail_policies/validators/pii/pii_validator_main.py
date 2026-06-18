# Microsoft Presidio가 다양한 언어별 인식기를 사전 적재하는데, 기본 등록 언어로 지정할 필요가 없음 -> 경고 발생하며 아래는 이러한 불필요한 경고를 Suppress.
import warnings
import logging

warnings.filterwarnings("ignore", category=UserWarning, module="presidio-analyzer")
logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)

import json
from typing import Any, Callable, Dict, Optional, List, Tuple, Sequence, cast, Union

from guardrails.validator_base import (
    FailResult,
    PassResult,
    ErrorSpan,
    ValidationResult,
    Validator,
    register_validator,
)
from presidio_anonymizer import (
    AnonymizerEngine,
    RecognizerResult as AnonymizerRecognizerResult
)
from presidio_analyzer import (
    RecognizerRegistry,
    EntityRecognizer,
)
from .analyzer_engine import AnalyzerEngine
# NER (Named Entity Recognition) model from GLiNER, which is more modern and accurate and supports Korean language.
# from .gliner_recognizer import GLiNERRecognizer
from .constants import PRESIDIO_TO_GLINER, DEFAULT_THRESHOLDS
from .recognizers import (
    KoreaMobilePhoneRecognizer,
    KoreaRRNRecognizer,
    KoreaBankAccountRecognizer,
    KoreaCreditCardRecognizer,
    KoreaDriverLicenseRecognizer,
    KoreaAddressRecognizer,
    KoreaPassportRecognizer,
    KoreaHealthInsuranceRecognizer,
    KoreaForeignResidentRegistrationRecognizer,
)

from pydantic import BaseModel

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def get_entity_threshold(entity: str) -> float:
    if entity in DEFAULT_THRESHOLDS:
        return DEFAULT_THRESHOLDS[entity]
    if entity in PRESIDIO_TO_GLINER:
        return 0.5
    else:
        return 0.0

# Class to extract entities from input
# 입력으로부터 엔터티를 추출하기 위한 메타 클래스
class EntityInferenceInput(BaseModel):
    text: str
    entities: List[str]

# Class to represent each detected entity
# 감지된 각 엔터티를 나타내는 클래스
class EntityInferenceOutputResult(BaseModel):
    entity_type: str
    start: int
    end: int
    score: float

# 익명화된 텍스트를 포함하는 추론 출력 클래스
class EntityInferenceOutput(BaseModel):
    results: List[EntityInferenceOutputResult]
    anonymized_text: str

###
# Guardrails PII Validator
# Microsoft Presidio와 GLiNER (Global Linearization Network with Embedding Representations - Named Entity Recognition 모델)
# 모델을 (선택적) 사용하여 LLM이 생성한 텍스트에 개인식별정보(PII)가 포함되어 있지 않은지 검증합니다.
# (참고) 현재는 GLINER 모델은 런타임 실행 중 HuggingFace 허브에서 모델을 다운로드하여야 하므로 비활성화되어 있습니다.
# Micrisoft Presidio의 PII Recognizer 개발과 관련한 문서는 아래에서 찾을 수 있습니다.
#   - https://microsoft.github.io/presidio/analyzer/adding_recognizers/
###
@register_validator(name="guardrails/guardrails_pii", data_type="string")
class PII(Validator):
    # Languages
    SUPPORTED_LANGUAGES = ["en", "ko"]
    # 한국어 인식기 클래스들
    KOREAN_RECOGNIZER_CLASSES = [
        KoreaMobilePhoneRecognizer,
        KoreaRRNRecognizer,
        KoreaCreditCardRecognizer,
        KoreaBankAccountRecognizer,
        KoreaDriverLicenseRecognizer,
        KoreaAddressRecognizer,
        KoreaPassportRecognizer,
        KoreaHealthInsuranceRecognizer,
        KoreaForeignResidentRegistrationRecognizer,
    ]
    # GLiNER (Generalized Language INstance Entity Recognizer) 모델을 사용하여
    PII_ENTITIES_MAP = {
        # PII(Personally Identifiable Information)
        "pii": [
            "EMAIL_ADDRESS",
            "PHONE_NUMBER",
            "DOMAIN_NAME",
            "IP_ADDRESS",
            "DATE_TIME",
            "LOCATION",
            "PERSON",
            "URL",
            # Korean PII
            "KO_BIRTH_DATE",
            "KO_GENDER",
            "KO_ADDRESS",
            "KO_MOBILE_PHONE",
            "KO_COMPANY_NAME",
            "KO_SCHOOL_NAME",
            "KO_DEPARTMENT_NAME",
            "KO_MAJOR_NAME"
        ],
        # SPI(Sensitive Personal Information)
        "spi": [
            "CREDIT_CARD",
            "CRYPTO",               # Cryptocurrency wallet address
            "IBAN_CODE",            # International Bank Account Number
            "NRP",                  # National Residence Program Number
            "MEDICAL_LICENSE",
            "US_BANK_NUMBER",
            "US_DRIVER_LICENSE",
            "US_ITIN",              # US Individual Tax Number
            "US_PASSPORT",
            "US_SSN",               # US Social Security Number
            # Korean SPI
            "KO_RRN",                # 주민등록번호
            "KO_DRIVER_LICENSE",     # 운전면허번호
            "KO_PASSPORT",           # 여권번호
            "KO_FOREIGN_RESIDENT_REGISTRATION",   # 외국인등록번호
            "KO_HEALTH_INSURANCE",   # 건강보험번호
            "KO_BANK_ACCOUNT",       # 계좌번호
            "KO_CREDIT_CARD",        # 신용카드번호
            "KO_BIOMETRIC",          # 바이오정보
            "KO_MEDICAL_INFO",       # 의료/건강정보
            "KO_CRIMINAL_RECORD",    # 범죄경력정보
            "KO_RELIGION",           # 종교정보
            "KO_POLITICAL_VIEW",     # 정치적견해
            "KO_LABOR_UNION",        # 노동조합정보
            "KO_GENETIC_INFO",       # 유전정보
            "KO_MILITARY_INFO",      # 병역정보
            "KO_ACADEMIC_RECORD",    # 성적정보
            "KO_ADDRESS",            # 주소 (개인주소, 회사주소 등)
            "KO_PASSPORT",           # 여권번호
        ],
    }

    def __init__(
            self,
            entities: Union[str, List[str]],
            model_name: str = "urchade/gliner_small-v2.1",
            get_entity_threshold: Callable = get_entity_threshold,
            on_fail: Optional[Callable] = None,
            use_local: bool = True,
            validate_checksum: bool = False,
            **kwargs,
    ):
        """LLM이 생성한 텍스트에 개인식별정보(PII)가 포함되어 있지 않은지 검증합니다.

        이 검증기는 Presidio와 GLiNER를 사용하여 생성된 텍스트에서 PII를 탐지하고 익명화합니다.

        **주요 속성**

        | 속성                         | 설명                                |
        | ---------------------------- | ---------------------------------- |
        | `format` 속성의 이름         | `guardrails/guardrails_pii`        |
        | 지원되는 데이터 타입         | `string`                           |
        | 프로그래밍 방식 수정         | 익명화된 텍스트                     |

        Args:
            entities (List[str]): 탐지하고 익명화할 엔티티 유형들의 리스트.
            model_name (str, optional): 사용할 GLiNER 모델의 이름.
                기본값은 "urchade/gliner_small-v2.1".
            get_entity_threshold (Callable[[str], float], optional): 각 엔티티 유형의
                임계값을 가져오는 호출 가능한 객체. 기본값은 대부분의 엔티티에 대해
                0.5를 반환하는 함수.
            on_fail (Optional[Callable], optional): 검증이 실패했을 때 실행할
                호출 가능한 객체. 기본값은 None.
        """
        super().__init__(
            on_fail=on_fail,
            model_name=model_name,
            entities=entities,
            get_entity_threshold=get_entity_threshold,
            use_local=use_local,
            **kwargs,
        )

        if isinstance(entities, str):
            assert entities in self.PII_ENTITIES_MAP, f"잘못된 엔티티 유형: {entities}"
            self.entities = self.PII_ENTITIES_MAP[entities]
        else:
            self.entities = entities
        self.model_name = model_name
        self.get_entity_threshold = get_entity_threshold
        self.validate_checksum = validate_checksum

        if self.use_local:
            # self.gliner_recognizer = GLiNERRecognizer(
            #     supported_entities=self.entities,
            #     model_name=model_name,
            # ) if model_name is not None else None
            registry = RecognizerRegistry(supported_languages=self.SUPPORTED_LANGUAGES)
            # 인식기에 관한 내용: README.md 참조
            # 한국어 커스텀 인식기 추가
            korean_recognizers = [
                recognizer(supported_language=lang, validate_checksum=self.validate_checksum)
                for recognizer in self.KOREAN_RECOGNIZER_CLASSES
                for lang in self.SUPPORTED_LANGUAGES
            ]
            for recognizer in korean_recognizers:
                registry.add_recognizer(recognizer)
            registry.load_predefined_recognizers(languages=self.SUPPORTED_LANGUAGES)
            # GLiNER 인식기 추가 (모델 이름이 None이 아닌 경우에만 선택적)
            # if model_name is not None:
            #     registry.add_recognizer(self.gliner_recognizer)
            self.pii_analyzer = AnalyzerEngine(
                registry=registry,
                supported_languages=self.SUPPORTED_LANGUAGES,
            )
            self.pii_anonymizer = AnonymizerEngine()

    def _inference_local(self, model_input: EntityInferenceInput) -> EntityInferenceOutput:
        text = model_input.text
        entities = model_input.entities

        results = self.pii_analyzer.analyze(
            text=text,
            language="en",      # 기본 인식기도 지원하기 위하여 "en"로 설정
            entities=entities,
            deduplicate=False,
        )

        results = [
            r
            for r in results
            # Disabled for now due to GLiNER is quite large with no significant benefits.
            # if (
            #     r.entity_type in PRESIDIO_TO_GLINER
            #     and self.gliner_recognizer is not None
            #     and r.recognition_metadata[AnalyzerRecognizerResult.RECOGNIZER_NAME_KEY]
            #     == self.gliner_recognizer.name
            # )
            # # or (r.entity_type not in PRESIDIO_TO_GLINER and r.entity_type in entities)
            # or (r.entity_type in entities)
            if r.entity_type
        ]

        results = [
            r
            for r in results
            if r.score >= self.get_entity_threshold(r.entity_type)
        ]

        results = EntityRecognizer.remove_duplicates(results)

        anonymizer_results: Sequence[AnonymizerRecognizerResult] = [
            AnonymizerRecognizerResult(
                entity_type=r.entity_type, start=r.start, end=r.end, score=r.score
            )
            for r in results
        ]

        anonymized_text = self.pii_anonymizer.anonymize(text, anonymizer_results).text

        # covert to simpler pydantic schema which is json serializable and used in remote endpoint
        results = [
            EntityInferenceOutputResult(
                entity_type=r.entity_type, start=r.start, end=r.end, score=r.score
            )
            for r in results
        ]

        logger.info(f"엔터티 감지 결과: {results}, 익명화된 텍스트: {anonymized_text}")

        return EntityInferenceOutput(anonymized_text=anonymized_text, results=results)

    def _inference_remote(self, model_input: EntityInferenceInput) -> EntityInferenceOutput:
        request_body = {
            "text": model_input.text,
            "entities": model_input.entities,
        }
        response = self._hub_inference_request(json.dumps(request_body), self.validation_endpoint)  # type: ignore

        return EntityInferenceOutput.model_validate(response)

    def anonymize(self, text: str, entities: list[str]) -> Tuple[str, list[ErrorSpan]]:
        input_request = EntityInferenceInput(text=text, entities=entities)
        output = self._inference(input_request)

        output = cast(EntityInferenceOutput, output)
        error_spans = [
            ErrorSpan(start=r.start, end=r.end, reason=r.entity_type) for r in output.results
        ]

        return output.anonymized_text, error_spans

    # See:
    #   - https://www.guardrailsai.com/docs/hub/api_reference_markdown/validation_outcome
    #   - https://www.guardrailsai.com/docs/hub/concepts/validators
    def _validate(self, value: Any, metadata: Dict = {}) -> ValidationResult:
        try:
            entities = metadata.get("entities", self.entities)
            if entities is None:
                raise ValueError(
                    "`entities` must be set in order to use the `GlinerPII` validator."
                )

            anonymized_text, error_spans = self.anonymize(text=value, entities=entities)

            if len(error_spans) == 0:
                return PassResult()
            else:
                return FailResult(
                    error_message=f"The following text contains PII:\n{value}",
                    fix_value=anonymized_text,
                    error_spans=error_spans,
                )
        except Exception as e:
            # Print stack trace for debugging
            import traceback
            traceback.print_exc()
            raise e
