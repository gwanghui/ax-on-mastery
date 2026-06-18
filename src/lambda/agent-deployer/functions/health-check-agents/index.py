"""
Agent Health Check Lambda

EventBridge Scheduler에 의해 주기적으로 트리거되어
AgentCatalogTable의 ACTIVE agent들의 healthCheck URL을 확인.

연속 3회 실패 → UNHEALTHY
연속 10회 실패 → SUSPENDED
성공 시 → HEALTHY (자동 복구)
"""

import os
import urllib.request
from datetime import datetime, timezone
from typing import Dict, Any

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

dynamodb = boto3.resource("dynamodb")
CATALOG_TABLE_NAME = os.environ["CATALOG_TABLE_NAME"]

UNHEALTHY_THRESHOLD = 3
SUSPENDED_THRESHOLD = 10
HEALTH_CHECK_TIMEOUT = 5


@tracer.capture_method
def check_health(url: str) -> bool:
    """HTTP GET으로 health check. 5초 타임아웃."""
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=HEALTH_CHECK_TIMEOUT) as resp:
            return resp.status == 200
    except Exception as e:
        logger.debug(f"Health check failed for {url}: {e}")
        return False


@tracer.capture_method
def process_agent(table, item: Dict[str, Any]) -> None:
    """개별 agent의 health check 수행 및 상태 업데이트."""
    agent_card_id = item["agentCardId"]
    name = item.get("name", agent_card_id)

    endpoint = item.get("endpoint", {})
    if isinstance(endpoint, str):
        import json
        try:
            endpoint = json.loads(endpoint)
        except Exception:
            endpoint = {}

    health_url = endpoint.get("healthCheck") or endpoint.get("url", "")
    if not health_url:
        logger.debug(f"No health URL for {name}, skipping")
        return

    # AgentCore 배포 agent는 URL이 ARN이므로 HTTP health check 불가
    if health_url.startswith("arn:"):
        return

    now = datetime.now(timezone.utc).isoformat()
    healthy = check_health(health_url)
    failures = item.get("consecutiveFailures", 0)

    if healthy:
        if item.get("healthStatus") != "HEALTHY":
            logger.info(f"Agent {name} recovered → HEALTHY")
        table.update_item(
            Key={"agentCardId": agent_card_id},
            UpdateExpression="SET healthStatus = :hs, #s = :active, consecutiveFailures = :zero, lastHealthCheckAt = :now",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":hs": "HEALTHY", ":active": "ACTIVE",
                ":zero": 0, ":now": now,
            },
        )
    else:
        failures += 1
        new_health = item.get("healthStatus", "UNKNOWN")
        new_status = item.get("status", "ACTIVE")

        if failures >= SUSPENDED_THRESHOLD:
            new_health = "SUSPENDED"
            new_status = "SUSPENDED"
            logger.warning(f"Agent {name} SUSPENDED ({failures} consecutive failures)")
        elif failures >= UNHEALTHY_THRESHOLD:
            new_health = "UNHEALTHY"
            logger.warning(f"Agent {name} UNHEALTHY ({failures} consecutive failures)")

        table.update_item(
            Key={"agentCardId": agent_card_id},
            UpdateExpression="SET healthStatus = :hs, #s = :st, consecutiveFailures = :f, lastHealthCheckAt = :now",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":hs": new_health, ":st": new_status,
                ":f": failures, ":now": now,
            },
        )


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """ACTIVE/UNHEALTHY agent들의 health check 수행."""
    table = dynamodb.Table(CATALOG_TABLE_NAME)

    # ACTIVE agent 조회
    active = table.query(
        IndexName="byStatus",
        KeyConditionExpression="#s = :active",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":active": "ACTIVE"},
    ).get("Items", [])

    # UNHEALTHY agent도 확인 (복구 가능)
    unhealthy = table.query(
        IndexName="byStatus",
        KeyConditionExpression="#s = :unhealthy",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":unhealthy": "UNHEALTHY"},
    ).get("Items", [])

    agents = active + unhealthy
    logger.info(f"Checking {len(agents)} agents ({len(active)} active, {len(unhealthy)} unhealthy)")

    checked = 0
    for item in agents:
        try:
            process_agent(table, item)
            checked += 1
        except Exception as e:
            logger.error(f"Error checking {item.get('name', item['agentCardId'])}: {e}")

    return {"checked": checked, "total": len(agents)}
