"""
Lambda function to cleanup all agent resources.

This function handles complete agent deletion:
1. Delete Gateway target (if exists)
2. Delete runtime mapping from DynamoDB
3. Delete AgentCore Runtime
4. Delete IAM role (detach policies first)
5. Delete S3 files in BOTH regions (ap-northeast-2 source, us-west-2 copy)
6. Delete ECR repository (for container deployments)
7. Delete DynamoDB record (LAST - after all other resources are cleaned up)

Cleanup order ensures dependent resources are deleted first, with metadata deleted last.
"""

import os
import json
from typing import Dict, Any
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import boto3
from botocore.exceptions import ClientError

logger = Logger()
tracer = Tracer()

# AgentCore resources are in us-west-2
AGENTCORE_REGION = os.environ.get("AGENTCORE_REGION", "us-west-2")
SOURCE_REGION = os.environ.get("SOURCE_REGION", "ap-northeast-2")
GATEWAY_REGION = os.environ.get("GATEWAY_REGION", "ap-northeast-2")  # Gateway is in ap-northeast-2

dynamodb = boto3.resource("dynamodb")
iam_client = boto3.client("iam")
agentcore_client = boto3.client("bedrock-agentcore-control", region_name=AGENTCORE_REGION)
gateway_client = boto3.client("bedrock-agentcore-control", region_name=GATEWAY_REGION)  # Separate client for Gateway
ecr_client = boto3.client("ecr", region_name="us-west-2")  # ECR in us-west-2
cloudwatch = boto3.client("cloudwatch")

AGENTS_TABLE_NAME = os.environ["AGENTS_TABLE_NAME"]
RUNTIME_MAPPING_TABLE_NAME = os.environ.get("RUNTIME_MAPPING_TABLE_NAME", "")
GATEWAY_ID = os.environ.get("GATEWAY_ID", "")
# Source bucket (ap-northeast-2) - where frontend uploads
SOURCE_BUCKET_NAME = os.environ.get("SOURCE_BUCKET_NAME", "")
# Target bucket (us-west-2) - where AgentCore reads from
TARGET_BUCKET_NAME = os.environ.get("TARGET_BUCKET_NAME", "")


@tracer.capture_method
def delete_gateway_target(target_id: str, agent_name: str) -> Dict[str, Any]:
    """
    Remove Gateway target for the agent.
    
    Args:
        target_id: Gateway target ID
        agent_name: Agent name
        
    Returns:
        Result dictionary with status
    """
    if not GATEWAY_ID:
        logger.info("GATEWAY_ID not configured, skipping Gateway target deletion")
        return {"success": True, "skipped": True, "reason": "GATEWAY_ID not configured"}
    
    if not target_id:
        logger.info("No target_id provided, skipping Gateway target deletion")
        return {"success": True, "skipped": True, "reason": "No target_id provided"}
    
    try:
        logger.info(f"Removing Gateway target: {target_id}")
        
        gateway_client.delete_gateway_target(
            gatewayIdentifier=GATEWAY_ID,
            targetId=target_id
        )
        
        logger.info(f"Gateway target removed successfully: {target_id}")
        emit_metric("GatewayTargetDeleted", 1)
        
        return {"success": True, "targetId": target_id}
        
    except ClientError as e:
        # Check if resource not found (already deleted)
        if e.response["Error"]["Code"] == "ResourceNotFoundException":
            logger.info(f"Gateway target not found (may already be deleted): {target_id}")
            return {"success": True, "message": "Target not found (already deleted)", "targetId": target_id}
        
        # Other AWS service errors
        logger.error(f"Failed to remove Gateway target: {str(e)}", exc_info=True)
        emit_metric("CleanupError", 1, {"ErrorType": "GatewayTargetDeletion"})
        
        return {"success": False, "error": str(e), "targetId": target_id}


@tracer.capture_method
def delete_runtime_mapping(agent_name: str) -> Dict[str, Any]:
    """
    Delete runtime mapping from DynamoDB.
    
    DEPRECATED: RUNTIME_MAPPING_TABLE is no longer used. All data is in AGENTS_TABLE.
    This function is kept for backward compatibility but does nothing.
    
    Args:
        agent_name: Agent name
        
    Returns:
        Result dictionary with status
    """
    logger.info("RUNTIME_MAPPING_TABLE deprecated, skipping deletion (data is in AGENTS_TABLE)")
    return {"success": True, "skipped": True, "reason": "RUNTIME_MAPPING_TABLE deprecated"}


@tracer.capture_method
def emit_metric(metric_name: str, value: float, dimensions: Dict[str, str] = None) -> None:
    """
    Emit CloudWatch metric for monitoring.
    
    Args:
        metric_name: Name of the metric
        value: Metric value
        dimensions: Optional metric dimensions
    """
    try:
        from datetime import datetime
        
        metric_data = {
            "MetricName": metric_name,
            "Value": value,
            "Unit": "Count",
            "Timestamp": datetime.utcnow()
        }
        
        if dimensions:
            metric_data["Dimensions"] = [
                {"Name": k, "Value": v} for k, v in dimensions.items()
            ]
        
        cloudwatch.put_metric_data(
            Namespace="CAESAR/AgentCleanup",
            MetricData=[metric_data]
        )
    except Exception as e:
        # Don't fail the function if metrics fail
        logger.warning(f"Failed to emit metric {metric_name}: {str(e)}")


@tracer.capture_method
def get_agent_metadata(agent_id: str) -> Dict[str, Any]:
    """Get agent metadata from DynamoDB."""
    table = dynamodb.Table(AGENTS_TABLE_NAME)
    
    try:
        response = table.get_item(Key={"agentId": agent_id})
        if "Item" not in response:
            logger.warning(f"Agent {agent_id} not found in DynamoDB")
            return {}
        return response["Item"]
    except Exception as e:
        logger.error(f"Failed to get agent metadata: {str(e)}", exc_info=True)
        return {}


@tracer.capture_method
def delete_iam_role(agent_id: str) -> bool:
    """Delete IAM role and detach policies."""
    role_name = f"agent-{agent_id}-execution"
    
    try:
        # Detach managed policies
        try:
            attached_policies = iam_client.list_attached_role_policies(RoleName=role_name)
            for policy in attached_policies.get("AttachedPolicies", []):
                iam_client.detach_role_policy(
                    RoleName=role_name,
                    PolicyArn=policy["PolicyArn"]
                )
                logger.info(f"Detached policy {policy['PolicyArn']} from role {role_name}")
        except Exception as e:
            logger.warning(f"Failed to detach policies: {str(e)}")
        
        # Delete inline policies
        try:
            inline_policies = iam_client.list_role_policies(RoleName=role_name)
            for policy_name in inline_policies.get("PolicyNames", []):
                iam_client.delete_role_policy(
                    RoleName=role_name,
                    PolicyName=policy_name
                )
                logger.info(f"Deleted inline policy {policy_name} from role {role_name}")
        except Exception as e:
            logger.warning(f"Failed to delete inline policies: {str(e)}")
        
        # Delete role
        iam_client.delete_role(RoleName=role_name)
        logger.info(f"Deleted IAM role: {role_name}")
        return True
    
    except iam_client.exceptions.NoSuchEntityException:
        logger.info(f"IAM role not found: {role_name}")
        return True
    except Exception as e:
        logger.error(f"Failed to delete IAM role: {str(e)}", exc_info=True)
        return False


@tracer.capture_method
def delete_s3_files(agent_id: str, user_id: str) -> Dict[str, bool]:
    """Delete S3 files for the agent in BOTH regions."""
    # Correct path: agents/{userId}/{agentId}/
    prefix = f"agents/{user_id}/{agent_id}/"
    results = {}
    
    # Delete from source bucket (ap-northeast-2)
    if SOURCE_BUCKET_NAME:
        try:
            s3_source = boto3.client("s3", region_name=SOURCE_REGION)
            paginator = s3_source.get_paginator("list_objects_v2")
            pages = paginator.paginate(Bucket=SOURCE_BUCKET_NAME, Prefix=prefix)
            
            objects_to_delete = []
            for page in pages:
                if "Contents" in page:
                    objects_to_delete.extend([{"Key": obj["Key"]} for obj in page["Contents"]])
            
            if objects_to_delete:
                for i in range(0, len(objects_to_delete), 1000):
                    batch = objects_to_delete[i:i + 1000]
                    s3_source.delete_objects(
                        Bucket=SOURCE_BUCKET_NAME,
                        Delete={"Objects": batch}
                    )
                logger.info(f"Deleted {len(objects_to_delete)} objects from source bucket (ap-northeast-2)")
                results["source"] = True
            else:
                logger.info(f"No objects found in source bucket for agent {agent_id}")
                results["source"] = True
        except Exception as e:
            logger.error(f"Failed to delete from source bucket: {str(e)}", exc_info=True)
            results["source"] = False
    else:
        logger.warning("SOURCE_BUCKET_NAME not configured")
        results["source"] = True
    
    # Delete from target bucket (us-west-2)
    if TARGET_BUCKET_NAME:
        try:
            s3_target = boto3.client("s3", region_name=AGENTCORE_REGION)
            paginator = s3_target.get_paginator("list_objects_v2")
            pages = paginator.paginate(Bucket=TARGET_BUCKET_NAME, Prefix=prefix)
            
            objects_to_delete = []
            for page in pages:
                if "Contents" in page:
                    objects_to_delete.extend([{"Key": obj["Key"]} for obj in page["Contents"]])
            
            if objects_to_delete:
                for i in range(0, len(objects_to_delete), 1000):
                    batch = objects_to_delete[i:i + 1000]
                    s3_target.delete_objects(
                        Bucket=TARGET_BUCKET_NAME,
                        Delete={"Objects": batch}
                    )
                logger.info(f"Deleted {len(objects_to_delete)} objects from target bucket (us-west-2)")
                results["target"] = True
            else:
                logger.info(f"No objects found in target bucket for agent {agent_id}")
                results["target"] = True
        except Exception as e:
            logger.error(f"Failed to delete from target bucket: {str(e)}", exc_info=True)
            results["target"] = False
    else:
        logger.warning("TARGET_BUCKET_NAME not configured")
        results["target"] = True
    
    return results


@tracer.capture_method
def delete_agentcore_runtime(agent_runtime_id: str) -> bool:
    """Delete AgentCore Runtime."""
    if not agent_runtime_id:
        logger.info("No AgentCore Runtime ID provided, skipping")
        return True
    
    try:
        agentcore_client.delete_agent_runtime(agentRuntimeId=agent_runtime_id)
        logger.info(f"Deleted AgentCore Runtime: {agent_runtime_id}")
        return True
    except agentcore_client.exceptions.ResourceNotFoundException:
        logger.info(f"AgentCore Runtime not found: {agent_runtime_id}")
        return True
    except Exception as e:
        logger.error(f"Failed to delete AgentCore Runtime: {str(e)}", exc_info=True)
        return False


@tracer.capture_method
def delete_ecr_repository(agent_name: str) -> bool:
    """Delete ECR repository for the agent (agentName-based)."""
    # Sanitize agent name for ECR repository name
    sanitized_name = agent_name.lower().replace("_", "-").replace(" ", "-")
    repository_name = f"bedrock-agentcore-{sanitized_name}"
    
    try:
        ecr_client.delete_repository(
            repositoryName=repository_name,
            force=True  # Delete even if images exist
        )
        logger.info(f"Deleted ECR repository: {repository_name}")
        return True
    except ecr_client.exceptions.RepositoryNotFoundException:
        logger.info(f"ECR repository not found: {repository_name}")
        return True
    except ClientError as e:
        logger.error(f"Failed to delete ECR repository: {str(e)}", exc_info=True)
        return False


@tracer.capture_method
def delete_dynamodb_record(agent_id: str) -> bool:
    """Delete agent record from DynamoDB."""
    table = dynamodb.Table(AGENTS_TABLE_NAME)
    
    try:
        table.delete_item(Key={"agentId": agent_id})
        logger.info(f"Deleted DynamoDB record for agent: {agent_id}")
        return True
    except Exception as e:
        logger.error(f"Failed to delete DynamoDB record: {str(e)}", exc_info=True)
        return False


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to cleanup all agent resources.
    
    Expected input:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id"
    }
    
    Output:
    {
        "agentId": "uuid",
        "success": true,
        "deletedResources": {
            "gateway_target": true,
            "runtime_mapping": true,
            "agentcore_runtime": true,
            "iam_role": true,
            "s3_source": true,
            "s3_target": true,
            "ecr": true,
            "dynamodb": true
        }
    }
    """
    logger.info("Cleaning up agent resources", extra={"event": event})
    
    agent_id = event.get("agentId")
    user_id = event.get("userId")
    
    if not agent_id:
        raise ValueError("agentId is required")
    
    # Get agent metadata to find runtime ID, deployment type, and target ID
    metadata = get_agent_metadata(agent_id)
    agent_runtime_id = metadata.get("agentRuntimeId")
    deployment_type = metadata.get("deploymentType", "direct_code")
    agent_name = metadata.get("agentName", "")
    target_id = metadata.get("targetId")  # Gateway target ID
    
    # If userId not provided, get from metadata
    if not user_id:
        user_id = metadata.get("userId")
    
    # Initialize results
    results = {}
    
    # Step 1: Delete Gateway target (if exists)
    if target_id and agent_name:
        gateway_result = delete_gateway_target(target_id, agent_name)
        results["gateway_target"] = gateway_result.get("success", False)
        if not gateway_result.get("success"):
            logger.warning(f"Gateway target deletion failed: {gateway_result.get('error')}")
    else:
        logger.info("No target_id or agent_name, skipping Gateway target deletion")
        results["gateway_target"] = True  # Not applicable
    
    # Step 2: Delete runtime mapping from DynamoDB
    if agent_name:
        mapping_result = delete_runtime_mapping(agent_name)
        results["runtime_mapping"] = mapping_result.get("success", False)
        if not mapping_result.get("success"):
            logger.warning(f"Runtime mapping deletion failed: {mapping_result.get('error')}")
    else:
        logger.info("No agent_name, skipping runtime mapping deletion")
        results["runtime_mapping"] = True  # Not applicable
    
    # Step 3: Delete AgentCore Runtime
    if agent_runtime_id:
        results["agentcore_runtime"] = delete_agentcore_runtime(agent_runtime_id)
    else:
        logger.info("No agent_runtime_id, skipping AgentCore Runtime deletion")
        results["agentcore_runtime"] = True  # Not applicable
    
    # Step 4: Delete IAM role
    results["iam_role"] = delete_iam_role(agent_id)
    
    # Step 5: Delete S3 files (both regions)
    s3_results = delete_s3_files(agent_id, user_id) if user_id else {"source": True, "target": True}
    results["s3_source"] = s3_results.get("source", False)
    results["s3_target"] = s3_results.get("target", False)
    
    # Step 6: Delete ECR repository (for container deployments)
    if deployment_type == "container" and agent_name:
        results["ecr"] = delete_ecr_repository(agent_name)
    else:
        results["ecr"] = True  # Not applicable for direct_code deployments
    
    # Step 7: Delete DynamoDB record (LAST - after all other resources are cleaned up)
    # This ensures agent metadata is available throughout the cleanup process
    results["dynamodb"] = delete_dynamodb_record(agent_id)
    
    success = all(results.values())
    
    logger.info(f"Cleanup completed for agent {agent_id}: {results}")
    
    # Emit overall success/failure metric
    if success:
        emit_metric("CleanupSuccess", 1)
    else:
        emit_metric("CleanupPartialSuccess", 1)
    
    return {
        "agentId": agent_id,
        "userId": user_id,
        "success": success,
        "deletedResources": results
    }
