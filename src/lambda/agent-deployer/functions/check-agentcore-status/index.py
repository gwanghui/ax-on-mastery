"""
Lambda function to check AgentCore Runtime deployment status.

This function polls the AgentCore Runtime status to determine if deployment is complete.
"""

import os
from typing import Dict, Any
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import boto3

logger = Logger()
tracer = Tracer()

# AgentCore is only available in specific regions
# Use us-west-2 (Oregon) for AgentCore deployment
AGENTCORE_REGION = os.environ.get("AGENTCORE_REGION", "us-west-2")

agentcore_client = boto3.client("bedrock-agentcore-control", region_name=AGENTCORE_REGION)

AGENTS_TABLE_NAME = os.environ["AGENTS_TABLE_NAME"]


@tracer.capture_method
def get_runtime_status(agent_runtime_id: str) -> Dict[str, Any]:
    """Get AgentCore Runtime status."""
    logger.info(f"Checking status for runtime: {agent_runtime_id}")
    
    try:
        response = agentcore_client.get_agent_runtime(
            agentRuntimeId=agent_runtime_id
        )
        
        status = response["status"]
        logger.info(f"Runtime status: {status}")
        
        return {
            "status": status,
            "agentRuntimeArn": response.get("agentRuntimeArn"),
            "agentRuntimeId": response.get("agentRuntimeId"),
            "failureReason": response.get("failureReason"),
        }
    
    except agentcore_client.exceptions.ResourceNotFoundException:
        logger.error(f"Runtime not found: {agent_runtime_id}")
        return {
            "status": "NOT_FOUND",
            "error": f"Runtime {agent_runtime_id} not found",
        }
    
    except Exception as e:
        logger.error(f"Failed to get runtime status: {str(e)}", exc_info=True)
        raise


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to check AgentCore Runtime status.
    
    Expected input:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "agentRuntimeId": "runtime-id",
        "deploymentType": "direct_code" | "container",  # Passed through from previous steps
        "agentName": "MyAgent",  # Passed through from previous steps
        "executionRoleArn": "...",  # Passed through from previous steps
        ... (other fields from previous steps)
    }
    
    Output:
    {
        ... (all input fields preserved),
        "status": "ACTIVE" | "CREATING" | "FAILED" | "NOT_FOUND",
        "failureReason": "error message if failed"
    }
    
    CRITICAL: This function preserves all input fields in the output to maintain
    context through Step Function iterations. Fields like deploymentType, agentName,
    executionRoleArn, etc. must be passed through to subsequent steps.
    """
    logger.info("Checking AgentCore Runtime status", extra={"event": event})
    
    agent_id = event.get("agentId")
    user_id = event.get("userId")
    agent_runtime_id = event.get("agentRuntimeId")
    
    if not agent_runtime_id:
        return {
            **event,  # Preserve all input fields
            "status": "FAILED",
            "error": "Missing agentRuntimeId",
        }
    
    try:
        status_result = get_runtime_status(agent_runtime_id)
        
        # Preserve all input fields and merge with status result
        # Status result fields will override input fields if they have the same key
        return {
            **event,  # Preserve all input fields (deploymentType, agentName, etc.)
            **status_result,  # Add/update status fields
        }
    
    except Exception as e:
        logger.error(f"Failed to check status: {str(e)}", exc_info=True)
        return {
            **event,  # Preserve all input fields
            "status": "FAILED",
            "error": str(e),
        }
