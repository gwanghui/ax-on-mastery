"""Agent Subscription Token Issuer Lambda.

OAuth 2.0 Client Credentials 유사 확장 grant type으로 JWT 액세스 토큰을 발급합니다.

요청(RFC 6749 §4 유사):
- 경로: POST /oauth/token
- 인증: API Gateway Cognito User Pool Authorizer (Authorization: Bearer <id_token>)
- 본문: application/x-www-form-urlencoded
    grant_type=agent_subscription&audience=<agentCardId>

발급 토큰:
- alg: ES256 (KMS asymmetric signing, ECC_NIST_P256)
- claims: iss, sub=Cognito user sub, aud=agentCardId, iat, exp(+900s),
          jti, subscription_id, scope="agent:invoke"

응답(RFC 6749 §5.1):
{
  "access_token": "<JWT>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "agent:invoke"
}

오류 응답은 RFC 6749 §5.2 error 코드를 사용합니다.
"""

import base64
import json
import os
import time
import uuid
from typing import Any, Dict, Tuple
from urllib.parse import parse_qs

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
from boto3.dynamodb.conditions import Key
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

logger = Logger()
tracer = Tracer()

# 환경변수
KMS_KEY_ID = os.environ["KMS_KEY_ID"]
KMS_KEY_KID = os.environ.get("KMS_KEY_KID", f"{KMS_KEY_ID}-v1")
SUBSCRIPTIONS_TABLE_NAME = os.environ["SUBSCRIPTIONS_TABLE_NAME"]
TOKEN_TTL_SECONDS = int(os.environ.get("TOKEN_TTL_SECONDS", "900"))
# Issuer URL은 override가 없으면 event.requestContext에서 재구성.
# override는 custom domain / multi-stage 시나리오용 선택 옵션.
ISSUER_OVERRIDE = os.environ.get("ISSUER", "")

# AWS 클라이언트/리소스
_kms = boto3.client("kms")
_dynamodb = boto3.resource("dynamodb")
_subs_table = _dynamodb.Table(SUBSCRIPTIONS_TABLE_NAME)


def _b64u(data: bytes) -> str:
    """RFC 7515 base64url 인코딩 (패딩 제거)."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _json_compact(obj: Dict[str, Any]) -> bytes:
    """JWT용 공백 없는 JSON 직렬화."""
    return json.dumps(obj, separators=(",", ":"), sort_keys=False).encode("utf-8")


def _error_response(status: int, error_code: str, description: str = "") -> Dict[str, Any]:
    """RFC 6749 §5.2 형식의 OAuth2 오류 응답."""
    body: Dict[str, Any] = {"error": error_code}
    if description:
        body["error_description"] = description
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "POST,OPTIONS",
        },
        "body": json.dumps(body),
    }


def _success_response(body: Dict[str, Any]) -> Dict[str, Any]:
    """RFC 6749 §5.1 형식의 OAuth2 성공 응답."""
    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "POST,OPTIONS",
        },
        "body": json.dumps(body),
    }


def _parse_form(event: Dict[str, Any]) -> Dict[str, str]:
    """form-encoded body 파싱. base64 인코딩 여부도 고려."""
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    parsed = parse_qs(raw, keep_blank_values=False)
    return {k: v[0] for k, v in parsed.items() if v}


def _extract_user_id(event: Dict[str, Any]) -> str:
    """API Gateway Cognito Authorizer에서 Cognito sub 추출."""
    try:
        claims = event["requestContext"]["authorizer"]["claims"]
    except (KeyError, TypeError):
        return ""
    return claims.get("sub") or ""


def _resolve_issuer(event: Dict[str, Any]) -> str:
    """event.requestContext에서 issuer URL을 재구성. ISSUER env override가 우선.

    API Gateway REST API는 requestContext에 domainName(=<id>.execute-api.<region>.amazonaws.com)
    과 stage를 넣어준다. 이를 조합해 "https://<domain>/<stage>/" 생성.
    → lib/agent-stack/agent-token-construct.ts와의 circular dependency 회피.
    """
    if ISSUER_OVERRIDE:
        return ISSUER_OVERRIDE if ISSUER_OVERRIDE.endswith("/") else ISSUER_OVERRIDE + "/"
    rc = event.get("requestContext", {}) or {}
    domain = rc.get("domainName", "")
    stage = rc.get("stage", "")
    if not domain or not stage:
        # 호출 경로가 올바르지 않은 경우 fallback (예: 직접 Lambda 호출 테스트)
        return "https://unknown-issuer/"
    return f"https://{domain}/{stage}/"


def _find_active_subscription(user_id: str, agent_card_id: str) -> Dict[str, Any]:
    """사용자의 해당 agent에 대한 ACTIVE 구독을 찾아 반환. 없으면 빈 dict."""
    resp = _subs_table.query(
        IndexName="byUserId",
        KeyConditionExpression=Key("userId").eq(user_id),
    )
    for item in resp.get("Items", []):
        if item.get("agentCardId") == agent_card_id and item.get("status") == "ACTIVE":
            return item
    return {}


def _kms_sign_es256(signing_input: bytes) -> bytes:
    """KMS로 ECDSA_SHA_256 서명 후 JOSE raw(R||S 64바이트)로 변환."""
    resp = _kms.sign(
        KeyId=KMS_KEY_ID,
        Message=signing_input,
        MessageType="RAW",
        SigningAlgorithm="ECDSA_SHA_256",
    )
    # KMS는 DER로 서명을 반환하므로 JOSE raw로 변환
    r, s = decode_dss_signature(resp["Signature"])
    return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def _build_jwt(user_id: str, agent_card_id: str, subscription_id: str, issuer: str) -> Tuple[str, str, int]:
    """JWT 생성. 반환값: (jwt_compact, jti, exp_epoch)."""
    now = int(time.time())
    exp = now + TOKEN_TTL_SECONDS
    jti = str(uuid.uuid4())

    header = {"alg": "ES256", "kid": KMS_KEY_KID, "typ": "JWT"}
    payload = {
        "iss": issuer,
        "sub": user_id,
        "aud": agent_card_id,
        "iat": now,
        "exp": exp,
        "jti": jti,
        "subscription_id": subscription_id,
        "scope": "agent:invoke",
    }

    signing_input = _b64u(_json_compact(header)).encode("ascii") + b"." + _b64u(_json_compact(payload)).encode("ascii")
    sig = _kms_sign_es256(signing_input)
    jwt = signing_input.decode("ascii") + "." + _b64u(sig)
    return jwt, jti, exp


def _record_issued_jti(subscription_id: str, jti: str, exp: int) -> None:
    """구독 레코드에 발급 jti를 누적 기록 (해지 cascade 용도)."""
    now_iso = (
        time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    )
    try:
        _subs_table.update_item(
            Key={"subscriptionId": subscription_id},
            UpdateExpression=(
                "SET lastTokenIssuedAt = :now, "
                "activeJtis = list_append(if_not_exists(activeJtis, :empty), :item)"
            ),
            ExpressionAttributeValues={
                ":now": now_iso,
                ":empty": [],
                ":item": [{"jti": jti, "exp": exp}],
            },
        )
    except Exception as e:  # noqa: BLE001
        # 발급 자체는 성공했으므로 기록 실패는 경고만 남김
        logger.warning(f"Failed to append jti to subscription {subscription_id}: {e}")


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], _context: LambdaContext) -> Dict[str, Any]:
    """토큰 발급 핸들러."""
    # 1) 폼 파싱
    form = _parse_form(event)
    grant_type = form.get("grant_type", "")
    audience = form.get("audience", "")

    if grant_type != "agent_subscription":
        return _error_response(400, "unsupported_grant_type", "grant_type must be 'agent_subscription'")
    if not audience:
        return _error_response(400, "invalid_request", "audience is required")

    # 2) 사용자 식별 (Cognito Authorizer가 이미 검증)
    user_id = _extract_user_id(event)
    if not user_id:
        return _error_response(401, "invalid_client", "unable to resolve user identity")

    # 3) ACTIVE 구독 확인
    sub = _find_active_subscription(user_id, audience)
    if not sub:
        logger.info({"event": "token_issue_denied", "user_id": user_id, "audience": audience})
        return _error_response(400, "invalid_grant", "no active subscription for this agent")

    subscription_id = sub.get("subscriptionId", "")

    # 4) Issuer URL 확정 (event context 또는 override)
    issuer = _resolve_issuer(event)

    # 5) JWT 생성
    try:
        jwt_compact, jti, exp = _build_jwt(user_id, audience, subscription_id, issuer)
    except Exception as e:  # noqa: BLE001
        logger.exception(f"Failed to sign JWT: {e}")
        return _error_response(500, "server_error", "failed to sign token")

    # 6) 해지 cascade용 jti 기록
    _record_issued_jti(subscription_id, jti, exp)

    # 7) 감사 로그 (토큰 본문은 절대 로깅하지 않음)
    logger.info({
        "event": "token_issued",
        "jti": jti,
        "user_id": user_id,
        "agent_card_id": audience,
        "subscription_id": subscription_id,
        "issuer": issuer,
        "exp": exp,
    })

    return _success_response({
        "access_token": jwt_compact,
        "token_type": "Bearer",
        "expires_in": TOKEN_TTL_SECONDS,
        "scope": "agent:invoke",
    })
