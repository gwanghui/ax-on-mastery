"""
Base Policy class for guardrails.
"""
import logging
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple, Union, Literal, Dict, Any
import uuid
from guardrails import Guard, AsyncGuard
from genai_core.guardrails.models.validation_output import ValidationOutput
from genai_core.guardrails.models.validation_output import ValidationSummary
from guardrails.classes.validation.validator_reference import ValidatorReference
from genai_core.guardrails.utils.decorators import async_timer

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class Policy(ABC):
    # 정책 메타데이터 — 각 서브클래스에서 오버라이드하여 카탈로그/UI 노출에 사용
    # 가드레일 인스턴스 생성 없이 classmethod로 조회할 수 있도록 클래스 속성으로 정의
    _display_name_ko: str = ""
    _display_name_en: str = ""
    _description_ko: str = ""
    _description_en: str = ""
    _short_description_ko: str = ""
    _short_description_en: str = ""
    # 검증 대상 소스 ('input', 'output')
    _sources: Tuple[str, ...] = ()
    # LLM-as-a-Judge 사용 여부 및 메타데이터
    _uses_llm_as_a_judge: bool = False
    _judge_llm_name: str = ""
    _judge_prompt: str = ""
    _additional_info: str = ""

    def __init__(self, priority: int, **kwargs):
        # 정책 우선순위 설정
        # (중요) 다수의 정책에 의하여 검증이 실패할 경우 우선 순위가 높은 정책의 검증 결과를 최종 결과로 반환
        self._priority = priority

        for key, value in kwargs.items():
            setattr(self, key, value)

        # Input/Output별 Guard 객체들을 Dictionary로 구성
        self.guards: Dict[str, Dict[str, Optional[Union[Guard, AsyncGuard]]]] = {
            "input": {
                "sync": None,
                "async": None
            },
            "output": {
                "sync": None,
                "async": None
            }
        }

        # Guard 설정을 위한 추상 메서드 호출 -> 각 서브클래스에서 구현하여 필요한 Guard 초기화
        self._setup_guard()

        # Guard 설정 후 로그 출력
        logger.debug(f"[{self.get_policy_name()}] Guard 설정 완료: {self.guards}")

    @abstractmethod
    def _setup_guard(self):
        """Guard 설정을 위한 추상 메서드"""
        pass

    def _setup_guards_for_sources(self, sources: List[str], validator):
        """지정된 소스들에 대해 sync/async Guard 설정"""
        for source in sources:
            self.guards[source]["sync"] = Guard().use(validator)
            self.guards[source]["async"] = AsyncGuard().use(validator)

    def _setup_guards_for_all_sources(self, validator):
        """모든 소스(input, output)에 대해 Guard 설정"""
        self._setup_guards_for_sources(["input", "output"], validator)


    def get_policy_name(self) -> str:
        """정책 이름 반환"""
        # Return class name as policy name
        return self.__class__.__name__

    def get_priority(self) -> int:
        """정책 우선순위 반환 (낮은 숫자 = 높은 우선순위, 1부터 시작)"""
        return self._priority

    # ------------------------------------------------------------------
    # 메타데이터 조회 메서드 — 카탈로그 API/UI 노출용 (classmethod로 인스턴스 없이 조회 가능)
    # ------------------------------------------------------------------
    @classmethod
    def get_policy_class_name(cls) -> str:
        """정책 클래스 이름 반환 (인스턴스 없이 조회)"""
        return cls.__name__

    @classmethod
    def get_policy_display_name(cls, locale: str = "ko") -> str:
        """표시용 이름 반환 — 오버라이드 시 한국어/영어 라벨 제공"""
        if locale == "ko" and cls._display_name_ko:
            return cls._display_name_ko
        if cls._display_name_en:
            return cls._display_name_en
        return cls.__name__

    @classmethod
    def get_policy_description(cls, locale: str = "ko") -> str:
        """전체 설명 반환"""
        if locale == "ko" and cls._description_ko:
            return cls._description_ko
        if cls._description_en:
            return cls._description_en
        return (cls.__doc__ or "").strip()

    @classmethod
    def get_policy_short_description(cls, locale: str = "ko") -> str:
        """짧은 설명 반환"""
        if locale == "ko" and cls._short_description_ko:
            return cls._short_description_ko
        if cls._short_description_en:
            return cls._short_description_en
        return cls.get_policy_display_name(locale)

    @classmethod
    def get_sources(cls) -> Tuple[str, ...]:
        """검증 대상 소스 반환 ('input', 'output')"""
        return cls._sources

    @classmethod
    def uses_llm_as_a_judge(cls) -> bool:
        """LLM-as-a-Judge 사용 여부"""
        return cls._uses_llm_as_a_judge

    @classmethod
    def get_judge_llm_name(cls) -> str:
        """Judge LLM 모델 이름 반환 (사용하지 않으면 빈 문자열)"""
        return cls._judge_llm_name

    @classmethod
    def get_judge_prompt(cls) -> str:
        """Judge LLM 프롬프트 반환 (사용하지 않으면 빈 문자열)"""
        return cls._judge_prompt

    @classmethod
    def get_additional_info(cls) -> str:
        """추가 메타데이터 반환"""
        return cls._additional_info

    @classmethod
    def get_policy_info(cls, locale: str = "ko") -> Dict[str, Any]:
        """카탈로그용 정책 정보 dict 반환"""
        return {
            "name": cls.get_policy_class_name(),
            "display_name": cls.get_policy_display_name(locale),
            "description": cls.get_policy_description(locale),
            "short_description": cls.get_policy_short_description(locale),
            "sources": list(cls.get_sources()),
            "uses_llm_as_a_judge": cls.uses_llm_as_a_judge(),
            "judge_llm_name": cls.get_judge_llm_name(),
            "judge_prompt": cls.get_judge_prompt(),
            "additional_info": cls.get_additional_info(),
        }

    def validate(self, text: str, *, context: Union[str, List[str]] = None, source: Literal['input', 'output'] = 'output', **kwargs) -> ValidationOutput:
        """텍스트를 검증하고 ValidationOutcome 반환"""
        # source에 따라 적절한 guard 선택
        guard = self.guards[source]["sync"]
        logger.info(f"[{self.get_policy_name()}] {source} 동기 검증 시작...")

        if guard is None:
            return ValidationOutput(
                callId=str(uuid.uuid4()),
                rawLlmOutput=text,
                validationSummaries=[],
                validatedOutput=text,
                validationPassed=True,     # Fail-safe: 검증 통과로 간주
                error=f"[{self.get_policy_name()}]: (경고) 소스 [{source.lower()}]에 대해 Guard가 초기화되지 않았습니다. 정책이 해당 소스를 검증할 필요가 없다면 이 메시지는 무시하여도 됩니다."
            )

        # Sync 가드에 할당된 Validator 로그 출력.
        if logger.isEnabledFor(logging.DEBUG):
            validators: List[ValidatorReference] = guard.validators
            logger.debug(f"[{self.get_policy_name()}] {source} SyncGuard 할당된 Validators: {[v.id for v in validators]}")

        try:
            # Guard를 사용하여 검증 실행
            if kwargs is None:
                kwargs = {}

            # "Validator"로 파라미터를 전달하기 위하여 metadata 업데이트
            # 기존 metadata 가져오기
            metadata = kwargs.pop('metadata', {})

            # context 처리
            context_value = context
            if isinstance(context, list):
                context_value = ','.join(context)  # 리스트인 경우 문자열로 변환
            elif context is None:
                context_value = ''  # None인 경우 빈 문자열로 처리

            # metadata 업데이트
            metadata.update({
                "context": str(context_value),
                "source": str(source)
            })

            # kwargs에 metadata 재설정
            kwargs['metadata'] = metadata

            # Guard를 사용하여 검증 실행
            result = guard.validate(text, **kwargs)
            logger.info(f"[{self.get_policy_name()}] {source} 검증 결과: {result}")
            # ValidationOutput으로 변환
            return self._convert_to_validation_output(text, result)
        except Exception as e:
            return ValidationOutput(
                callId=str(uuid.uuid4()),
                rawLlmOutput=text,
                validationSummaries=[],
                validatedOutput=str(e),
                validationPassed=False,
                error=f"[{self.get_policy_name()}]: 검증 대상 데이터={text}, 컨텍스트={context}, 소스={source.lower()}, kwargs={kwargs} 검증 (Sync) 중 오류 발생: {str(e)}"
            )

    @async_timer
    async def async_validate(self, text: str, *, context: Union[str, List[str]] = None, source: Literal['input', 'output'] = 'output', **kwargs) -> ValidationOutput:
        """비동기 텍스트 검증"""
        # source에 따라 적절한 async guard 선택
        async_guard = self.guards[source]["async"]
        logger.info(f"[{self.get_policy_name()}] {source} 비동기 검증 시작...")

        if async_guard is None:
            return ValidationOutput(
                callId=str(uuid.uuid4()),
                rawLlmOutput=text,
                validationSummaries=[],
                validatedOutput=text,
                validationPassed=True,
                error=f"[{self.get_policy_name()}]: (경고) 소스 [{source.lower()}]에 대해 AsyncGuard가 초기화되지 않았습니다. 정책이 해당 소스를 검증할 필요가 없다면 이 메시지는 무시하여도 됩니다.",
            )

        # Async 가드에 할당된 Validator 로그 출력.
        if logger.isEnabledFor(logging.DEBUG):
            validators: List[ValidatorReference] = async_guard.validators
            logger.debug(f"[{self.get_policy_name()}] {source} AsyncGuard에 할당된 Validators: {[v.id for v in validators]}")

        try:
            if kwargs is None:
                kwargs = {}

            metadata = kwargs.pop('metadata', {})

            context_value = context
            if isinstance(context, list):
                context_value = '\n\n'.join(context)
            elif context is None:
                context_value = ''

            metadata.update({
                "context": str(context_value),
                "source": str(source)
            })

            kwargs['metadata'] = metadata

            # AsyncGuard를 사용하여 비동기 검증 실행
            result = await async_guard.validate(text, **kwargs)
            logger.info(f"[{self.get_policy_name()}] {source} 비동기 검증 결과: {result}")

            return self._convert_to_validation_output(text, result)
        except Exception as e:
            return ValidationOutput(
                callId=str(uuid.uuid4()),
                rawLlmOutput=text,
                validationSummaries=[],
                validatedOutput=str(e),
                validationPassed=False,
                error=f"[{self.get_policy_name()}]: 검증 대상 데이터={text}, 컨텍스트={context}, 소스={source.lower()}, kwargs={kwargs} 검증 (Async) 중 오류 발생: {str(e)}"
            )

    def _convert_to_validation_output(self, original_text: str, guard_result: Any) -> ValidationOutput:
        """Guard 결과를 ValidationOutcome으로 변환"""
        call_id = str(uuid.uuid4())

        # Guard 결과에서 정보 추출
        validation_passed = guard_result.validation_passed if hasattr(guard_result, 'validation_passed') else True
        validated_output = guard_result.validated_output if hasattr(guard_result, 'validated_output') else original_text

        # ValidationSummary 생성
        summaries = []
        if hasattr(guard_result, 'validation_summaries') and guard_result.validation_summaries:
            for summary in guard_result.validation_summaries:
                summaries.append(
                    ValidationSummary(
                        validatorName=summary.validator_name,
                        validatorStatus=summary.validator_status,
                        propertyPath=summary.property_path,
                        failureReason=summary.failure_reason,
                        errorSpans=summary.error_spans
                    )
                )

        return ValidationOutput(
            callId=call_id,
            rawLlmOutput=original_text,
            validationSummaries=summaries if summaries else None,
            validatedOutput=validated_output if validated_output != original_text else None,
            validationPassed=validation_passed,
            error=None
        )
