"""
PIIPolicy 전용 테스트 코드.

PIIPolicy는 Presidio 기반 검증기를 로컬에서 실행하므로 외부 호출이 없습니다.
따라서 본 테스트는 모킹 없이 실제 검증기를 통한 PII 탐지 동작을 검증합니다.

(주의) 첫 실행 시 Presidio가 spaCy 영어 모델(en_core_web_lg, ~400MB)을 venv에 다운로드합니다.
"""
import asyncio
import os
import sys

import pytest

# 테스트 대상 모듈 import 경로 설정
sys.path.append(os.path.join(os.path.dirname(__file__), "../../../src/lambda/guardrails/functions"))
sys.path.append(os.path.join(os.path.dirname(__file__), "../../../src/lambda/python-sdk/python"))

from genai_core.guardrails.guardrail_policies.policies.pii_policy import PIIPolicy
from genai_core.guardrails.models.validation_output import ValidationOutput


class TestPIIPolicy:
    """PIIPolicy 전용 테스트 클래스 — 실제 Presidio 검증기를 사용합니다."""

    # Presidio 초기화 비용을 한 번만 지불하기 위하여 클래스 단위로 fixture를 캐싱합니다.
    @pytest.fixture(scope="class")
    def policy(self):
        """기본 설정 (mode='mask', 운영 yaml과 동일한 priority=1)으로 PIIPolicy를 생성합니다."""
        return PIIPolicy(priority=1)

    @pytest.fixture(scope="class")
    def policy_exception_mode(self):
        """mode='exception' 설정의 PIIPolicy 인스턴스입니다."""
        return PIIPolicy(priority=1, mode="exception")

    # ------------------------------------------------------------------
    # 초기화 / 메타데이터
    # ------------------------------------------------------------------
    def test_initialization_default_entities(self, policy):
        """기본 엔티티 목록과 mode가 올바르게 설정되었는지 확인합니다."""
        assert policy.get_priority() == 1
        assert policy.mode == "mask"
        # 기본 엔티티 목록은 운영 코드에서 정의한 7종이 그대로 들어 있어야 합니다.
        expected = {
            "US_SSN",
            "EMAIL_ADDRESS",
            "PHONE_NUMBER",
            "KO_MOBILE_PHONE",
            "KO_RRN",
            "KO_BANK_ACCOUNT",
            "KO_CREDIT_CARD",
        }
        assert set(policy.entities) == expected

    def test_initialization_custom_entities(self):
        """엔티티 목록을 명시적으로 지정한 경우 그대로 사용되는지 확인합니다."""
        custom = PIIPolicy(priority=1, entities=["KO_RRN"], mode="exception")
        assert custom.entities == ["KO_RRN"]
        assert custom.mode == "exception"

    def test_guards_only_for_output_source(self, policy):
        """PIIPolicy는 output에 대해서만 Guard를 설정합니다."""
        assert policy.guards["output"]["sync"] is not None
        assert policy.guards["output"]["async"] is not None
        assert policy.guards["input"]["sync"] is None
        assert policy.guards["input"]["async"] is None

    def test_metadata_matches_guard_structure(self):
        """카탈로그 메타데이터(_sources, _uses_llm_as_a_judge)가 실제 guard 구조와 일치해야 합니다."""
        # _sources는 실제 _setup_guard에서 설정한 source와 일치해야 합니다.
        assert PIIPolicy.get_sources() == ("output",)
        # PIIPolicy는 Presidio 로컬 검증을 사용하므로 LLM-as-a-Judge가 아닙니다.
        assert PIIPolicy.uses_llm_as_a_judge() is False
        info = PIIPolicy.get_policy_info(locale="ko")
        assert info["name"] == "PIIPolicy"
        assert info["display_name"]
        assert info["description"]
        # LLM-as-a-Judge를 사용하지 않으므로 judge_llm_name은 비어 있어야 합니다.
        assert info["judge_llm_name"] == ""

    # ------------------------------------------------------------------
    # mode='mask' — 실제 PII 탐지/마스킹 동작
    # ------------------------------------------------------------------
    def test_mask_korean_phone(self, policy):
        """한국 휴대폰 번호가 탐지되어 마스킹되는지 확인합니다."""
        result = policy.validate(text="저의 전화번호는 010-1234-5678입니다.", source="output")

        assert isinstance(result, ValidationOutput)
        # 마스킹 모드에서는 PII를 발견해도 fix가 적용되어 통과로 처리됩니다.
        assert result.validation_passed is True
        # 탐지 결과 토큰(<KO_MOBILE_PHONE>)이 결과 텍스트에 포함되어야 합니다.
        assert result.validated_output is not None
        assert "<KO_MOBILE_PHONE>" in result.validated_output
        assert "010-1234-5678" not in result.validated_output
        # 검증 요약에 PII 검증기의 fail 정보가 포함되어야 합니다.
        assert result.validation_summaries is not None
        assert any(s.validator_status == "fail" for s in result.validation_summaries)

    def test_mask_korean_rrn(self, policy):
        """주민등록번호가 탐지되어 마스킹되는지 확인합니다."""
        result = policy.validate(text="주민번호는 801101-1234567입니다.", source="output")

        assert result.validation_passed is True
        assert result.validated_output is not None
        assert "<KO_RRN>" in result.validated_output

    def test_clean_text_passes_unchanged(self, policy):
        """PII가 없는 텍스트는 변경 없이 통과되어야 합니다."""
        clean_text = "안녕하세요, 오늘은 좋은 하루입니다."
        result = policy.validate(text=clean_text, source="output")

        assert result.validation_passed is True
        # 변경이 없으면 validated_output은 None으로 반환됩니다 (Policy._convert_to_validation_output 참조).
        assert result.validated_output is None
        assert result.validation_summaries is None

    # ------------------------------------------------------------------
    # mode='exception' — 탐지 시 오류 결과 반환
    # ------------------------------------------------------------------
    def test_exception_mode_fails_on_pii(self, policy_exception_mode):
        """mode='exception' 설정에서 PII 탐지 시 검증이 실패 처리되어야 합니다."""
        result = policy_exception_mode.validate(text="주민번호는 801101-1234567입니다.", source="output")

        assert isinstance(result, ValidationOutput)
        assert result.validation_passed is False
        # 검증 실패 사유가 error 필드에 채워져야 합니다.
        assert result.error is not None
        assert "PII" in result.error or "PIIPolicy" in result.error

    # ------------------------------------------------------------------
    # source='input' — input Guard가 설정되지 않았으므로 fail-safe 통과
    # ------------------------------------------------------------------
    def test_input_source_falls_through_to_guard_warning(self, policy):
        """input source 호출은 Guard 미설정 분기로 빠지며 fail-safe 통과 처리됩니다."""
        text = "저의 전화번호는 010-1234-5678입니다."
        result = policy.validate(text=text, source="input")

        assert result.validation_passed is True
        assert "Guard가 초기화되지 않았습니다" in (result.error or "")
        # 원본 텍스트가 그대로 반환되어야 합니다 (마스킹 적용 안됨).
        assert result.validated_output == text

    # ------------------------------------------------------------------
    # async_validate — sync 경로와 동일한 결과를 반환해야 합니다
    # ------------------------------------------------------------------
    def test_async_validate_masks_pii(self, policy):
        """async_validate도 동일하게 PII를 탐지/마스킹합니다."""
        result = asyncio.run(
            policy.async_validate(text="저의 전화번호는 010-1234-5678입니다.", source="output")
        )

        assert isinstance(result, ValidationOutput)
        assert result.validation_passed is True
        assert "<KO_MOBILE_PHONE>" in (result.validated_output or "")
