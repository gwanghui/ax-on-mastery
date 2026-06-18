"""
Supervisor Agent Deployer - onEvent Handler

This handler starts the deployment workflow and returns immediately.
The isComplete handler will poll for completion.
"""

import os
import json
import zipfile
import tempfile
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

# Environment variables
GATEWAY_MCP_URL = os.environ["GATEWAY_MCP_URL"]
AGENTS_TABLE_NAME = os.environ["AGENTS_TABLE_NAME"]
ARTIFACTS_BUCKET_NAME = os.environ["ARTIFACTS_BUCKET_NAME"]
AGENT_NAME = os.environ.get("AGENT_NAME", "supervisor_agent")
SUPERVISOR_ASSET_BUCKET = os.environ["SUPERVISOR_ASSET_BUCKET"]
SUPERVISOR_ASSET_KEY = os.environ["SUPERVISOR_ASSET_KEY"]
DEPLOYMENT_STATE_MACHINE_ARN = os.environ["DEPLOYMENT_STATE_MACHINE_ARN"]

# AWS clients
dynamodb = boto3.resource("dynamodb")
s3_client = boto3.client("s3")
sfn_client = boto3.client("stepfunctions")


@tracer.capture_method
def download_and_repackage_supervisor(work_dir: Path) -> Path:
    """Download supervisor agent from S3 Asset and repackage as deployment ZIP."""
    logger.info(f"Downloading supervisor asset from s3://{SUPERVISOR_ASSET_BUCKET}/{SUPERVISOR_ASSET_KEY}")
    
    asset_zip_path = work_dir / "asset.zip"
    s3_client.download_file(SUPERVISOR_ASSET_BUCKET, SUPERVISOR_ASSET_KEY, str(asset_zip_path))
    
    extract_dir = work_dir / "extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)
    
    with zipfile.ZipFile(asset_zip_path, "r") as zipf:
        zipf.extractall(extract_dir)
    
    deployment_zip_path = work_dir / f"{AGENT_NAME}.zip"
    
    with zipfile.ZipFile(deployment_zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for file_path in extract_dir.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(extract_dir)
                zipf.write(file_path, arcname)
    
    logger.info(f"Created deployment ZIP: {deployment_zip_path.stat().st_size} bytes")
    
    return deployment_zip_path


@tracer.capture_method
def upload_to_artifacts_bucket(zip_path: Path, user_id: str, agent_id: str) -> str:
    """Upload supervisor agent ZIP to artifacts bucket."""
    s3_key = f"agents/{user_id}/{agent_id}/source.zip"
    
    logger.info(f"Uploading to s3://{ARTIFACTS_BUCKET_NAME}/{s3_key}")
    
    s3_client.upload_file(
        str(zip_path),
        ARTIFACTS_BUCKET_NAME,
        s3_key,
        ExtraArgs={
            "Metadata": {
                "agent-name": AGENT_NAME,
                "user-id": user_id,
                "agent-id": agent_id,
                "deployment-type": "system",
            }
        }
    )
    
    return s3_key


@tracer.capture_method
def create_agent_record(user_id: str, s3_key: str) -> str:
    """Create initial agent record in DynamoDB."""
    import uuid
    
    agent_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    table = dynamodb.Table(AGENTS_TABLE_NAME)
    
    item = {
        "agentId": agent_id,
        "userId": user_id,
        "agentName": AGENT_NAME,
        "description": "Orchestrates multiple specialist agents via Gateway MCP",
        "s3Key": s3_key,
        "s3Bucket": ARTIFACTS_BUCKET_NAME,
        "deploymentStatus": "DEPLOYING",
        "isSystemAgent": True,
        "gatewayUrl": GATEWAY_MCP_URL,
        "createdAt": timestamp,
        "updatedAt": timestamp,
    }
    
    table.put_item(Item=item)
    logger.info(f"Created agent record: {agent_id}")
    
    return agent_id


@tracer.capture_method
def wait_for_eventbridge_trigger(agent_id: str, s3_key: str) -> str:
    """
    Wait for EventBridge to trigger deployment workflow.
    
    EventBridge rule automatically triggers Step Functions when source.zip is uploaded.
    We don't manually trigger to avoid duplicate executions.
    
    Returns a placeholder execution ARN that will be replaced by the actual one.
    """
    logger.info(f"S3 upload complete: s3://{ARTIFACTS_BUCKET_NAME}/{s3_key}")
    logger.info("EventBridge will automatically trigger deployment workflow")
    logger.info("Deployment will be tracked via agent deploymentStatus in DynamoDB")
    
    # Return placeholder - isComplete handler will check agent status instead
    return f"eventbridge-triggered-{agent_id}"


@tracer.capture_method
def delete_supervisor_agent(agent_id: str):
    """Delete supervisor agent runtime from AgentCore."""
    logger.info(f"Deleting supervisor agent runtime: {agent_id}")
    
    table = dynamodb.Table(AGENTS_TABLE_NAME)
    
    try:
        # Get agent record to find runtimeId
        response = table.get_item(Key={"agentId": agent_id})
        
        if "Item" not in response:
            logger.warning(f"Agent not found in DynamoDB: {agent_id}")
            return
        
        agent_item = response["Item"]
        runtime_id = agent_item.get("runtimeId")
        
        if not runtime_id:
            logger.warning(f"No runtimeId found for agent: {agent_id}")
            # Mark as deleted anyway
            table.update_item(
                Key={"agentId": agent_id},
                UpdateExpression="SET deploymentStatus = :status",
                ExpressionAttributeValues={":status": "DELETED"},
            )
            return
        
        # Delete AgentCore Runtime
        logger.info(f"Deleting AgentCore Runtime: {runtime_id}")
        agentcore_client = boto3.client("bedrock-agentcore-control")
        
        agentcore_client.delete_agent_runtime(
            agentRuntimeId=runtime_id
        )
        
        logger.info(f"AgentCore Runtime deletion initiated: {runtime_id}")
        
        # Update DynamoDB status to DELETING
        table.update_item(
            Key={"agentId": agent_id},
            UpdateExpression="SET deploymentStatus = :status, updatedAt = :updated",
            ExpressionAttributeValues={
                ":status": "DELETING",
                ":updated": datetime.utcnow().isoformat() + "Z",
            },
        )
        
    except Exception as e:
        logger.error(f"Error deleting supervisor agent: {e}", exc_info=True)
        # Mark as failed
        try:
            table.update_item(
                Key={"agentId": agent_id},
                UpdateExpression="SET deploymentStatus = :status",
                ExpressionAttributeValues={":status": "DELETE_FAILED"},
            )
        except:
            pass
        raise


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    onEvent handler - starts deployment and returns immediately.
    
    Returns:
        Response with PhysicalResourceId and Data for isComplete handler
    """
    logger.info(f"Received event: {json.dumps(event)}")
    
    request_type = event["RequestType"]
    user_id = "system"
    
    try:
        if request_type == "Create":
            logger.info("Creating supervisor agent")
            
            with tempfile.TemporaryDirectory() as temp_dir:
                work_dir = Path(temp_dir)
                
                # Download and repackage supervisor agent
                deployment_zip = download_and_repackage_supervisor(work_dir)
                
                # Create agent record first to get agent_id
                agent_id = create_agent_record(user_id, "")  # Temporary empty s3_key
                
                # Upload to artifacts bucket with correct path format
                s3_key = upload_to_artifacts_bucket(deployment_zip, user_id, agent_id)
                
                # Update agent record with correct s3_key
                table = dynamodb.Table(AGENTS_TABLE_NAME)
                table.update_item(
                    Key={"agentId": agent_id},
                    UpdateExpression="SET s3Key = :s3Key",
                    ExpressionAttributeValues={":s3Key": s3_key},
                )
                
                # Wait for EventBridge to trigger deployment (no manual trigger)
                execution_arn = wait_for_eventbridge_trigger(agent_id, s3_key)
                
                # Return immediately - isComplete will poll for completion
                return {
                    "PhysicalResourceId": agent_id,
                    "Data": {
                        "AgentId": agent_id,
                        "ExecutionArn": execution_arn,
                    },
                }
        
        elif request_type == "Update":
            logger.info("Updating supervisor agent")
            
            physical_resource_id = event.get("PhysicalResourceId")
            old_properties = event.get("OldResourceProperties", {})
            new_properties = event.get("ResourceProperties", {})
            
            # Check if code or configuration changed
            code_changed = (
                old_properties.get("Version") != new_properties.get("Version")
            )
            
            if not code_changed:
                logger.info("No code changes detected, skipping update")
                return {
                    "PhysicalResourceId": physical_resource_id,
                    "Data": {
                        "AgentId": physical_resource_id,
                    },
                }
            
            logger.info("Code changes detected, updating supervisor agent")
            
            with tempfile.TemporaryDirectory() as temp_dir:
                work_dir = Path(temp_dir)
                
                # Download and repackage new supervisor agent code
                deployment_zip = download_and_repackage_supervisor(work_dir)
                
                # Get existing agent record
                table = dynamodb.Table(AGENTS_TABLE_NAME)
                response = table.get_item(Key={"agentId": physical_resource_id})
                
                if "Item" not in response:
                    raise Exception(f"Agent not found: {physical_resource_id}")
                
                agent_item = response["Item"]
                user_id = agent_item.get("userId", "system")
                
                # Upload new version to S3 (same path, new content)
                s3_key = upload_to_artifacts_bucket(deployment_zip, user_id, physical_resource_id)
                
                # Update agent record deploymentStatus to DEPLOYING
                table.update_item(
                    Key={"agentId": physical_resource_id},
                    UpdateExpression="SET deploymentStatus = :status, s3Key = :s3Key, updatedAt = :updated",
                    ExpressionAttributeValues={
                        ":status": "DEPLOYING",
                        ":s3Key": s3_key,
                        ":updated": datetime.utcnow().isoformat() + "Z",
                    },
                )
                
                # Wait for EventBridge to trigger deployment (no manual trigger)
                execution_arn = wait_for_eventbridge_trigger(physical_resource_id, s3_key)
                
                # Return same PhysicalResourceId (in-place update)
                return {
                    "PhysicalResourceId": physical_resource_id,
                    "Data": {
                        "AgentId": physical_resource_id,
                        "ExecutionArn": execution_arn,
                    },
                }
        
        elif request_type == "Delete":
            logger.info("Deleting supervisor agent")
            
            physical_resource_id = event.get("PhysicalResourceId")
            if physical_resource_id:
                delete_supervisor_agent(physical_resource_id)
            
            return {
                "PhysicalResourceId": physical_resource_id or "deleted",
            }
        
        else:
            raise Exception(f"Unknown request type: {request_type}")
    
    except Exception as e:
        logger.exception("Error handling onEvent request")
        raise
