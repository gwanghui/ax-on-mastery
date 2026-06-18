"""
Supervisor Agent Deployer - isComplete Handler

This handler checks if the deployment workflow has completed.
Called repeatedly by the Provider framework until IsComplete: true.
"""

import os
import json
from typing import Dict, Any
import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

# Environment variables
AGENTS_TABLE_NAME = os.environ["AGENTS_TABLE_NAME"]

# AWS clients
dynamodb = boto3.resource("dynamodb")
sfn_client = boto3.client("stepfunctions")


@tracer.capture_method
def check_execution_status(execution_arn: str) -> Dict[str, Any]:
    """
    Check Step Functions execution status.
    
    Returns:
        Dict with status and output
    """
    response = sfn_client.describe_execution(executionArn=execution_arn)
    status = response["status"]
    
    logger.info(f"Execution status: {status}")
    
    if status == "SUCCEEDED":
        output = json.loads(response.get("output", "{}"))
        return {
            "is_complete": True,
            "status": "SUCCESS",
            "output": output,
        }
    elif status in ["FAILED", "TIMED_OUT", "ABORTED"]:
        error = response.get("error", "Unknown error")
        cause = response.get("cause", "No cause provided")
        logger.error(f"Deployment failed - Status: {status}, Error: {error}, Cause: {cause}")
        raise Exception(f"Deployment failed with status {status}: {error} - {cause}")
    else:
        # Still running - check if it's been running too long
        start_date = response.get("startDate")
        if start_date:
            from datetime import datetime, timezone
            elapsed = (datetime.now(timezone.utc) - start_date).total_seconds()
            logger.info(f"Execution running for {elapsed:.0f} seconds")
            
            # If running for more than 8 minutes, fail early
            if elapsed > 480:  # 8 minutes
                logger.error(f"Deployment timeout: execution running for {elapsed:.0f} seconds")
                raise Exception(f"Deployment timeout: execution has been running for {elapsed:.0f} seconds without completion")
        
        return {
            "is_complete": False,
            "status": status,
        }


@tracer.capture_method
def get_agent_runtime_arn(agent_id: str) -> str:
    """
    Get Runtime ARN from agent record.
    
    Returns:
        Runtime ARN or None if not yet available
    """
    table = dynamodb.Table(AGENTS_TABLE_NAME)
    
    response = table.get_item(Key={"agentId": agent_id})
    
    if "Item" not in response:
        logger.warning(f"Agent record not found: {agent_id}")
        return None
    
    item = response["Item"]
    runtime_arn = item.get("agentRuntimeArn")
    
    if runtime_arn:
        logger.info(f"Retrieved Runtime ARN: {runtime_arn}")
    else:
        logger.info(f"Runtime ARN not yet available for agent: {agent_id}")
    
    return runtime_arn


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    isComplete handler - checks if deployment is complete.
    
    Returns:
        Response with IsComplete flag and optional Data
    """
    logger.info(f"Received event: {json.dumps(event)}")
    
    request_type = event["RequestType"]
    
    # Delete operations complete immediately
    if request_type == "Delete":
        return {
            "IsComplete": True,
        }
    
    # Update operations - check deployment status (same as Create)
    if request_type == "Update":
        agent_id = event.get("PhysicalResourceId")
        execution_arn = event.get("ExecutionArn")
        
        # If ExecutionArn is a placeholder (EventBridge-triggered), check agent status
        if not execution_arn or execution_arn.startswith("eventbridge-triggered-"):
            logger.info("EventBridge-triggered update, checking agent status")
            
            # Check agent status in DynamoDB
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            response = table.get_item(Key={"agentId": agent_id})
            
            if "Item" not in response:
                logger.warning(f"Agent record not found: {agent_id}")
                return {"IsComplete": False}
            
            item = response["Item"]
            deployment_status = item.get("deploymentStatus", "UNKNOWN")
            runtime_arn = item.get("agentRuntimeArn")
            
            logger.info(f"Agent deploymentStatus: {deployment_status}, RuntimeArn: {runtime_arn}")
            
            if deployment_status == "ACTIVE" and runtime_arn:
                logger.info("Update complete")
                return {
                    "IsComplete": True,
                    "Data": {
                        "RuntimeArn": runtime_arn,
                        "AgentId": agent_id,
                    },
                }
            elif deployment_status in ["FAILED", "DELETED"]:
                raise Exception(f"Update failed with status: {deployment_status}")
            else:
                # Still deploying
                return {"IsComplete": False}
        
        # If no ExecutionArn, agent might already be deployed
        runtime_arn = get_agent_runtime_arn(agent_id)
        
        if runtime_arn:
            logger.info("Agent already deployed, update complete")
            return {
                "IsComplete": True,
                "Data": {
                    "RuntimeArn": runtime_arn,
                    "AgentId": agent_id,
                },
            }
        
        # Still waiting for deployment
        return {"IsComplete": False}
    
    # Create operations - check Step Functions execution or agent status
    if request_type == "Create":
        agent_id = event.get("PhysicalResourceId")
        
        # According to CDK docs: "The input event to isComplete includes all request fields,
        # combined with all fields returned from onEvent."
        # This means Data fields are merged at the top level of the event.
        execution_arn = event.get("ExecutionArn")
        
        # If ExecutionArn is a placeholder (EventBridge-triggered), check agent status
        if not execution_arn or execution_arn.startswith("eventbridge-triggered-"):
            logger.info("EventBridge-triggered deployment, checking agent status")
            
            # Check agent status in DynamoDB
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            response = table.get_item(Key={"agentId": agent_id})
            
            if "Item" not in response:
                logger.warning(f"Agent record not found: {agent_id}")
                return {"IsComplete": False}
            
            item = response["Item"]
            deployment_status = item.get("deploymentStatus", "UNKNOWN")
            runtime_arn = item.get("agentRuntimeArn")
            
            logger.info(f"Agent deploymentStatus: {deployment_status}, RuntimeArn: {runtime_arn}")
            
            if deployment_status == "ACTIVE" and runtime_arn:
                logger.info("Deployment complete")
                return {
                    "IsComplete": True,
                    "Data": {
                        "RuntimeArn": runtime_arn,
                        "AgentId": agent_id,
                    },
                }
            elif deployment_status in ["FAILED", "DELETED"]:
                raise Exception(f"Deployment failed with status: {deployment_status}")
            else:
                # Still deploying
                return {"IsComplete": False}
        
        # Legacy path: check Step Functions execution directly
        if not execution_arn:
            logger.warning("ExecutionArn not found in event, checking agent record")
            
            # Check if agent already has RuntimeArn (deployment might be complete)
            runtime_arn = get_agent_runtime_arn(agent_id)
            
            if runtime_arn:
                logger.info("Agent already deployed, returning RuntimeArn")
                return {
                    "IsComplete": True,
                    "Data": {
                        "RuntimeArn": runtime_arn,
                        "AgentId": agent_id,
                    },
                }
            
            # If no RuntimeArn and no ExecutionArn, we need to wait
            logger.info("Deployment in progress, waiting for next poll")
            return {
                "IsComplete": False,
            }
        
        # Check execution status
        result = check_execution_status(execution_arn)
        
        if not result["is_complete"]:
            # Still running - ExecutionArn is already in the event from onEvent
            # CDK docs: "Data may only be sent if IsComplete is true"
            return {
                "IsComplete": False,
            }
        
        # Deployment complete - get Runtime ARN
        runtime_arn = get_agent_runtime_arn(agent_id)
        
        if not runtime_arn:
            raise Exception(f"Deployment succeeded but Runtime ARN not found for agent: {agent_id}")
        
        return {
            "IsComplete": True,
            "Data": {
                "RuntimeArn": runtime_arn,
                "AgentId": agent_id,
            },
        }
    
    raise Exception(f"Unknown request type: {request_type}")
