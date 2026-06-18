"""
Policy based guardrail strategy.

(2025-08-18) KSH: 이 가드레일 전략은 Ahead-of-time, Predefined, Built-in 가드레일 정책에 따라 가드레일을 구현한다.
- 가드레일 정책 구현 위치: ../guardrail_policies/guardrail_builtin_policies.py
"""
import time
import asyncio
import logging
from typing import List, Union, Literal
import uuid
from .base import GuardrailStrategy
from genai_core.guardrails.guardrail_policies import Policy
from genai_core.guardrails.models.validation_output import ValidationOutput

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class BuiltinGuardrailStrategy(GuardrailStrategy):
    """
    Implements a guardrail strategy that combines multiple builtin policies to validate input text.
    """
    def __init__(self, policies: List[Policy]):
        self.policies = policies

    @classmethod
    def get_strategy_name(cls) -> str:
        """Get the name of the strategy."""
        return "builtin"

    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        """Get the display name of the strategy based on locale."""
        return "빌트인 가드레일" if locale == "ko" else "Built-in Guardrail"

    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        """Get the description of the strategy based on locale."""
        return (
            "여러 빌트인 정책을 조합하여 입력 텍스트 혹은 응답을 검증합니다." if locale == "ko"
            else "Combines multiple built-in policies to validate input or response text."
        )

    @classmethod
    def get_priority(cls) -> int:
        """Get the display priority of the strategy (lower number = higher priority, 1-based)."""
        return 1

    def _process_policy_result(self, policy_result, policy_index: int, all_summaries: List,
                              overall_passed: bool, validated_text: str, original_text: str, errors: List,
                              is_async: bool = True) -> tuple:
        """단일 정책 결과를 처리하고 통합 상태를 업데이트"""
        if isinstance(policy_result, Exception):
            if is_async:
                logger.warning(f"정책 {self.policies[policy_index].get_policy_name()} 실행 실패, 통과로 간주: {str(policy_result)}")
                return overall_passed, validated_text
            else:
                # 동기 버전에서는 예외를 실패로 처리
                overall_passed = False
                errors.append(f"가드레일 정책 검증 실패: {str(policy_result)}")
                return overall_passed, validated_text

        if not policy_result.validation_passed:
            overall_passed = False

        if policy_result.validation_summaries:
            all_summaries.extend(policy_result.validation_summaries)

        if policy_result.validated_output and validated_text == original_text:
            validated_text = policy_result.validated_output

        if policy_result.error:
            errors.append(policy_result.error)

        return overall_passed, validated_text

    def _create_validation_output(self, text: str, all_summaries: List, validated_text: str,
                                 overall_passed: bool, errors: List) -> ValidationOutput:
        """ValidationOutput 객체를 생성"""
        return ValidationOutput(
            callId=str(uuid.uuid4()),
            rawLlmOutput=text,
            validationSummaries=all_summaries if all_summaries else None,
            validatedOutput=validated_text if validated_text != text else None,
            validationPassed=overall_passed,
            error="; ".join(errors) if errors else None
        )

    def _collect_policy_results(self, policy_results: List, text: str) -> tuple:
        """정책 결과들을 수집하고 분석하여 통합 결과를 반환"""
        all_summaries = []
        errors = []
        blocked_policies = []  # (priority, policy, policy_result) 튜플들
        modified_outputs = []  # validated_output이 있는 결과들

        for i, policy_result in enumerate(policy_results):
            policy = self.policies[i]

            # 예외 처리 - 통과로 간주
            if isinstance(policy_result, Exception):
                logger.warning(f"정책 {policy.get_policy_name()} 실행 실패, 통과로 간주: {str(policy_result)}")
                continue

            # 요약 정보 수집
            if hasattr(policy_result, 'validation_summaries') and policy_result.validation_summaries:
                all_summaries.extend(policy_result.validation_summaries)

            # 에러 정보 수집
            if hasattr(policy_result, 'error') and policy_result.error:
                errors.append(policy_result.error)

            # 블록된 정책 수집 (validation_passed가 False이거나 None)
            if not getattr(policy_result, 'validation_passed', True):
                priority = policy.get_priority()
                blocked_policies.append((priority, policy, policy_result))

            # validated_output이 있는 결과 수집
            validated_output = getattr(policy_result, 'validated_output', None)
            if validated_output and validated_output != text:
                modified_outputs.append(validated_output)

        return all_summaries, errors, blocked_policies, modified_outputs

    def _determine_final_result(self, text: str, blocked_policies: List, modified_outputs: List) -> tuple:
        """블록된 정책과 수정된 출력을 기반으로 최종 결과를 결정"""
        if blocked_policies:
            # 블록된 정책이 있는 경우: 가장 높은 우선순위(낮은 숫자) 정책의 결과 사용
            blocked_policies.sort(key=lambda x: x[0])  # priority로 정렬
            highest_priority_policy = blocked_policies[0]
            _, policy, policy_result = highest_priority_policy

            validated_text = getattr(policy_result, 'validated_output', None) or text
            overall_passed = False

            logger.info(f"정책 '{policy.get_policy_name()}' (우선순위: {policy.get_priority()})에 의해 블록됨")
        else:
            # 블록된 정책이 없는 경우: 수정된 출력이 있으면 사용
            validated_text = modified_outputs[0] if modified_outputs else text
            overall_passed = True

        return validated_text, overall_passed

    def _execute_policies_sync(self, text: str, context: Union[str, List[str]], source: str, **kwargs) -> List:
        """동기적으로 모든 정책을 실행하고 결과 반환"""
        policy_results = []

        for policy in self.policies:
            try:
                result = policy.validate(text, context=context, source=source, **kwargs)
                policy_results.append(result)
            except Exception as e:
                policy_results.append(e)

        return policy_results

    def validate(self, text: str, *, context: Union[str, List[str]] = None, source: Literal['input', 'output'] = 'output', **kwargs) -> ValidationOutput:
        """모든 정책을 실행하고 통합된 ValidationOutput 반환"""
        try:
            # 정책들을 동기적으로 실행
            policy_results = self._execute_policies_sync(text, context, source, **kwargs)

            # 결과 수집 및 분석
            all_summaries, errors, blocked_policies, modified_outputs = self._collect_policy_results(policy_results, text)

            # 최종 결과 결정
            validated_text, overall_passed = self._determine_final_result(text, blocked_policies, modified_outputs)

            return self._create_validation_output(text, all_summaries, validated_text, overall_passed, errors)

        except Exception as e:
            return ValidationOutput(
                callId=str(uuid.uuid4()),
                rawLlmOutput=text,
                validationSummaries=[],
                validatedOutput=text,
                validationPassed=False,
                error=f"동기 검증 실행 중 오류 발생: {str(e)}"
            )

    async def _execute_policies_async(self, text: str, context: Union[str, List[str]], source: str, **kwargs) -> List:
        """비동기적으로 모든 정책을 병렬 실행하고 결과 반환"""
        async_tasks = [
            policy.async_validate(text, context=context, source=source, **kwargs)
            for policy in self.policies
        ]

        return await asyncio.gather(*async_tasks, return_exceptions=True)

    async def async_validate(self, text: str, *, context: Union[str, List[str]] = None, source: Literal['input', 'output'] = 'output', **kwargs) -> ValidationOutput:
        """모든 정책을 병렬로 실행하고 통합된 ValidationOutput 반환"""
        try:
            start_time = time.time()
            # 정책들을 비동기적으로 병렬 실행
            policy_results = await self._execute_policies_async(text, context, source, **kwargs)
            execution_time = time.time() - start_time
            logger.info(f"비동기 정책 실행 완료: {len(self.policies)}개 정책, 실행시간: {execution_time:.3f}초")

            # 결과 수집 및 분석
            all_summaries, errors, blocked_policies, modified_outputs = self._collect_policy_results(policy_results, text)

            # 최종 결과 결정
            validated_text, overall_passed = self._determine_final_result(text, blocked_policies, modified_outputs)

            return self._create_validation_output(text, all_summaries, validated_text, overall_passed, errors)

        except Exception as e:
            return ValidationOutput(
                callId=str(uuid.uuid4()),
                rawLlmOutput=text,
                validationSummaries=[],
                validatedOutput=text,
                validationPassed=False,
                error=f"비동기 검증 실행 중 오류 발생: {str(e)}"
            )
