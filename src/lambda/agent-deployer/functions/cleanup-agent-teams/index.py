"""
Team Cleanup Lambda Handler

Triggered by DynamoDB Streams when team records are deleted (TTL expiration).
Invokes existing cleanup-agent-resources Lambda for full supervisor cleanup.
"""

import os
import json
import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

lambda_client = boto3.client("lambda")
CLEANUP_AGENT_FUNCTION_NAME = os.environ.get("CLEANUP_AGENT_FUNCTION_NAME", "")


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: dict, context: LambdaContext) -> dict:
    """Process DynamoDB Stream REMOVE events for expired teams."""
    processed = 0
    errors = 0

    for record in event.get("Records", []):
        if record.get("eventName") != "REMOVE":
            continue

        old_image = record.get("dynamodb", {}).get("OldImage", {})
        team_id = old_image.get("teamId", {}).get("S", "")
        supervisor_agent_id = old_image.get("supervisorAgentId", {}).get("S", "")
        user_id = old_image.get("userId", {}).get("S", "")

        if not supervisor_agent_id:
            logger.warning(f"No supervisorAgentId for team {team_id}, skipping")
            continue

        if not CLEANUP_AGENT_FUNCTION_NAME:
            logger.error("CLEANUP_AGENT_FUNCTION_NAME not configured")
            errors += 1
            continue

        try:
            logger.info(f"Cleaning up supervisor {supervisor_agent_id} for team {team_id}")
            response = lambda_client.invoke(
                FunctionName=CLEANUP_AGENT_FUNCTION_NAME,
                InvocationType="RequestResponse",
                Payload=json.dumps({
                    "agentId": supervisor_agent_id,
                    "userId": user_id,
                }),
            )
            payload = json.loads(response["Payload"].read())
            if payload.get("success"):
                logger.info(f"Cleanup successful for team {team_id}")
            else:
                logger.warning(f"Cleanup returned non-success for team {team_id}: {payload}")
            processed += 1
        except Exception as e:
            logger.error(f"Failed to cleanup supervisor for team {team_id}: {e}")
            errors += 1
            # Don't fail the batch - continue processing remaining records

    return {"processed": processed, "errors": errors}
