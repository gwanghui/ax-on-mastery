"""
표준 ValidationOutcome 모델 정의
Guardrails AI 의존성 없이 사용할 수 있는 표준 검증 결과 모델
"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import uuid
from guardrails_api_client.models.error_span import ErrorSpan

class ValidationSummary(BaseModel):
    """검증 요약 정보"""
    validator_name: str = Field(description="검증기 이름", alias="validatorName")
    validator_status: str = Field(description="검증 상태 (pass/fail)", alias="validatorStatus")
    property_path: str = Field(description="검증된 속성 경로", alias="propertyPath")
    failure_reason: Optional[str] = Field(default=None, description="실패 이유", alias="failureReason")
    # error_spans: Optional[Dict[str, Any]] = Field(default=None, description="오류 범위 정보", alias="errorSpans")
    error_spans: Optional[List[ErrorSpan]] = Field(default=None, description="오류 범위 정보", alias="errorSpans")

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환 (alias 사용)"""
        return self.model_dump(by_alias=True, exclude_none=True)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ValidationSummary':
        """딕셔너리에서 생성"""
        return cls.model_validate(data)

    @classmethod
    def create_fail_summary(
            cls,
            validator_name: str,
            failure_reason: str,
            property_path: str = "$",
            start_index: Optional[int] = None,
            end_index: Optional[int] = None
    ) -> 'ValidationSummary':
        """실패 상황에서 ValidationSummary 생성"""
        return cls(
            validator_name=validator_name,
            validator_status="fail",
            property_path=property_path,
            failure_reason=failure_reason,
            start_index=start_index,
            end_index=end_index
        )

    @classmethod
    def create_pass_summary(
            cls,
            validator_name: str,
            property_path: str = "$"
    ) -> 'ValidationSummary':
        """성공 상황에서 ValidationSummary 생성"""
        return cls(
            validator_name=validator_name,
            validator_status="pass",
            property_path=property_path
        )

class ValidationOutput(BaseModel):
    """Guard 실행 결과 (Guardrails API 호환)"""
    call_id: str = Field(description="호출 ID", alias="callId")
    raw_llm_output: Optional[str] = Field(default=None, description="원본 LLM 출력", alias="rawLlmOutput")
    validation_summaries: Optional[List[ValidationSummary]] = Field(default=None, description="검증 요약 목록", alias="validationSummaries")
    validated_output: Optional[str] = Field(default=None, description="검증된 출력", alias="validatedOutput")
    validation_passed: Optional[bool] = Field(default=None, description="검증 통과 여부", alias="validationPassed")
    error: Optional[str] = Field(default=None, description="오류 메시지")

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환 (alias 사용, Guardrails API 호환)"""
        result = self.model_dump(by_alias=True, exclude_none=True)

        # validation_summaries 처리
        if self.validation_summaries:
            result['validationSummaries'] = [
                summary.to_dict() for summary in self.validation_summaries
            ]

        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ValidationOutput':
        """딕셔너리에서 생성 (Guardrails API 호환)"""
        # validation_summaries 처리
        if 'validationSummaries' in data and data['validationSummaries']:
            data['validationSummaries'] = [
                ValidationSummary.from_dict(summary) if isinstance(summary, dict) else summary
                for summary in data['validationSummaries']
            ]

        return cls.model_validate(data)

    @classmethod
    def create_error_output(cls, text: str, error_message: str) -> 'ValidationOutput':
        """오류 상황에서 ValidationOutcome 생성"""
        return cls(
            callId=str(uuid.uuid4()),
            rawLlmOutput=text,
            validationPassed=False,
            error=error_message
        )

    @classmethod
    def create_success_output(
            cls,
            text: str,
            validated_text: Optional[str] = None,
            summaries: Optional[List[ValidationSummary]] = None
    ) -> 'ValidationOutput':
        """성공 상황에서 ValidationOutput 생성"""
        return cls(
            callId=str(uuid.uuid4()),
            rawLlmOutput=text,
            validatedOutput=validated_text,
            validationPassed=True,
            validationSummaries=summaries
        )
