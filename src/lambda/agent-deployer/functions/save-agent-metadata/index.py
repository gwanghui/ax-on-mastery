"""
Lambda function to save Agent metadata to DynamoDB.

This function saves the complete agent metadata after successful deployment.
"""

import os
from datetime import datetime
from typing import Dict, Any
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import boto3

logger = Logger()
tracer = Tracer()

dynamodb = boto3.resource("dynamodb")

AGENTS_TABLE_NAME = os.environ["AGENTS_TABLE_NAME"]
CATALOG_TABLE_NAME = os.environ.get("CATALOG_TABLE_NAME", "")
SUBSCRIPTIONS_TABLE_NAME = os.environ.get("SUBSCRIPTIONS_TABLE_NAME", "")


@tracer.capture_method
def save_metadata(agent_data: Dict[str, Any]) -> Dict[str, Any]:
    """Save agent metadata to DynamoDB."""
    table = dynamodb.Table(AGENTS_TABLE_NAME)
    
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Use update_item to preserve existing fields like agentName
    update_expression = "SET agentRuntimeArn = :arn, agentRuntimeId = :rid, deploymentStatus = :status, updatedAt = :updated"
    expression_values = {
        ":arn": agent_data["agentRuntimeArn"],
        ":rid": agent_data["agentRuntimeId"],
        ":status": "ACTIVE",
        ":updated": timestamp,
    }
    
    # Add deployment type (required)
    deployment_type = agent_data.get("deploymentType", "direct_code")
    update_expression += ", deploymentType = :deployment_type"
    expression_values[":deployment_type"] = deployment_type
    
    # Add container config for container deployments
    if deployment_type == "container" and "imageUri" in agent_data:
        container_config = {
            "ecrRepository": agent_data.get("ecrRepository", "bedrock-agentcore-agents"),
            "imageUri": agent_data["imageUri"],
            "imageTag": agent_data.get("imageTag", "latest"),
        }
        update_expression += ", containerConfig = :container_config"
        expression_values[":container_config"] = container_config
    
    # Add optional fields to update
    if "executionRoleArn" in agent_data:
        update_expression += ", executionRoleArn = :exec_role"
        expression_values[":exec_role"] = agent_data["executionRoleArn"]
    
    if "version" in agent_data:
        update_expression += ", version = :version"
        expression_values[":version"] = agent_data["version"]
    
    if "tags" in agent_data:
        update_expression += ", tags = :tags"
        expression_values[":tags"] = agent_data["tags"]
    
    if "entrypointFile" in agent_data:
        update_expression += ", entrypointFile = :entrypoint"
        expression_values[":entrypoint"] = agent_data["entrypointFile"]
    
    logger.info(f"Updating metadata for agent: {agent_data['agentId']} (deploymentType: {deployment_type})")
    
    try:
        response = table.update_item(
            Key={"agentId": agent_data["agentId"]},
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW"
        )
        
        updated_item = response.get("Attributes", {})
        logger.info("Metadata updated successfully")
        return updated_item
    
    except Exception as e:
        logger.error(f"Failed to update metadata: {str(e)}", exc_info=True)
        raise


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to save agent metadata.
    
    Expected input:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "agentName": "MyAgent",
        "description": "My custom agent",
        "agentRuntimeArn": "...",
        "agentRuntimeId": "...",
        "executionRoleArn": "...",
        "s3Key": "...",
        "entrypointFile": "agent.py",
        ... (all fields from previous steps)
    }
    
    Output (preserves all input fields):
    {
        ... (all input fields preserved),
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "success": true,
        "metadata": {
            "agentId": "uuid",
            "agentName": "MyAgent",
            "agentRuntimeArn": "...",
            "deploymentStatus": "ACTIVE",
            ...
        }
    }
    """
    logger.info("Saving agent metadata", extra={"event": event})
    
    try:
        saved_item = save_metadata(event)
        
        # AgentCatalogTable에 자동 등록
        if CATALOG_TABLE_NAME:
            try:
                _register_to_catalog(saved_item)
            except Exception as cat_err:
                logger.warning(f"Catalog registration failed (non-fatal): {cat_err}")
        
        # Preserve all input fields from previous steps
        # This maintains the event preservation pattern used throughout the workflow
        return {
            **event,  # Preserve all input fields (agentName, runtimeArn, etc.)
            "agentId": saved_item["agentId"],
            "userId": saved_item["userId"],
            "success": True,
            "metadata": saved_item,
        }
    
    except Exception as e:
        logger.error(f"Failed to save metadata: {str(e)}", exc_info=True)
        return {
            **event,  # Preserve all input fields even on error
            "agentId": event.get("agentId"),
            "userId": event.get("userId"),
            "success": False,
            "error": str(e),
        }


@tracer.capture_method
def _register_to_catalog(agent_item: Dict[str, Any]) -> None:
    """배포 완료된 agent를 AgentCatalogTable에 자동 등록."""
    import uuid
    catalog_table = dynamodb.Table(CATALOG_TABLE_NAME)
    timestamp = datetime.utcnow().isoformat() + "Z"
    agent_id = agent_item.get("agentId", "")
    agent_name = agent_item.get("agentName", agent_id)

    # System agent (supervisor 등)는 카탈로그에 등록하지 않음
    if agent_item.get("isSystemAgent"):
        logger.info(f"Skipping catalog registration for system agent: {agent_name}")
        return

    # 이미 등록된 agent인지 확인
    # Agentic RAG: workspaceId로 우선 검색 (카탈로그에 먼저 등록된 경우)
    existing = []
    if agent_item.get("workspaceId"):
        existing = catalog_table.scan(
            FilterExpression="attribute_exists(workspaceId) AND workspaceId = :wid",
            ExpressionAttributeValues={":wid": agent_item["workspaceId"]},
            Limit=1,
            ConsistentRead=True,
        ).get("Items", [])

    # fallback: agentCoreAgentId로 검색
    if not existing:
        existing = catalog_table.scan(
            FilterExpression="agentCoreAgentId = :aid",
            ExpressionAttributeValues={":aid": agent_id},
            Limit=1,
            ConsistentRead=True,
        ).get("Items", [])

    if existing:
        # 기존 레코드 업데이트 (status → ACTIVE, endpoint 갱신)
        runtime_arn = agent_item.get("agentRuntimeArn", "")
        update_expr = "SET #s = :s, updatedAt = :u, healthStatus = :hs"
        expr_names = {"#s": "status"}
        expr_values = {
            ":s": "ACTIVE", ":u": timestamp, ":hs": "HEALTHY",
        }
        if runtime_arn:
            update_expr += ", endpoint = :ep"
            expr_values[":ep"] = {"url": runtime_arn, "protocol": "MCP/1.0"}
        # agentCoreAgentId도 설정 (Agentic RAG 등 사전 등록된 경우)
        update_expr += ", agentCoreAgentId = :acid"
        expr_values[":acid"] = agent_id
        catalog_table.update_item(
            Key={"agentCardId": existing[0]["agentCardId"]},
            UpdateExpression=update_expr,
            ExpressionAttributeNames=expr_names,
            ExpressionAttributeValues=expr_values,
        )
        logger.info(f"Updated catalog entry for agent {agent_name}")
        return

    record = {
        "agentCardId": str(uuid.uuid4()),
        "name": agent_name,
        "version": agent_item.get("version", "1.0.0"),
        "description": agent_item.get("description", f"AgentCore agent: {agent_name}"),
        "endpoint": {
            "url": agent_item.get("agentRuntimeArn", ""),
            "protocol": "MCP/1.0",
        },
        "skills": [],
        "dataClassification": "internal_data",
        "owner": {"team": agent_item.get("userEmail", agent_item.get("userId", "unknown"))},
        "ownerTeam": agent_item.get("userEmail", agent_item.get("userId", "unknown")),
        "ownerId": agent_item.get("userId", ""),
        "tags": agent_item.get("tags", []) or [],
        "status": "ACTIVE",
        "healthStatus": "HEALTHY",
        "deploymentType": "agentcore",
        "agentCoreAgentId": agent_id,
        "defaultInputModes": ["text"],
        "defaultOutputModes": ["text"],
        "consecutiveFailures": 0,
        "versionHistory": [{"version": "1.0.0", "timestamp": timestamp, "action": "created"}],
        "createdAt": timestamp,
        "updatedAt": timestamp,
    }

    catalog_table.put_item(Item=record)
    logger.info(f"Auto-registered agent {agent_name} to catalog: {record['agentCardId']}")

    # 소유자 자동 구독 생성
    if SUBSCRIPTIONS_TABLE_NAME:
        try:
            subs_table = dynamodb.Table(SUBSCRIPTIONS_TABLE_NAME)
            user_id = agent_item.get("userId", "")
            if user_id:
                subs_table.put_item(Item={
                    "subscriptionId": str(uuid.uuid4()),
                    "userId": user_id,
                    "agentCardId": record["agentCardId"],
                    "agentName": agent_name,
                    "status": "ACTIVE",
                    "approvedBy": "system (owner)",
                    "approvedAt": timestamp,
                    "createdAt": timestamp,
                })
                logger.info(f"Auto-subscribed owner {user_id} to {agent_name}")
        except Exception as e:
            logger.warning(f"Failed to auto-subscribe owner: {e}")
