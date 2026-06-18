"""
Lambda function to notify deployment status via WebSocket.

This function publishes deployment status updates to SNS topic,
which will be forwarded to WebSocket connections.
It also updates DynamoDB with deployment status for failed deployments.
"""

import os
import json
from datetime import datetime
from typing import Dict, Any
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import boto3

logger = Logger()
tracer = Tracer()

sns_client = boto3.client("sns")
dynamodb = boto3.resource("dynamodb")

MESSAGES_TOPIC_ARN = os.environ["MESSAGES_TOPIC_ARN"]
AGENTS_TABLE_NAME = os.environ.get("AGENTS_TABLE_NAME")


@tracer.capture_method
def update_agent_status(
    agent_id: str,
    user_id: str,
    status: str,
    error: str = None,
) -> bool:
    """Update agent deployment status in DynamoDB."""
    if not AGENTS_TABLE_NAME:
        logger.warning("AGENTS_TABLE_NAME not set, skipping DynamoDB update")
        return False
    
    try:
        table = dynamodb.Table(AGENTS_TABLE_NAME)
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Use deploymentStatus to match GraphQL schema and regular agent deployments
        update_expression = "SET deploymentStatus = :status, updatedAt = :timestamp"
        expression_values = {
            ":status": status,
            ":timestamp": timestamp,
        }
        
        if error:
            update_expression += ", deploymentError = :error"
            expression_values[":error"] = error
        
        table.update_item(
            Key={"agentId": agent_id},
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expression_values,
        )
        
        logger.info(f"Updated agent {agent_id} status to {status}")
        return True
    
    except Exception as e:
        logger.error(f"Failed to update agent status in DynamoDB: {str(e)}", exc_info=True)
        return False


@tracer.capture_method
def publish_notification(
    status: str,
    agent_id: str,
    user_id: str,
    error: str = None,
    progress: int = None,
    message: str = None,
) -> Dict[str, Any]:
    """Publish deployment status notification to SNS."""
    
    # Map status to user-friendly messages
    status_messages = {
        "CREATING": "Creating agent runtime",
        "ACTIVE": "Agent deployed successfully",
        "FAILED": "Agent deployment failed",
    }
    
    # Map status to progress percentage
    status_progress = {
        "CREATING": 60,
        "ACTIVE": 100,
        "FAILED": 0,
    }
    
    notification_message = {
        "type": "agent-deployment",
        "action": "status-update",
        "data": {
            "agentId": agent_id,
            "userId": user_id,
            "status": status,
            "progress": progress if progress is not None else status_progress.get(status, 0),
            "message": message or status_messages.get(status, f"Status: {status}"),
        },
    }
    
    if error:
        notification_message["data"]["error"] = error
    
    logger.info(f"Publishing notification: {status} for agent {agent_id}")
    
    try:
        response = sns_client.publish(
            TopicArn=MESSAGES_TOPIC_ARN,
            Message=json.dumps(notification_message),
            Subject=f"Agent Deployment: {status}",
            MessageAttributes={
                "type": {"DataType": "String", "StringValue": "agent-deployment"},
                "userId": {"DataType": "String", "StringValue": user_id},
                "agentId": {"DataType": "String", "StringValue": agent_id},
            },
        )
        
        logger.info(f"Notification published: {response['MessageId']}")
        return {"success": True, "messageId": response["MessageId"]}
    
    except Exception as e:
        logger.error(f"Failed to publish notification: {str(e)}", exc_info=True)
        # Don't raise - notification failure shouldn't break the workflow
        return {"success": False, "error": str(e)}


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to notify deployment status.
    
    Expected input:
    {
        "status": "CREATING" | "ACTIVE" | "FAILED",
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "error": "error message (optional)",
        "progress": 50 (optional),
        "message": "custom message (optional)"
    }
    
    OR (for early failures from S3 event):
    {
        "status": "FAILED",
        "bucket": {"name": "..."},
        "object": {"key": "agents/{userId}/{agentId}/source.zip"},
        "error": {...}
    }
    
    Output:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "notificationSent": true
    }
    """
    logger.info("Notifying deployment status", extra={"event": event})
    
    status = event.get("status", "UNKNOWN")
    agent_id = event.get("agentId")
    user_id = event.get("userId")
    error = event.get("error")
    progress = event.get("progress")
    message = event.get("message")
    
    # If agentId/userId not provided, try to parse from S3 key (for early failures)
    if not agent_id or not user_id:
        s3_key = event.get("object", {}).get("key")
        if s3_key:
            try:
                # Parse: agents/{userId}/{agentId}/source.zip
                key_parts = s3_key.split("/")
                if len(key_parts) >= 4 and key_parts[0] == "agents":
                    user_id = key_parts[1]
                    agent_id = key_parts[2]
                    logger.info(f"Parsed from S3 key - userId: {user_id}, agentId: {agent_id}")
            except Exception as e:
                logger.warning(f"Failed to parse S3 key {s3_key}: {str(e)}")
    
    # If still no agentId/userId, log warning but continue
    if not agent_id or not user_id:
        logger.warning(f"Missing agentId or userId - agentId: {agent_id}, userId: {user_id}")
        # Return early without notification
        return {
            "agentId": agent_id or "unknown",
            "userId": user_id or "unknown",
            "status": status,
            "notificationSent": False,
            "error": "Missing agentId or userId",
        }
    
    try:
        # Update DynamoDB status for failed deployments
        update_agent_status(agent_id, user_id, status, error)
        
        result = publish_notification(
            status=status,
            agent_id=agent_id,
            user_id=user_id,
            error=error,
            progress=progress,
            message=message,
        )
        
        return {
            "agentId": agent_id,
            "userId": user_id,
            "status": status,
            "notificationSent": result["success"],
        }
    
    except Exception as e:
        logger.error(f"Failed to notify status: {str(e)}", exc_info=True)
        return {
            "agentId": agent_id,
            "userId": user_id,
            "status": status,
            "notificationSent": False,
            "error": str(e),
        }
