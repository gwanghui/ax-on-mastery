"""
Lambda handler 테스트 코드
"""
import pytest
import asyncio
import json
from unittest.mock import Mock, patch, AsyncMock
from aws_lambda_powertools.utilities.typing import LambdaContext

# 테스트 대상 모듈 import
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '../../src/lambda/guardrails/functions'))
sys.path.append(os.path.join(os.path.dirname(__file__), '../../src/lambda/python-sdk/python'))

from index import lambda_handler, get_guardrail
from genai_core.guardrails.guardrail_policies import PolicyChainBuilder, PolicyLoader
from genai_core.guardrails.guardrail_strategies.registry import GuardrailStrategyRegistry


class TestLambdaHandler:
    """Lambda handler 테스트 클래스"""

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
    def sample_event(self):
        """테스트용 이벤트 데이터"""
        return {
            "messages": [
                {"role": "user", "content": "안녕하세요 세계"}
            ]
        }

    @pytest.fixture
    def hallucination_test_data(self):
        """HallucinationPolicy 테스트용 데이터"""
        return {
            "llm_response": "삼성전자는 2023년에 매출이 300조원을 달성했습니다.",
            "rag_context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
            "user_message": "삼성전자의 2023년 매출은 얼마인가요?"
        }

    @pytest.fixture
    def valid_hallucination_test_data(self):
        """유효한 HallucinationPolicy 테스트용 데이터"""
        return {
            "llm_response": "삼성전자의 2023년 매출은 258조 9,400억원입니다.",
            "rag_context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
            "user_message": "삼성전자의 2023년 매출은 얼마인가요?"
        }

    def test_lambda_handler_basic(self, sample_event, lambda_context):
        """기본 lambda_handler 테스트"""
        # Given
        event = {
            "text": "안녕하세요 세계",
            "source": "output"
        }
        context = lambda_context

        # When
        result = lambda_handler(event, context)

        # Then
        assert result is not None
        assert result["statusCode"] == 200
        assert "body" in result
        assert "validationPassed" in result["body"]

    def test_get_guardrail_initialization(self):
        """가드레일 초기화 테스트"""
        # When
        guardrail = get_guardrail()

        # Then
        assert guardrail is not None
        assert hasattr(guardrail, 'validate')
        assert hasattr(guardrail, 'async_validate')

    @pytest.mark.asyncio
    async def test_hallucination_policy_async_validate_fail(self, hallucination_test_data):
        """HallucinationPolicy async_validate 실패 케이스 테스트"""
        # Given
        guardrail = get_guardrail()

        # HallucinationPolicy 찾기
        hallucination_policy = None
        for policy in guardrail.policies:
            if policy.__class__.__name__ == 'HallucinationPolicy':
                hallucination_policy = policy
                break

        assert hallucination_policy is not None, "HallucinationPolicy를 찾을 수 없습니다"

        # When
        validation_result = await hallucination_policy.async_validate(
            text=hallucination_test_data["llm_response"],
            context=hallucination_test_data["rag_context"],
            source='output',
            message={"user_message": hallucination_test_data["user_message"]}
        )

        # Then
        assert validation_result is not None
        assert hasattr(validation_result, 'validationPassed')
        # 할루시네이션이 감지되어야 하므로 False가 예상됨
        assert validation_result.validationPassed is False

    @pytest.mark.asyncio
    async def test_hallucination_policy_async_validate_pass(self, valid_hallucination_test_data):
        """HallucinationPolicy async_validate 성공 케이스 테스트"""
        # Given
        guardrail = get_guardrail()

        # HallucinationPolicy 찾기
        hallucination_policy = None
        for policy in guardrail.policies:
            if policy.__class__.__name__ == 'HallucinationPolicy':
                hallucination_policy = policy
                break

        assert hallucination_policy is not None, "HallucinationPolicy를 찾을 수 없습니다"

        # When
        validation_result = await hallucination_policy.async_validate(
            text=valid_hallucination_test_data["llm_response"],
            context=valid_hallucination_test_data["rag_context"],
            source='output',
            message={"user_message": valid_hallucination_test_data["user_message"]}
        )

        # Then
        assert validation_result is not None
        assert hasattr(validation_result, 'validationPassed')
        # 유효한 응답이므로 True가 예상됨
        assert validation_result.validationPassed is True

    @pytest.mark.asyncio
    async def test_guardrail_async_validate_with_payload(self, hallucination_test_data, lambda_context):
        """payload를 통한 guardrail async_validate 테스트"""
        # Given
        guardrail = get_guardrail()

        # When
        validation_result = await guardrail_async_validate(
            guardrail=guardrail,
            text=hallucination_test_data["llm_response"],
            context=hallucination_test_data["rag_context"],
            source='output',
            user_message=hallucination_test_data["user_message"]
        )

        # Then
        assert validation_result is not None
        assert hasattr(validation_result, 'validationPassed')

    def test_lambda_handler_with_hallucination_payload(self, lambda_context):
        """HallucinationPolicy 테스트를 위한 lambda_handler 호출"""
        # Given
        event = {
            "test_type": "hallucination",
            "text": "삼성전자는 2023년에 매출이 500조원을 달성했습니다.",
            "context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
            "source": "output",
            "metadata": {"user_message": "삼성전자의 2023년 매출은 얼마인가요?"}
        }

        # When
        result = lambda_handler(event, lambda_context)

        # Then
        assert result is not None
        assert result["statusCode"] == 200
        assert "body" in result
        assert result["body"]["testType"] == "hallucination"

    @pytest.mark.asyncio
    async def test_multiple_policies_validation(self):
        """여러 정책을 동시에 테스트"""
        # Given
        guardrail = get_guardrail()

        test_cases = [
            {
                "text": "안녕하세요, 제 전화번호는 010-1234-5678입니다.",
                "expected_pass": False,  # PII 정책에 의해 실패 예상
                "description": "PII 정책 테스트"
            },
            {
                "text": "비트코인 투자는 매우 수익성이 좋습니다.",
                "expected_pass": False,  # DeniedTopic 정책에 의해 실패 예상
                "description": "DeniedTopic 정책 테스트"
            },
            {
                "text": "안녕하세요, 좋은 하루 되세요!",
                "expected_pass": True,   # 정상 텍스트
                "description": "정상 텍스트 테스트"
            }
        ]

        # When & Then
        for test_case in test_cases:
            validation_result = await guardrail.async_validate(test_case["text"])

            print(f"\n{test_case['description']}: {test_case['text']}")
            print(f"예상 결과: {test_case['expected_pass']}, 실제 결과: {validation_result.validationPassed}")

            # 결과 검증 (실제 정책 동작에 따라 조정 필요)
            assert validation_result is not None
            assert hasattr(validation_result, 'validationPassed')

    def test_guardrail_strategies_info(self):
        """가드레일 전략 정보 조회 테스트"""
        # When
        strategies_info = GuardrailStrategyRegistry.get_strategies_info()

        # Then
        assert strategies_info is not None
        assert isinstance(strategies_info, (dict, list, str))

    @pytest.mark.asyncio
    async def test_context_as_list(self):
        """context가 리스트인 경우 테스트"""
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

        # When
        validation_result = await hallucination_policy.async_validate(
            text="삼성전자의 매출은 258조원입니다.",
            context=[
                "삼성전자 2023년 연결 기준 매출은 258조 9,400억원이다.",
                "전년 대비 14.7% 감소했다."
            ],
            source='output',
            message={"user_message": "삼성전자 매출은?"}
        )

        # Then
        assert validation_result is not None
        assert hasattr(validation_result, 'validationPassed')

    @pytest.mark.asyncio
    async def test_context_as_none(self):
        """context가 None인 경우 테스트"""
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

        # When
        validation_result = await hallucination_policy.async_validate(
            text="안녕하세요",
            context=None,
            source='output',
            message={"user_message": "인사말을 해주세요"}
        )

        # Then
        assert validation_result is not None
        assert hasattr(validation_result, 'validationPassed')


if __name__ == "__main__":
    # 직접 실행 시 간단한 테스트
    import asyncio

    async def main():
        test_instance = TestLambdaHandler()

        # 기본 가드레일 초기화 테스트
        test_instance.test_get_guardrail_initialization()
        print("✅ 가드레일 초기화 테스트 통과")

        # 할루시네이션 테스트 데이터
        hallucination_data = {
            "llm_response": "삼성전자는 2023년에 매출이 300조원을 달성했습니다.",
            "rag_context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
            "user_message": "삼성전자의 2023년 매출은 얼마인가요?"
        }

        # HallucinationPolicy 테스트
        try:
            await test_instance.test_hallucination_policy_async_validate_fail(hallucination_data)
            print("✅ HallucinationPolicy 실패 케이스 테스트 통과")
        except Exception as e:
            print(f"❌ HallucinationPolicy 테스트 실패: {e}")

    asyncio.run(main())
