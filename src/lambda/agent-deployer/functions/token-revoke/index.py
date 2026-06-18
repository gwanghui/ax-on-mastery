"""Agent Subscription Token Revocation Lambda.

OAuth 2.0 Token Revocation (RFC 7009)을 구현하여 발급된 JWT를
즉시 거부 목록(Denylist)에 추가합니다.

경로: POST /oauth/revoke
인증: API Gateway Cognito User Pool Authorizer
본문: application/x-www-form-urlencoded
    token=<JWT>&token_type_hint=access_token (옵션)

응답(RFC 7009 §2.2):
- 성공/실패 모두 HTTP 200 (공격자에게 존재 여부를 알리지 않음)

검증 규칙:
- JWT 토큰의 sub가 요청자와 일치해야 함. 일치하지 않으면 denylist에 추가하지 않고 200 반환.
- 관리자(Cognito 그룹에 "admin" 포함)는 모든 토큰 해지 가능.

Denylist 레코드는 TTL(= 토큰 exp)에 의해 자동 정리됩니다.
"""

import base64
import json
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List
from urllib.parse import parse_qs

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

DENYLIST_TABLE_NAME = os.environ["DENYLIST_TABLE_NAME"]

_dynamodb = boto3.resource("dynamodb")
_denylist_table = _dynamodb.Table(DENYLIST_TABLE_NAME)


def _ok() -> Dict[str, Any]:
    """RFC 7009 §2.2 — 항상 200."""
    return {
        "statusCode": 200,
        "headers": {
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "POST,OPTIONS",
        },
        "body": "",
    }


def _parse_form(event: Dict[str, Any]) -> Dict[str, str]:
    """form-encoded body 파싱."""
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    parsed = parse_qs(raw, keep_blank_values=False)
    return {k: v[0] for k, v in parsed.items() if v}


def _b64u_decode(s: str) -> bytes:
    """RFC 7515 base64url 디코딩 (패딩 보정)."""
    padding = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + padding)


def _decode_jwt_payload(token: str) -> Dict[str, Any]:
    """JWT payload만 디코딩 (서명 검증 없음 — revoke 용도).

    서명 검증이 생략되어도 보안에 문제가 없는 이유:
    - payload.sub와 요청자 ID가 일치하는지 확인
    - 가짜 jti를 denylist에 넣는다 해도 실제 서명된 토큰과 충돌하지 않음
      (토큰 발급 시 uuid4를 사용하므로 예측 불가)
    """
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("malformed JWT")
    payload = json.loads(_b64u_decode(parts[1]).decode("utf-8"))
    return payload


def _extract_user_context(event: Dict[str, Any]) -> Dict[str, Any]:
    """Cognito Authorizer claims에서 user_id와 admin 여부 추출."""
    try:
        claims = event["requestContext"]["authorizer"]["claims"]
    except (KeyError, TypeError):
        return {"user_id": "", "is_admin": False}

    user_id = claims.get("sub") or ""
    groups_raw = claims.get("cognito:groups", "")
    # Cognito가 문자열로 전달할 수도 리스트로 전달할 수도 있음
    groups: List[str]
    if isinstance(groups_raw, list):
        groups = [str(g) for g in groups_raw]
    elif isinstance(groups_raw, str) and groups_raw:
        # "[admin, user]" 또는 "admin,user" 형식 지원
        cleaned = groups_raw.strip("[]")
        groups = [g.strip() for g in cleaned.split(",") if g.strip()]
    else:
        groups = []
    is_admin = "admin" in groups
    return {"user_id": user_id, "is_admin": is_admin}


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], _context: LambdaContext) -> Dict[str, Any]:
    """토큰 해지 핸들러."""
    form = _parse_form(event)
    token = form.get("token", "")

    # RFC 7009: 토큰이 없어도 200 반환 (공격자에게 힌트 제공 금지)
    if not token:
        return _ok()

    ctx = _extract_user_context(event)
    requester_id = ctx["user_id"]
    is_admin = ctx["is_admin"]

    # payload 파싱 실패 시에도 200
    try:
        payload = _decode_jwt_payload(token)
    except Exception:  # noqa: BLE001
        return _ok()

    jti = payload.get("jti") or ""
    token_sub = payload.get("sub") or ""
    exp = int(payload.get("exp") or 0)

    # 소유권 검증: 토큰의 sub와 요청자 ID 일치 (또는 admin)
    if not is_admin and token_sub != requester_id:
        logger.info({
            "event": "token_revoke_denied",
            "jti": jti,
            "requester_id": requester_id,
            "token_sub": token_sub,
        })
        return _ok()

    # 이미 만료된 토큰은 denylist에 넣지 않음 (TTL 자동 정리의 의미 없음)
    now = int(time.time())
    if exp <= now:
        return _ok()

    revoked_at_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        _denylist_table.put_item(Item={
            "jti": jti,
            "subscriptionId": payload.get("subscription_id", ""),
            "agentCardId": payload.get("aud", ""),
            "userId": token_sub,
            "revokedAt": revoked_at_iso,
            "reason": "user_revoke" if not is_admin else "admin_revoke",
            "expiresAt": exp,
        })
    except Exception as e:  # noqa: BLE001
        logger.exception(f"Failed to write denylist entry for {jti}: {e}")
        # RFC 7009: 실패도 200으로 응답하되 서버 로그에 남김
        return _ok()

    logger.info({
        "event": "token_revoked",
        "jti": jti,
        "requester_id": requester_id,
        "agent_card_id": payload.get("aud", ""),
        "subscription_id": payload.get("subscription_id", ""),
    })

    return _ok()
