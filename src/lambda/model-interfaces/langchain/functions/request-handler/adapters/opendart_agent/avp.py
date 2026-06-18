import os
import boto3
import genai_core
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

avp = boto3.client("verifiedpermissions")

# (2025-03-27) KSH: Amazon Verified Permissions Policy Store ID를 환경 변수에 설정
def _ensure_avp_store_id_api_key():
    """POLICY_STORE_ID가 환경 변수에 없을 경우에만 설정"""
    if "POLICY_STORE_ID" not in os.environ:
        try:
            policy_store_id = genai_core.parameters.get_external_api_key("POLICY_STORE_ID")
            if policy_store_id:
                os.environ["POLICY_STORE_ID"] = policy_store_id
        except Exception as e:
            logger.warning(f"Error setting POLICY_STORE_ID: {str(e)}")

def is_authorized(user_id: str, role: str, corporate: str) -> bool:
    _ensure_avp_store_id_api_key()
    authorization_decision = None
    try:
        policy_store_id = os.environ.get("POLICY_STORE_ID", None)
        if not policy_store_id:
            raise ValueError("POLICY_STORE_ID is not found in environment variables or secrets manager.")
        action = "ReadCorporateData"
        authorization_query = {
            "policyStoreId": policy_store_id,
            "principal": {"entityType": "OpenDARTAgent::User", "entityId": user_id},
            "action": {"actionType": "OpenDARTAgent::Action", "actionId": action},
            "resource": {"entityType": "OpenDARTAgent::Corporate", "entityId": corporate},
            "entities": build_entities(user_id, role, corporate),
        }

        authorization_result = avp.is_authorized(**authorization_query)
        authorization_decision = authorization_result.get("decision")
        logger.info(f"🔐 OpenDART 인가 검사 결과 [{authorization_decision}] <= 사용자 ID: {user_id}, 역할: {role}, Corporate: {corporate}")
    except ValueError as e:
        # Secrets Manager에서 POLICY_STORE_ID를 가져오지 못해도 계속 진행하기 위해 fail-open
        # 설정하기를 기다려 줌
        logger.warning(f"Fail-open to keep things going in is_authorized: {str(e)}")
        authorization_decision = "ALLOW"
    except Exception as e:
        logger.error(f"Error in is_authorized: {str(e)}")
    finally:
        response = False
        if authorization_decision == "ALLOW":
            response = True
        return response


def build_entities(user_id: str, role: str, corporate: str):
    entities = {
        "entityList": [
            {
                "identifier": {
                    "entityType": "OpenDARTAgent::User",
                    "entityId": user_id,
                },
                "attributes": {},
                "parents": [{"entityType": "OpenDARTAgent::Role", "entityId": role}],
            },
            {
                "identifier": {
                    "entityType": "OpenDARTAgent::Corporate",
                    "entityId": corporate,
                },
                "attributes": {},
                "parents": [],
            },
        ]
    }

    return entities
