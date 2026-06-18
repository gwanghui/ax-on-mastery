"""
가드레일 카탈로그/런타임 GraphQL 리졸버.

가드레일 Lambda(`GUARDRAILS_FUNCTION_NAME`)를 invoke하여 정책/전략 목록 조회와
단일 정책 표적 검사(applyInternalGuardrailPolicy)를 수행합니다.
검증(validate) 트래픽과 동일한 람다를 재사용하지만, op-dispatch 이벤트로 분기되어
카탈로그 조회 시에는 초기화 비용 없이 메타데이터만 반환합니다.
"""
import json
import os

from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler.appsync import Router
from botocore.exceptions import BotoCoreError, ClientError

from genai_core.auth import UserPermissions
from genai_core.clients import get_lambda_client
from genai_core.types import CommonError

tracer = Tracer()
router = Router()
logger = Logger()
permissions = UserPermissions(router)

# 가드레일 Lambda 별칭(:Prod) 호출 — Provisioned Concurrency 사용
GUARDRAILS_FUNCTION_NAME = os.environ.get("GUARDRAILS_FUNCTION_NAME", "")
GUARDRAILS_FUNCTION_ALIAS = os.environ.get("GUARDRAILS_FUNCTION_ALIAS", "Prod")

# 텍스트 입력 크기 상한 — 우발적인 대용량 페이로드와 LLM judge 비용 폭주 방지.
# HallucinationPolicy는 검증 대상 텍스트가 RAG 응답이라 더 클 수 있어 별도 캡 적용.
_APPLY_TEXT_MAX_BYTES_DEFAULT = 32 * 1024
_APPLY_TEXT_MAX_BYTES_HALLUCINATION = 256 * 1024
# 컨텍스트는 RAG 검색 결과를 직접 받을 수 있으므로 항목별 256KB, 총합 1MB 까지 허용.
_APPLY_CONTEXT_ITEM_MAX_BYTES = 256 * 1024
_APPLY_CONTEXT_TOTAL_MAX_BYTES = 1024 * 1024
_APPLY_USER_MESSAGE_MAX_BYTES = 8 * 1024


def _invoke_guardrails(op: str, args: dict | None = None):
    """가드레일 Lambda를 invoke하여 op 실행 결과를 받아온다.

    카탈로그 op는 list를, apply op는 dict를 반환하므로 호출자 측에서 형태를 책임진다.
    """
    if not GUARDRAILS_FUNCTION_NAME:
        # 본 스택은 `internalGuardrails.enabled: false`로 배포되어 가드레일 Lambda가 존재하지 않습니다.
        # CommonError는 api-handler의 catch-all에 의해 그대로 클라이언트에 전달되므로 사유가 분명히 노출됩니다.
        logger.warning(
            "GUARDRAILS_FUNCTION_NAME 환경 변수가 비어 있습니다. "
            "스택 설정의 internalGuardrails.enabled가 false인 것으로 보입니다."
        )
        raise CommonError("Internal guardrails are not enabled in this deployment.")

    payload = {"op": op, "args": args or {}}

    try:
        response = get_lambda_client().invoke(
            FunctionName=f"{GUARDRAILS_FUNCTION_NAME}:{GUARDRAILS_FUNCTION_ALIAS}",
            InvocationType="RequestResponse",
            Payload=json.dumps(payload).encode("utf-8"),
        )
    except (BotoCoreError, ClientError) as e:
        logger.error(f"가드레일 Lambda invoke 실패: {e}")
        raise RuntimeError(f"Failed to invoke guardrails function: {e}") from e

    response_payload = json.loads(response["Payload"].read().decode("utf-8"))

    # op 핸들러는 성공 시 list/dict, 실패 시 {statusCode, body} 형태로 반환
    if isinstance(response_payload, dict) and response_payload.get("statusCode", 200) >= 400:
        error_body = response_payload.get("body", {})
        error_msg = error_body.get("error") if isinstance(error_body, dict) else str(error_body)
        logger.error(f"가드레일 Lambda 오류 응답: {error_msg}")
        raise RuntimeError(error_msg or "Guardrails function returned an error")

    return response_payload


@router.resolver(field_name="listInternalGuardrailPolicies")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE]
)
def list_internal_guardrail_policies():
    """본 애플리케이션의 자체(internal) 가드레일 정책 메타데이터 조회 — Bedrock-native Guardrails와 구분"""
    return _invoke_guardrails("list_internal_guardrail_policies")


@router.resolver(field_name="listInternalGuardrailStrategies")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE]
)
def list_internal_guardrail_strategies():
    """본 애플리케이션의 자체(internal) 가드레일 전략 메타데이터 조회 — Bedrock-native Guardrails와 구분"""
    return _invoke_guardrails("list_internal_guardrail_strategies")


@router.resolver(field_name="applyInternalGuardrailPolicy")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE]
)
def apply_internal_guardrail_policy(input: dict) -> dict:
    """단일 정책으로 텍스트를 표적 검사 — Bedrock의 standalone ApplyGuardrail과 유사한 용도."""
    policy_name = (input.get("policyName") or "").strip()
    text = input.get("text") or ""
    source = (input.get("source") or "").strip().lower()
    context = input.get("context")
    user_message = input.get("userMessage")

    if not policy_name:
        raise ValueError("policyName is required")
    if not text:
        raise ValueError("text is required")
    if source not in ("input", "output"):
        raise ValueError(f"source must be 'input' or 'output' (got: {source!r})")

    # 텍스트 캡: HallucinationPolicy는 RAG 응답이 클 수 있어 더 큰 한도 적용
    text_cap = (
        _APPLY_TEXT_MAX_BYTES_HALLUCINATION
        if policy_name == "HallucinationPolicy"
        else _APPLY_TEXT_MAX_BYTES_DEFAULT
    )
    text_bytes = len(text.encode("utf-8"))
    if text_bytes > text_cap:
        raise ValueError(
            f"text exceeds size limit ({text_bytes} > {text_cap} bytes for policy '{policy_name}')"
        )

    # 컨텍스트 캡: 항목별 256KB + 총 1MB
    if context is not None:
        if not isinstance(context, list):
            raise ValueError("context must be a list of strings")
        total = 0
        for i, item in enumerate(context):
            if not isinstance(item, str):
                raise ValueError(f"context[{i}] must be a string")
            item_bytes = len(item.encode("utf-8"))
            if item_bytes > _APPLY_CONTEXT_ITEM_MAX_BYTES:
                raise ValueError(
                    f"context[{i}] exceeds per-item size limit "
                    f"({item_bytes} > {_APPLY_CONTEXT_ITEM_MAX_BYTES} bytes)"
                )
            total += item_bytes
        if total > _APPLY_CONTEXT_TOTAL_MAX_BYTES:
            raise ValueError(
                f"context total size exceeds limit ({total} > {_APPLY_CONTEXT_TOTAL_MAX_BYTES} bytes)"
            )

    if user_message is not None:
        if not isinstance(user_message, str):
            raise ValueError("userMessage must be a string")
        um_bytes = len(user_message.encode("utf-8"))
        if um_bytes > _APPLY_USER_MESSAGE_MAX_BYTES:
            raise ValueError(
                f"userMessage exceeds size limit "
                f"({um_bytes} > {_APPLY_USER_MESSAGE_MAX_BYTES} bytes)"
            )

    args = {
        "policy_name": policy_name,
        "text": text,
        "source": source,
    }
    if context is not None:
        args["context"] = context
    if user_message is not None:
        args["user_message"] = user_message

    result = _invoke_guardrails("apply_internal_guardrail_policy", args)

    # apply op는 정상 시 dict 반환. 형태 sanity check.
    if not isinstance(result, dict):
        raise RuntimeError(f"Unexpected guardrails response shape: {type(result).__name__}")

    return {
        "passed": bool(result.get("passed", False)),
        "validatedOutput": result.get("validatedOutput") or text,
        "summaries": result.get("summaries") or [],
        "error": result.get("error"),
        "latencyMs": int(result.get("latencyMs", 0)),
    }
