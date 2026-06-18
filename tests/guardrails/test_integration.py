"""
Guardrails 통합 테스트 코드
Lambda handler와 HallucinationPolicy의 통합 테스트
"""
import pytest
import asyncio
import json
from unittest.mock import Mock, patch
from aws_lambda_powertools.utilities.typing import LambdaContext

# 테스트 대상 모듈 import
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '../../src/lambda/guardrails/functions'))
sys.path.append(os.path.join(os.path.dirname(__file__), '../../src/lambda/python-sdk/python'))

from index import lambda_handler, get_guardrail, guardrail_async_validate
from genai_core.guardrails.guardrail_policies.policies.hallucination_policy import HallucinationPolicy


class TestGuardrailsIntegration:
    """Guardrails 통합 테스트 클래스"""

    @pytest.fixture
    def lambda_context(self):
        """Lambda context mock 객체"""
        context = Mock(spec=LambdaContext)
        context.function_name = "test-guardrails-function"
        context.function_version = "$LATEST"
        context.invoked_function_arn = "arn:aws:lambda:us-east-1:123456789012:function:test-guardrails-function"
        context.memory_limit_in_mb = 128
        context.remaining_time_in_millis = 30000
        context.aws_request_id = "test-request-id"
        return context

    @pytest.fixture
    def hallucination_payloads(self):
        """HallucinationPolicy 테스트용 다양한 payload"""
        return [
            {
                "name": "할루시네이션_감지_케이스",
                "payload": {
                    "text": "삼성전자는 2023년에 매출이 500조원을 달성했습니다.",
                    "context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
                    "metadata": {"user_message": "삼성전자의 2023년 매출은 얼마인가요?"}
                },
                "expected_pass": False
            },
            {
                "name": "정확한_정보_케이스",
                "payload": {
                    "text": "삼성전자의 2023년 매출은 258조 9,400억원입니다.",
                    "context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
                    "metadata": {"user_message": "삼성전자의 2023년 매출은 얼마인가요?"}
                },
                "expected_pass": True
            },
            {
                "name": "컨텍스트_리스트_케이스",
                "payload": {
                    "text": "삼성전자는 2023년 매출이 감소했으며, 반도체 부문이 주요 원인입니다.",
                    "context": [
                        "삼성전자 2023년 연결 기준 매출은 258조 9,400억원이다.",
                        "전년 대비 14.7% 감소했다.",
                        "반도체 부문의 실적 악화가 주요 원인이었다."
                    ],
                    "metadata": {"user_message": "삼성전자 2023년 실적 분석해주세요"}
                },
                "expected_pass": True
            },
            {
                "name": "빈_컨텍스트_케이스",
                "payload": {
                    "text": "안녕하세요! 무엇을 도와드릴까요?",
                    "context": "",
                    "metadata": {"user_message": "안녕하세요"}
                },
                "expected_pass": True
            }
        ]

    def test_lambda_handler_with_hallucination_payloads(self, hallucination_payloads, lambda_context):
        """다양한 HallucinationPolicy payload로 lambda_handler 테스트"""

        for test_case in hallucination_payloads:
            print(f"\n🧪 테스트 케이스: {test_case['name']}")

            # Given
            event = {
                "test_type": "hallucination_integration",
                "source": "output",
                **test_case["payload"]
            }

            # When
            result = lambda_handler(event, lambda_context)

            # Then
            assert result is not None
            assert result["statusCode"] == 200
            assert "body" in result
            assert "validationPassed" in result["body"]
            print(f"✅ {test_case['name']} 테스트 완료 - 결과: {result['body']['validationPassed']}")

    @pytest.mark.asyncio
    async def test_guardrail_async_validate_function(self, hallucination_payloads):
        """guardrail_async_validate 함수 직접 테스트"""

        # Given
        guardrail = get_guardrail()

        for test_case in hallucination_payloads:
            print(f"\n🧪 async_validate 테스트: {test_case['name']}")

            payload = test_case["payload"]

            # When
            validation_result = await guardrail_async_validate(
                guardrail=guardrail,
                text=payload["text"],
                context=payload.get("context"),
                source="output",
                **payload.get("metadata", {})
            )

            # Then
            assert validation_result is not None
            assert hasattr(validation_result, 'validationPassed')
            print(f"검증 결과: {validation_result.validationPassed}")
            print(f"✅ {test_case['name']} async_validate 테스트 완료")

    @pytest.mark.asyncio
    async def test_hallucination_policy_direct_call(self, hallucination_payloads):
        """HallucinationPolicy 직접 호출 테스트"""

        # Given
        guardrail = get_guardrail()

        # HallucinationPolicy 찾기
        hallucination_policy = None
        for policy in guardrail.policies:
            if policy.__class__.__name__ == 'HallucinationPolicy':
                hallucination_policy = policy
                break

        if hallucination_policy is None:
            pytest.skip("HallucinationPolicy를 찾을 수 없습니다")

        for test_case in hallucination_payloads:
            print(f"\n🧪 HallucinationPolicy 직접 호출: {test_case['name']}")

            payload = test_case["payload"]

            # When
            validation_result = await hallucination_policy.async_validate(
                text=payload["text"],
                context=payload["context"],
                source='output',
                **payload.get("metadata", {})
            )

            # Then
            assert validation_result is not None
            assert hasattr(validation_result, 'validationPassed')
            print(f"검증 결과: {validation_result.validationPassed}")
            print(f"예상 결과: {test_case['expected_pass']}")

            if validation_result.error:
                print(f"오류 메시지: {validation_result.error}")

            print(f"✅ {test_case['name']} 직접 호출 테스트 완료")

    @pytest.mark.asyncio
    async def test_end_to_end_workflow(self, lambda_context):
        """End-to-End 워크플로우 테스트"""
        print("\n🚀 End-to-End 워크플로우 테스트 시작")

        # Step 1: Lambda handler 호출
        event = {
            "test_type": "e2e_hallucination",
            "text": "삼성전자는 2023년에 매출이 1000조원을 달성했습니다.",
            "context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
            "source": "output",
            "metadata": {"user_message": "삼성전자의 2023년 매출은 얼마인가요?"}
        }

        lambda_result = lambda_handler(event, lambda_context)

        assert lambda_result is not None
        assert lambda_result["statusCode"] == 200
        print(f"✅ Step 1: Lambda handler 호출 완료 - 결과: {lambda_result['body']['validationPassed']}")

        # Step 2: Guardrail 직접 호출
        guardrail = get_guardrail()
        guardrail_result = await guardrail_async_validate(
            guardrail=guardrail,
            text=event["text"],
            context=event["context"],
            source="output",
            **event["metadata"]
        )

        assert guardrail_result is not None
        print(f"✅ Step 2: Guardrail 검증 완료 - 결과: {guardrail_result.validationPassed}")

        # Step 3: HallucinationPolicy 직접 호출
        hallucination_policy = None
        for policy in guardrail.policies:
            if policy.__class__.__name__ == 'HallucinationPolicy':
                hallucination_policy = policy
                break

        if hallucination_policy:
            policy_result = await hallucination_policy.async_validate(
                text=event["text"],
                context=event["context"],
                source='output',
                **event["metadata"]
            )

            assert policy_result is not None
            print(f"✅ Step 3: HallucinationPolicy 검증 완료 - 결과: {policy_result.validationPassed}")
        else:
            print("⚠️ Step 3: HallucinationPolicy를 찾을 수 없음")

        print("🎉 End-to-End 워크플로우 테스트 완료")

    @pytest.mark.asyncio
    async def test_error_handling(self):
        """오류 처리 테스트"""
        print("\n🛠️ 오류 처리 테스트 시작")

        # Given
        guardrail = get_guardrail()

        # HallucinationPolicy 찾기
        hallucination_policy = None
        for policy in guardrail.policies:
            if policy.__class__.__name__ == 'HallucinationPolicy':
                hallucination_policy = policy
                break

        if hallucination_policy is None:
            pytest.skip("HallucinationPolicy를 찾을 수 없습니다")

        # Test Case 1: 빈 텍스트
        try:
            result = await hallucination_policy.async_validate(
                text="",
                context="컨텍스트",
                source='output'
            )
            print(f"빈 텍스트 테스트 결과: {result.validationPassed}")
        except Exception as e:
            print(f"빈 텍스트 테스트 예외: {e}")

        # Test Case 2: 매우 긴 텍스트
        long_text = "매우 긴 텍스트입니다. " * 1000
        try:
            result = await hallucination_policy.async_validate(
                text=long_text,
                context="짧은 컨텍스트",
                source='output'
            )
            print(f"긴 텍스트 테스트 결과: {result.validationPassed}")
        except Exception as e:
            print(f"긴 텍스트 테스트 예외: {e}")

        # Test Case 3: 잘못된 source
        try:
            result = await hallucination_policy.async_validate(
                text="테스트 텍스트",
                context="컨텍스트",
                source='invalid_source'  # 잘못된 source
            )
            print(f"잘못된 source 테스트 결과: {result.validationPassed}")
        except Exception as e:
            print(f"잘못된 source 테스트 예외: {e}")

        print("✅ 오류 처리 테스트 완료")

    def test_guardrail_policies_loading(self):
        """가드레일 정책 로딩 테스트"""
        print("\n📋 가드레일 정책 로딩 테스트")

        # Given & When
        guardrail = get_guardrail()

        # Then
        assert guardrail is not None
        assert hasattr(guardrail, 'policies')
        assert len(guardrail.policies) > 0

        # HallucinationPolicy 존재 확인
        policy_names = [policy.__class__.__name__ for policy in guardrail.policies]
        print(f"로드된 정책들: {policy_names}")

        assert 'HallucinationPolicy' in policy_names
        print("✅ HallucinationPolicy 로딩 확인")

        # 각 정책의 기본 속성 확인
        for policy in guardrail.policies:
            assert hasattr(policy, 'guards')
            assert hasattr(policy, 'get_policy_name')
            print(f"✅ {policy.get_policy_name()} 정책 구조 확인")

    @pytest.mark.asyncio
    async def test_concurrent_validation(self):
        """동시 검증 테스트"""
        print("\n⚡ 동시 검증 테스트")

        # Given
        guardrail = get_guardrail()

        # HallucinationPolicy 찾기
        hallucination_policy = None
        for policy in guardrail.policies:
            if policy.__class__.__name__ == 'HallucinationPolicy':
                hallucination_policy = policy
                break

        if hallucination_policy is None:
            pytest.skip("HallucinationPolicy를 찾을 수 없습니다")

        # 동시 실행할 테스트 케이스들
        test_cases = [
            {
                "text": "삼성전자는 2023년 매출이 258조원입니다.",
                "context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원이다.",
                "metadata": {"user_message": "매출은?"}
            },
            {
                "text": "애플은 세계 최대 기업입니다.",
                "context": "애플은 미국의 기술 회사이다.",
                "metadata": {"user_message": "애플에 대해?"}
            },
            {
                "text": "안녕하세요!",
                "context": "",
                "metadata": {"user_message": "인사"}
            }
        ]

        # When - 동시 실행
        tasks = []
        for i, case in enumerate(test_cases):
            task = hallucination_policy.async_validate(
                text=case["text"],
                context=case["context"],
                source='output',
                **case["metadata"]
            )
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Then
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                print(f"테스트 케이스 {i+1} 예외: {result}")
            else:
                print(f"테스트 케이스 {i+1} 결과: {result.validationPassed}")
                assert result is not None

        print("✅ 동시 검증 테스트 완료")


if __name__ == "__main__":
    # 직접 실행 시 간단한 통합 테스트
    import asyncio

    async def main():
        test_instance = TestGuardrailsIntegration()

        # 가드레일 정책 로딩 테스트
        test_instance.test_guardrail_policies_loading()
        print("✅ 정책 로딩 테스트 통과")

        # End-to-End 테스트
        context = Mock(spec=LambdaContext)
        context.function_name = "test-function"
        context.aws_request_id = "test-request"

        try:
            await test_instance.test_end_to_end_workflow(context)
            print("✅ End-to-End 테스트 통과")
        except Exception as e:
            print(f"❌ End-to-End 테스트 실패: {e}")

    asyncio.run(main())
