"""Test External Agent Lambda — AX-ON-MASTERY JWT 구독 토큰 시스템 E2E 검증용 시뮬레이터.

목적:
- Agent Marketplace 외부 agent 제공자(User A)의 역할을 모방.
- 구독자(User B)가 ax-on-mastery에서 발급받은 JWT를 Bearer 토큰으로 제시하면
  JWKS를 통해 로컬 서명 검증 후 echo 응답.
- 실제 production 외부 agent 개발자를 위한 reference 구현.

설계 참고:
- docs/agent/subscription-token.md (JWT 검증 Python 예제)
- .kiro/plans/lib-agent-stack-reactive-wadler.md Phase 1.5

보안 모델 (중요 — production agent는 이와 다를 수 있음):
- 서명 검증: JWKS → ES256 강제
- iss 검증: 하드코딩된 EXPECTED_ISSUER와 일치 확인
- aud 검증: Lambda는 수행하지 않음 (verify_aud=False). 대신 응답 body에
  claims.aud를 echo하여 호출자(pytest/클라이언트)가 agentCardId와의 일치를
  end-to-end로 검증하도록 함. production agent는 반드시 aud를 강제해야 함.

엔드포인트 (Lambda Function URL proxy event):
- GET  /health  → 200 {"status":"ok","issuer":...}
  (api-handler의 _check_agent_health가 5초 내 GET 200을 받아야 ACTIVE 처리)
- POST 그 외   → Bearer JWT 검증 후 echo

토큰 본문은 절대 로깅하지 않음 (RFC 8725 BCP).
"""

import json
import logging
import os
from typing import Any, Dict

import jwt  # PyJWT[crypto]==2.9.0 (functions/.../requirements.txt로 번들)

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# 모듈 레벨 상수 — cold-start 시 한 번만 초기화
EXPECTED_ISSUER = os.environ["EXPECTED_ISSUER"]
JWKS_URI = os.environ["JWKS_URI"]

# PyJWKClient는 내부 캐시를 가짐 (warm 컨테이너 재사용 시 네트워크 호출 없음)
_jwks_client = jwt.PyJWKClient(JWKS_URI, cache_keys=True, max_cached_keys=4)


def _resp(status: int, body: Dict[str, Any]) -> Dict[str, Any]:
    """Lambda Function URL 응답 포맷."""
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body),
    }


def _get_header(headers: Dict[str, str], name: str) -> str:
    """대소문자 무관 헤더 조회. Function URL은 보통 소문자로 정규화."""
    if not headers:
        return ""
    target = name.lower()
    for k, v in headers.items():
        if k.lower() == target:
            return v or ""
    return ""


def _parse_body(event: Dict[str, Any]) -> Any:
    """event body를 JSON 시도 후 실패 시 raw 문자열."""
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        import base64
        raw = base64.b64decode(raw).decode("utf-8")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return raw


def _verify_token(token: str) -> Dict[str, Any]:
    """JWT 검증. 예외는 호출자가 catch.

    검증 규칙:
    - 서명: ES256 (JWKS의 kid 자동 매칭)
    - iss: EXPECTED_ISSUER와 정확히 일치
    - aud: Lambda에서는 검증하지 않음 (verify_aud=False). 호출자가 claims 기반 assert
    - 필수 클레임: exp, iat, sub, aud, iss, jti
    - exp/iat/nbf: PyJWT가 기본 검증 (기본 leeway=0)
    """
    signing_key = _jwks_client.get_signing_key_from_jwt(token).key
    return jwt.decode(
        token,
        signing_key,
        algorithms=["ES256"],
        issuer=EXPECTED_ISSUER,
        options={
            "verify_aud": False,
            "require": ["exp", "iat", "sub", "aud", "iss", "jti"],
        },
    )


def _select_claims(claims: Dict[str, Any]) -> Dict[str, Any]:
    """응답에 노출할 claim 화이트리스트. 토큰 자체는 포함하지 않음."""
    return {
        k: claims.get(k)
        for k in ("aud", "iss", "sub", "jti", "exp", "iat", "scope", "subscription_id")
        if k in claims
    }


def handler(event: Dict[str, Any], _context) -> Dict[str, Any]:
    """Lambda Function URL / API Gateway REST proxy 양쪽 이벤트 호환 핸들러."""
    try:
        # Function URL: requestContext.http.method, event.rawPath
        # API Gateway (v1 proxy): event.httpMethod, event.path / event.resource
        rc_http = event.get("requestContext", {}).get("http", {})
        method = (
            rc_http.get("method")
            or event.get("httpMethod")
            or "GET"
        ).upper()
        raw_path = (
            event.get("rawPath")
            or event.get("path")
            or event.get("resource")
            or "/"
        )
        headers = event.get("headers") or {}

        logger.info({
            "event": "request_received",
            "method": method,
            "path": raw_path,
            # 토큰을 로그에 남기지 않음 — header 전체는 인쇄 금지
        })

        # GET /health — ax-on-mastery 플랫폼의 health check 대응
        if method == "GET" and raw_path.rstrip("/").endswith("/health"):
            return _resp(200, {
                "status": "ok",
                "issuer": EXPECTED_ISSUER,
                "role": "test-external-agent",
            })

        # 그 외 모든 요청은 Bearer JWT 검증
        authz = _get_header(headers, "authorization")
        if not authz or not authz.lower().startswith("bearer "):
            return _resp(401, {"error": "invalid_token", "detail": "missing bearer"})
        token = authz.split(None, 1)[1].strip()

        try:
            claims = _verify_token(token)
        except jwt.ExpiredSignatureError:
            return _resp(401, {"error": "invalid_token", "detail": "ExpiredSignatureError"})
        except jwt.InvalidIssuerError:
            return _resp(401, {"error": "invalid_token", "detail": "InvalidIssuerError"})
        except jwt.InvalidSignatureError:
            return _resp(401, {"error": "invalid_token", "detail": "InvalidSignatureError"})
        except jwt.MissingRequiredClaimError as e:
            return _resp(401, {"error": "invalid_token", "detail": f"MissingRequiredClaim:{e.claim}"})
        except jwt.PyJWKClientError as e:
            # kid 매칭 실패 등 JWKS 조회 문제
            logger.warning(f"PyJWKClientError: {type(e).__name__}")
            return _resp(401, {"error": "invalid_token", "detail": "PyJWKClientError"})
        except jwt.InvalidTokenError as e:
            return _resp(401, {"error": "invalid_token", "detail": type(e).__name__})
        except Exception as e:  # noqa: BLE001
            logger.exception(f"Unexpected verification error: {type(e).__name__}")
            return _resp(401, {"error": "invalid_token", "detail": "UnexpectedError"})

        # 검증 성공 — echo 응답 (토큰 자체는 포함하지 않음)
        body = _parse_body(event)
        selected = _select_claims(claims)
        logger.info({
            "event": "request_authorized",
            "jti": selected.get("jti"),
            "sub": selected.get("sub"),
            "aud": selected.get("aud"),
        })
        return _resp(200, {
            "echo": body,
            "claims": selected,
            "role": "test-external-agent",
        })
    except Exception as e:  # noqa: BLE001
        logger.exception(f"handler top-level error: {type(e).__name__}")
        return _resp(500, {"error": "internal_error", "detail": type(e).__name__})
