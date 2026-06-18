"""Agent Subscription JWKS Lambda.

KMS asymmetric key(ECC_NIST_P256)의 공개키를 JWK(RFC 7517) 형태로 공표합니다.
외부 agent가 로컬에서 JWT 서명을 검증하기 위해 사용합니다.

경로: GET /.well-known/jwks.json
인증: 없음 (공개 엔드포인트)
캐시: API Gateway 캐시 300s + Cache-Control max-age=3600

응답:
{
  "keys": [
    {"kty":"EC","crv":"P-256","x":"...","y":"...",
     "use":"sig","alg":"ES256","kid":"<KMS_KEY_ID>-v1"}
  ]
}
"""

import base64
import json
import os
from typing import Any, Dict

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePublicKey
from cryptography.hazmat.primitives.serialization import load_der_public_key

logger = Logger()
tracer = Tracer()

KMS_KEY_ID = os.environ["KMS_KEY_ID"]
KMS_KEY_KID = os.environ.get("KMS_KEY_KID", f"{KMS_KEY_ID}-v1")

_kms = boto3.client("kms")

# Lambda 전역 캐시 (cold container 재사용 시 재호출 회피)
_cached_jwks: Dict[str, Any] = {}


def _b64u(data: bytes) -> str:
    """RFC 7515 base64url 인코딩 (패딩 제거)."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _load_jwks() -> Dict[str, Any]:
    """KMS 공개키 조회 → JWK 생성. 성공 시 전역 캐시에 저장."""
    if _cached_jwks:
        return _cached_jwks

    resp = _kms.get_public_key(KeyId=KMS_KEY_ID)
    pub_der = resp["PublicKey"]  # SubjectPublicKeyInfo (DER)
    pub = load_der_public_key(pub_der)
    if not isinstance(pub, EllipticCurvePublicKey):
        raise RuntimeError("KMS key is not an EC public key — ECC_NIST_P256 expected")

    nums = pub.public_numbers()
    x = nums.x.to_bytes(32, "big")
    y = nums.y.to_bytes(32, "big")

    jwk = {
        "kty": "EC",
        "crv": "P-256",
        "x": _b64u(x),
        "y": _b64u(y),
        "use": "sig",
        "alg": "ES256",
        "kid": KMS_KEY_KID,
    }
    _cached_jwks["keys"] = [jwk]
    return _cached_jwks


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(_event: Dict[str, Any], _context: LambdaContext) -> Dict[str, Any]:
    """JWKS 핸들러."""
    try:
        jwks = _load_jwks()
    except Exception as e:  # noqa: BLE001
        logger.exception(f"Failed to build JWKS: {e}")
        return {
            "statusCode": 500,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",
            },
            "body": json.dumps({"error": "jwks_unavailable"}),
        }

    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "public, max-age=3600",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(jwks),
    }
