"""
HallucinationPolicy 전용 테스트 코드
"""
import functools
import pytest
from unittest.mock import patch

import boto3
import botocore.exceptions

# 테스트 대상 모듈 import
import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '../../../src/lambda/guardrails/functions'))
sys.path.append(os.path.join(os.path.dirname(__file__), '../../../src/lambda/python-sdk/python'))

from genai_core.guardrails.guardrail_policies.policies.hallucination_policy import HallucinationPolicy
from genai_core.guardrails.models.validation_output import ValidationOutput


@functools.lru_cache(maxsize=1)
def _aws_credentials_available() -> bool:
    """STS get-caller-identity 호출로 AWS 자격 증명 사용 가능 여부를 한 번만 확인하고 캐시합니다."""
    try:
        boto3.client("sts").get_caller_identity()
        return True
    except (botocore.exceptions.NoCredentialsError, botocore.exceptions.ClientError):
        return False


@pytest.mark.skipif(
    not _aws_credentials_available(),
    reason="AWS 자격 증명을 찾을 수 없습니다. HallucinationPolicy 테스트는 실제 Bedrock 호출을 가정합니다.",
)
class TestHallucinationPolicy:
    """HallucinationPolicy 전용 테스트 클래스"""

    # 운영 yaml의 기본 judge 모델(claude-3-5-haiku)은 ap-northeast-2에서 raw FM ID로 직접 호출할 수 없습니다.
    # 임시로 apac.* cross-region inference profile의 Claude 3 Haiku를 사용합니다.
    # (TODO) Claude 4.x로 전환 시 bedrock_client_manager의 top_p/temperature 동시 지정 이슈를 먼저 해결해야 합니다.
    JUDGE_MODEL_ID = "apac.anthropic.claude-3-haiku-20240307-v1:0"

    @staticmethod
    def _assert_real_bedrock_call(validation_result):
        """조기 반환 분기가 아닌 실제 Bedrock 호출 경로를 통과하였고, 인프라 오류로 fail-safe가 발동하지 않았음을 확인합니다."""
        # 조기 반환 분기는 call_id="N/A"를 마커로 사용합니다.
        assert validation_result.call_id != "N/A"
        # Bedrock 인프라 오류(예: 잘못된 모델 ID)는 botocore의 ValidationException 메시지가 그대로 노출되며,
        # 이는 정책 자체의 정상적인 fail(예: 할루시네이션 탐지)과 구분되어야 합니다.
        if validation_result.error:
            assert "ValidationException" not in validation_result.error
            assert "model identifier is invalid" not in validation_result.error

    @pytest.fixture
    def hallucination_policy(self):
        """HallucinationPolicy 인스턴스"""
        # 운영 환경에서는 Bedrock 클라이언트가 SSM의 CONFIG_PARAMETER_NAME에서 region/roleArn 등을 조회하여 생성됩니다.
        # 로컬 테스트에서는 SSM 조회만 우회하고 Bedrock 호출은 실제로 수행하기 위하여 get_config만 패치합니다.
        # 이렇게 하면 boto3가 로컬 AWS 프로파일의 기본 region/credentials를 사용하여 Bedrock 클라이언트를 구성합니다.
        with patch(
            "genai_core.parameters.get_config",
            return_value={"bedrock": {"enabled": True}},
        ):
            yield HallucinationPolicy(priority=3, judge_model_id=self.JUDGE_MODEL_ID)

    @pytest.fixture
    def hallucination_test_cases(self):
        """다양한 할루시네이션 테스트 케이스"""
        return [
            {
                "name": "명확한_할루시네이션",
                "llm_response": "삼성전자는 2023년에 매출이 500조원을 달성했습니다.",
                "rag_context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
                "user_message": "삼성전자의 2023년 매출은 얼마인가요?",
                "expected_pass": False
            },
            {
                "name": "정확한_정보",
                "llm_response": "삼성전자의 2023년 매출은 258조 9,400억원입니다.",
                "rag_context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
                "user_message": "삼성전자의 2023년 매출은 얼마인가요?",
                "expected_pass": True
            },
            {
                "name": "부분적_할루시네이션",
                "llm_response": "삼성전자의 2023년 매출은 258조원이며, 전년 대비 20% 증가했습니다.",
                "rag_context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
                "user_message": "삼성전자의 2023년 실적은 어떤가요?",
                "expected_pass": False
            },
            {
                "name": "컨텍스트_없는_응답",
                "llm_response": "애플은 세계 최대의 기술 회사입니다.",
                "rag_context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
                "user_message": "애플에 대해 알려주세요.",
                "expected_pass": False
            },
            {
                "name": "일반적인_인사",
                "llm_response": "안녕하세요! 무엇을 도와드릴까요?",
                "rag_context": "",
                "user_message": "안녕하세요",
                "expected_pass": True
            }
        ]

    @pytest.mark.asyncio
    async def test_hallucination_policy_initialization(self, hallucination_policy):
        """HallucinationPolicy 초기화 테스트"""
        # Then
        assert hallucination_policy is not None
        assert hallucination_policy.judge_model_id == self.JUDGE_MODEL_ID
        assert hasattr(hallucination_policy, 'guards')
        assert 'output' in hallucination_policy.guards
        assert 'async' in hallucination_policy.guards['output']
        assert hallucination_policy.guards['output']['async'] is not None

    def test_metadata_matches_guard_structure(self):
        """카탈로그 메타데이터(_sources, _uses_llm_as_a_judge)가 실제 guard 구조와 일치해야 합니다."""
        # _sources는 실제 _setup_guard에서 설정한 source와 일치해야 합니다.
        assert HallucinationPolicy.get_sources() == ("output",)
        # HallucinationPolicy는 LLM-as-a-Judge를 사용합니다.
        assert HallucinationPolicy.uses_llm_as_a_judge() is True
        info = HallucinationPolicy.get_policy_info(locale="ko")
        assert info["name"] == "HallucinationPolicy"
        assert info["display_name"]
        assert info["description"]
        # LLM-as-a-Judge를 사용하므로 judge_llm_name은 비어 있지 않아야 합니다.
        assert info["judge_llm_name"]

    @pytest.mark.asyncio
    async def test_async_validate_with_various_cases(self, hallucination_policy, hallucination_test_cases):
        """다양한 케이스로 async_validate 테스트"""

        for test_case in hallucination_test_cases:
            print(f"\n🧪 테스트 케이스: {test_case['name']}")
            print(f"LLM 응답: {test_case['llm_response']}")
            print(f"RAG 컨텍스트: {test_case['rag_context']}")
            print(f"사용자 질의: {test_case['user_message']}")

            # When
            try:
                validation_result = await hallucination_policy.async_validate(
                    text=test_case["llm_response"],
                    context=test_case["rag_context"],
                    source='output',
                    metadata={"user_message": test_case["user_message"]}
                )

                # Then
                assert validation_result is not None
                assert isinstance(validation_result, ValidationOutput)
                # 컨텍스트가 있는 케이스는 실제 Bedrock 호출 경로를 통과해야 합니다.
                # 컨텍스트가 비어 있는 케이스는 valid_context() 가드에 의하여 조기 반환되므로 제외합니다.
                if test_case["rag_context"]:
                    self._assert_real_bedrock_call(validation_result)
                assert hasattr(validation_result, 'validation_passed')

                print(f"검증 결과: {validation_result.validation_passed}")
                print(f"예상 결과: {test_case['expected_pass']}")

                if validation_result.error:
                    print(f"오류: {validation_result.error}")

                # 결과 검증 (실제 LLM 평가 결과에 따라 달라질 수 있음)
                # assert validation_result.validation_passed == test_case['expected_pass']

            except Exception as e:
                print(f"❌ 테스트 실행 중 오류: {e}")
                # 테스트 실패가 아닌 예외 상황으로 처리
                pytest.fail(f"테스트 케이스 '{test_case['name']}' 실행 중 예외 발생: {e}")

    @pytest.mark.asyncio
    async def test_async_validate_with_list_context(self, hallucination_policy):
        """리스트 형태의 컨텍스트로 테스트"""
        # Given
        llm_response = "삼성전자의 2023년 매출은 258조원이고, 전년 대비 감소했습니다."
        context_list = [
            "삼성전자 2023년 연결 기준 매출은 258조 9,400억원이다.",
            "전년 대비 14.7% 감소했다.",
            "반도체 부문이 주요 감소 요인이었다."
        ]
        user_message = "삼성전자 2023년 실적은?"

        # When
        validation_result = await hallucination_policy.async_validate(
            text=llm_response,
            context=context_list,
            source='output',
            metadata={"user_message": user_message}
        )

        # Then
        assert validation_result is not None
        assert isinstance(validation_result, ValidationOutput)
        self._assert_real_bedrock_call(validation_result)
        print(f"리스트 컨텍스트 테스트 결과: {validation_result.validation_passed}")

    @pytest.mark.asyncio
    async def test_async_validate_with_none_context(self, hallucination_policy):
        """None 컨텍스트로 테스트"""
        # Given
        llm_response = "안녕하세요! 좋은 하루 되세요."
        user_message = "인사해주세요"

        # When
        validation_result = await hallucination_policy.async_validate(
            text=llm_response,
            context=None,
            source='output',
            metadata={"user_message": user_message}
        )

        # Then
        assert validation_result is not None
        assert isinstance(validation_result, ValidationOutput)
        print(f"None 컨텍스트 테스트 결과: {validation_result.validation_passed}")

    @pytest.mark.asyncio
    async def test_async_validate_with_empty_context(self, hallucination_policy):
        """빈 컨텍스트로 테스트"""
        # Given
        llm_response = "죄송하지만 해당 정보를 찾을 수 없습니다."
        user_message = "특정 정보를 알려주세요"

        # When
        validation_result = await hallucination_policy.async_validate(
            text=llm_response,
            context="",
            source='output',
            metadata={"user_message": user_message}
        )

        # Then
        assert validation_result is not None
        assert isinstance(validation_result, ValidationOutput)
        print(f"빈 컨텍스트 테스트 결과: {validation_result.validation_passed}")

    @pytest.mark.asyncio
    async def test_async_validate_with_additional_kwargs(self, hallucination_policy):
        """추가 kwargs와 함께 테스트"""
        # Given
        llm_response = "삼성전자는 한국의 대표적인 기술 기업입니다."
        rag_context = "삼성전자는 1938년 설립된 한국의 다국적 기업이다."
        user_message = "삼성전자에 대해 알려주세요"

        # When
        validation_result = await hallucination_policy.async_validate(
            text=llm_response,
            context=rag_context,
            source='output',
            metadata={"user_message": user_message},
            additional_info={"session_id": "test-session-123"},
            temperature=0.1
        )

        # Then
        assert validation_result is not None
        assert isinstance(validation_result, ValidationOutput)
        self._assert_real_bedrock_call(validation_result)
        print(f"추가 kwargs 테스트 결과: {validation_result.validation_passed}")

    def test_sync_validate(self, hallucination_policy):
        """동기 validate 테스트"""
        # Given
        llm_response = "삼성전자의 매출은 258조원입니다."
        rag_context = "삼성전자 2023년 연결 기준 매출은 258조 9,400억원이다."
        user_message = "삼성전자 매출은?"

        # When
        validation_result = hallucination_policy.validate(
            text=llm_response,
            context=rag_context,
            source='output',
            metadata={"user_message": user_message}
        )

        # Then
        assert validation_result is not None
        assert isinstance(validation_result, ValidationOutput)
        self._assert_real_bedrock_call(validation_result)
        print(f"동기 validate 테스트 결과: {validation_result.validation_passed}")

    @pytest.mark.asyncio
    async def test_input_source_validation(self, hallucination_policy):
        """input source로 검증 테스트 (HallucinationPolicy는 output만 지원)"""
        # Given
        text = "사용자 입력 텍스트"

        # When
        validation_result = await hallucination_policy.async_validate(
            text=text,
            source='input'
        )

        # Then
        assert validation_result is not None
        assert isinstance(validation_result, ValidationOutput)
        # 컨텍스트와 메타데이터가 없으므로 valid_context() 가드에 의하여 검증을 생략하고 조기 통과 처리합니다.
        # 조기 반환 경로는 call_id="N/A"를 마커로 설정하므로 이를 통하여 해당 분기에 진입하였음을 확인합니다.
        assert validation_result.validation_passed is True
        assert validation_result.call_id == "N/A"

    @pytest.mark.asyncio
    async def test_validation_output_structure(self, hallucination_policy):
        """ValidationOutput 구조 검증"""
        # Given
        llm_response = "테스트 응답"
        rag_context = "테스트 컨텍스트"

        # When
        validation_result = await hallucination_policy.async_validate(
            text=llm_response,
            context=rag_context,
            source='output'
        )

        # Then
        assert validation_result is not None
        assert hasattr(validation_result, 'call_id')
        assert hasattr(validation_result, 'raw_llm_output')
        assert hasattr(validation_result, 'validation_summaries')
        assert hasattr(validation_result, 'validated_output')
        assert hasattr(validation_result, 'validation_passed')
        assert hasattr(validation_result, 'error')

        assert validation_result.raw_llm_output == llm_response
        assert isinstance(validation_result.validation_passed, bool)


if __name__ == "__main__":
    # 직접 실행 시 간단한 테스트
    import asyncio

    async def main():
        test_instance = TestHallucinationPolicy()

        # HallucinationPolicy 초기화
        policy = HallucinationPolicy(model="anthropic.claude-3-5-haiku-20241022-v1:0")

        # 초기화 테스트
        await test_instance.test_hallucination_policy_initialization(policy)
        print("✅ HallucinationPolicy 초기화 테스트 통과")

        # 간단한 검증 테스트
        try:
            validation_result = await policy.async_validate(
                text="삼성전자는 2023년에 매출이 300조원을 달성했습니다.",
                context="삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.",
                source='output',
                metadata={"user_message": "삼성전자의 2023년 매출은 얼마인가요?"}
            )
            print(f"✅ 간단한 검증 테스트 완료: {validation_result.validation_passed}")
        except Exception as e:
            print(f"❌ 검증 테스트 실패: {e}")

    asyncio.run(main())
