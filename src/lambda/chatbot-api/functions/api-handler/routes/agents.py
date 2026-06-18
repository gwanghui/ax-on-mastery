import os
import uuid
import json
from datetime import datetime
from typing import Any

import genai_core.agents
import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler.appsync import Router
from genai_core.auth import UserPermissions

tracer = Tracer()
router = Router()
logger = Logger()
permissions = UserPermissions(router)

# Environment variables (must be defined before using them)
AGENTS_TABLE_NAME = os.environ.get("AGENTS_TABLE_NAME", "")
AGENT_ARTIFACTS_BUCKET_NAME = os.environ.get("AGENT_ARTIFACTS_BUCKET_NAME", "")
AGENT_ARTIFACTS_BUCKET_REGION = os.environ.get("AGENT_ARTIFACTS_BUCKET_REGION", "us-west-2")
AGENT_DEPLOYMENT_STATE_MACHINE_ARN = os.environ.get("AGENT_DEPLOYMENT_STATE_MACHINE_ARN", "")
CLEANUP_AGENT_FUNCTION_NAME = os.environ.get("CLEANUP_AGENT_FUNCTION_NAME", "")

# AWS clients
dynamodb = boto3.resource("dynamodb")
# S3 bucket is in us-west-2 for AgentCore compatibility
# CRITICAL: Specify region_name to ensure presigned URLs use regional endpoint
# This prevents HTTP 301 redirects and CORS errors when bucket is in different region
s3_client = boto3.client("s3", region_name=AGENT_ARTIFACTS_BUCKET_REGION)
sfn_client = boto3.client("stepfunctions")
lambda_client = boto3.client("lambda")


@router.resolver(field_name="listAgents")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def list_agents() -> list[dict[str, Any]]:
    """List all agents deployed through this application, excluding system agents."""
    # Only return agents from DynamoDB (agents deployed through this UI)
    # Do not include AgentCore Runtime agents deployed via CLI or other methods
    # Filter out system agents (isSystemAgent: true)
    custom_agents = []
    if AGENTS_TABLE_NAME:
        try:
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            # Filter out system agents at scan level
            response = table.scan(
                FilterExpression="attribute_not_exists(isSystemAgent) OR isSystemAgent = :false",
                ExpressionAttributeValues={":false": False}
            )
            custom_agents = response.get("Items", [])
            
            # Handle pagination
            while "LastEvaluatedKey" in response:
                response = table.scan(
                    ExclusiveStartKey=response["LastEvaluatedKey"],
                    FilterExpression="attribute_not_exists(isSystemAgent) OR isSystemAgent = :false",
                    ExpressionAttributeValues={":false": False}
                )
                custom_agents.extend(response.get("Items", []))
            
            # Map agentVersion to version for GraphQL schema compatibility
            for agent in custom_agents:
                if "agentVersion" in agent:
                    agent["version"] = f"v{agent['agentVersion']}"
                # Ensure activeVersion is set (default to agentVersion if not present)
                if "activeVersion" not in agent and "agentVersion" in agent:
                    agent["activeVersion"] = agent["agentVersion"]
        except Exception as e:
            logger.error(f"Error listing custom agents: {str(e)}")
    
    return custom_agents


@router.resolver(field_name="getAgent")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_agent(agentId: str) -> dict[str, Any] | None:
    """Get a specific agent by ID."""
    if not AGENTS_TABLE_NAME:
        return None
    
    try:
        table = dynamodb.Table(AGENTS_TABLE_NAME)
        response = table.get_item(Key={"agentId": agentId})
        agent = response.get("Item")
        
        # Map agentVersion to version for GraphQL schema compatibility
        if agent and "agentVersion" in agent:
            agent["version"] = f"v{agent['agentVersion']}"
        # Ensure activeVersion is set (default to agentVersion if not present)
        if agent and "activeVersion" not in agent and "agentVersion" in agent:
            agent["activeVersion"] = agent["agentVersion"]
        
        return agent
    except Exception as e:
        logger.error(f"Error getting agent {agentId}: {str(e)}")
        return None


@router.resolver(field_name="getAgentDeploymentStatus")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_agent_deployment_status(agentId: str) -> str | None:
    """Get deployment status of a specific agent."""
    agent = get_agent(agentId)
    return agent.get("deploymentStatus") if agent else None


@router.resolver(field_name="uploadAgent")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def upload_agent(input: dict[str, Any]) -> dict[str, Any]:
    """
    Generate presigned URL for agent upload and initiate deployment.
    
    Args:
        input: {
            agentName: str,
            description: str (optional),
            s3Bucket: str (optional - will use default if not provided),
            s3Key: str (optional - will generate if not provided),
            deploymentType: str (optional - "CODE" or "CONTAINER", defaults to "CODE"),
            dockerfileS3Key: str (optional - S3 key for custom Dockerfile)
        }
    
    Returns:
        {
            agentId: str,
            uploadUrl: str,
            success: bool,
            message: str
        }
    """
    import genai_core.auth
    
    agent_name = input.get("agentName")
    description = input.get("description", "")
    deployment_type = input.get("deploymentType", "direct_code")
    user_id = genai_core.auth.get_user_id(router)
    user_email = genai_core.auth.get_user_email(router)
    
    if not agent_name:
        return {
            "agentId": "",
            "uploadUrl": "",
            "success": False,
            "message": "Agent name is required"
        }
    
    # Validate agent name format for AgentCore compatibility
    # AgentCore Runtime names must match: [a-zA-Z][a-zA-Z0-9_]{0,47}
    # - Start with a letter (a-z, A-Z)
    # - Followed by alphanumeric characters or underscores
    # - Total length: 1-48 characters
    import re
    if not re.match(r'^[a-zA-Z][a-zA-Z0-9_]{0,47}$', agent_name):
        return {
            "agentId": "",
            "uploadUrl": "",
            "success": False,
            "message": "Invalid agent name. Must start with a letter, contain only letters, numbers, and underscores, and be 1-48 characters long."
        }
    
    if not AGENT_ARTIFACTS_BUCKET_NAME:
        return {
            "agentId": "",
            "uploadUrl": "",
            "success": False,
            "message": "Agent deployment not configured"
        }
    
    # Check if agent with same name already exists for this user
    agent_id = None
    agent_version = 1  # Default version for new agents
    
    if AGENTS_TABLE_NAME:
        try:
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            
            # Query GSI to find existing agent with same userId + agentName
            response = table.query(
                IndexName="byUserIdAndAgentName",
                KeyConditionExpression="userId = :userId AND agentName = :agentName",
                ExpressionAttributeValues={
                    ":userId": user_id,
                    ":agentName": agent_name
                },
                Limit=1
            )
            
            if response.get("Items"):
                # Reuse existing agent_id and increment version
                existing_agent = response["Items"][0]
                agent_id = existing_agent["agentId"]
                current_version = existing_agent.get("agentVersion", 0)
                agent_version = current_version + 1
                logger.info(
                    f"✓ Agent version increment - agentName: {agent_name}, "
                    f"agentId: {agent_id}, version: {current_version} -> {agent_version}"
                )
            else:
                logger.info(
                    f"✓ New agent creation - agentName: {agent_name}, "
                    f"will generate new agentId with version 1"
                )
        except Exception as e:
            logger.warning(f"Failed to check for existing agent: {str(e)}")
            # Continue with new agent_id generation if query fails
    
    # Generate new agent ID if not found (replace hyphens with underscores for AgentCore compatibility)
    # UUID format: xxxxxxxx_xxxx_xxxx_xxxx_xxxxxxxxxxxx
    if not agent_id:
        agent_id = str(uuid.uuid4()).replace('-', '_')
        logger.info(
            f"✓ Generated new agentId: {agent_id} for agentName: {agent_name}, "
            f"version: {agent_version}"
        )
    
    # Generate S3 key
    s3_key = f"agents/{user_id}/{agent_id}/source.zip"
    
    try:
        # Generate presigned POST URL for upload
        presigned_post = s3_client.generate_presigned_post(
            Bucket=AGENT_ARTIFACTS_BUCKET_NAME,
            Key=s3_key,
            Fields={
                "Content-Type": "application/zip"
            },
            Conditions=[
                {"Content-Type": "application/zip"},
                ["content-length-range", 1, 200 * 1024 * 1024]  # 1 byte to 200MB
            ],
            ExpiresIn=3600  # 1 hour
        )
        
        # CRITICAL FIX: Replace global endpoint with regional endpoint to avoid HTTP 301 redirects
        # boto3 generates: https://bucket.s3.amazonaws.com/
        # We need: https://bucket.s3.{region}.amazonaws.com/
        if presigned_post and "url" in presigned_post:
            original_url = presigned_post["url"]
            # Replace global endpoint with regional endpoint
            regional_url = original_url.replace(
                f"{AGENT_ARTIFACTS_BUCKET_NAME}.s3.amazonaws.com",
                f"{AGENT_ARTIFACTS_BUCKET_NAME}.s3.{AGENT_ARTIFACTS_BUCKET_REGION}.amazonaws.com"
            )
            presigned_post["url"] = regional_url
            logger.info(f"Converted presigned URL from {original_url} to {regional_url}")
        
        # Create or update record in DynamoDB
        if AGENTS_TABLE_NAME:
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            timestamp = datetime.utcnow().isoformat() + "Z"
            
            # Check if this is an existing agent (reusing agent_id)
            try:
                existing_item = table.get_item(Key={"agentId": agent_id})
                is_update = "Item" in existing_item
            except Exception:
                is_update = False
            
            if is_update:
                # Update existing agent record
                logger.info(
                    f"✓ DynamoDB update - agentId: {agent_id}, agentName: {agent_name}, "
                    f"agentVersion: {agent_version}, status: CREATING"
                )
                
                # Build update expression dynamically to preserve existing description if new one is empty
                update_expression = "SET agentName = :name, deploymentType = :type, " \
                                  "deploymentStatus = :status, s3SourceKey = :key, agentVersion = :version, " \
                                  "activeVersion = :version, updatedAt = :updated"
                expression_values = {
                    ":name": agent_name,
                    ":type": deployment_type,
                    ":status": "CREATING",
                    ":key": s3_key,
                    ":version": agent_version,
                    ":updated": timestamp
                }
                
                # Only update description if provided (preserve existing if empty)
                if description:
                    update_expression += ", description = :desc"
                    expression_values[":desc"] = description
                    logger.info(f"Updating description: {description}")
                else:
                    logger.info("Description not provided, preserving existing description")
                
                table.update_item(
                    Key={"agentId": agent_id},
                    UpdateExpression=update_expression,
                    ExpressionAttributeValues=expression_values
                )
            else:
                # Create new agent record
                logger.info(
                    f"✓ DynamoDB insert - agentId: {agent_id}, agentName: {agent_name}, "
                    f"agentVersion: {agent_version}, status: CREATING"
                )
                item = {
                    "agentId": agent_id,
                    "userId": user_id,
                    "userEmail": user_email or user_id,
                    "agentName": agent_name,
                    "description": description,
                    "deploymentType": deployment_type,
                    "deploymentStatus": "CREATING",
                    "s3SourceKey": s3_key,
                    "agentVersion": agent_version,
                    "activeVersion": agent_version,
                    "createdAt": timestamp,
                    "updatedAt": timestamp,
                    "createdBy": user_id
                }
                
                table.put_item(Item=item)
        
        # Start Step Function execution after upload
        # Note: In production, this should be triggered by S3 event notification
        # For now, we return the presigned URL and the client will trigger deployment
        
        return {
            "agentId": agent_id,
            "uploadUrl": json.dumps(presigned_post),  # Return as JSON string
            "success": True,
            "message": "Upload URL generated successfully. Upload your agent zip file and then trigger deployment."
        }
    
    except Exception as e:
        logger.error(f"Error generating upload URL: {str(e)}", exc_info=True)
        return {
            "agentId": agent_id,
            "uploadUrl": "",
            "success": False,
            "message": f"Failed to generate upload URL: {str(e)}"
        }


@router.resolver(field_name="updateAgent")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def update_agent(input: dict[str, Any]) -> dict[str, Any]:
    """Update an existing agent (triggers redeployment)."""
    import genai_core.auth
    
    agent_id = input.get("agentId")
    agent_name = input.get("agentName")
    description = input.get("description")
    user_id = genai_core.auth.get_user_id(router)
    
    if not agent_id:
        raise ValueError("Agent ID is required")
    
    if not AGENTS_TABLE_NAME:
        raise ValueError("Agent deployment not configured")
    
    try:
        table = dynamodb.Table(AGENTS_TABLE_NAME)
        
        # Build update expression
        update_expression = "SET updatedAt = :updated_at"
        expression_values = {
            ":updated_at": datetime.utcnow().isoformat() + "Z"
        }
        
        if agent_name:
            update_expression += ", agentName = :agent_name"
            expression_values[":agent_name"] = agent_name
        
        if description is not None:
            update_expression += ", description = :description"
            expression_values[":description"] = description
        
        # Update DynamoDB
        response = table.update_item(
            Key={"agentId": agent_id},
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW"
        )
        
        return response.get("Attributes", {})
    
    except Exception as e:
        logger.error(f"Error updating agent {agent_id}: {str(e)}", exc_info=True)
        raise


@router.resolver(field_name="listAgentVersions")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def list_agent_versions(agentId: str) -> list[dict[str, Any]]:
    """
    List all versions of a specific agent.
    For container deployments, version history is maintained in ECR image tags.
    For all types, generates version entries from v1 to current agentVersion.
    """
    if not AGENTS_TABLE_NAME:
        return []
    
    try:
        table = dynamodb.Table(AGENTS_TABLE_NAME)
        
        # Get agent metadata
        response = table.get_item(Key={"agentId": agentId})
        if "Item" not in response:
            return []
        
        agent = response["Item"]
        current_version = int(agent.get("agentVersion", 1))
        active_version = int(agent.get("activeVersion", current_version))
        agent_name = agent.get("agentName", "")
        deployment_type = agent.get("deploymentType", "direct_code")
        
        versions = []
        ecr_versions = {}
        
        # For container deployments, try to get version metadata from ECR
        if deployment_type == "container" and agent_name:
            ecr_client = boto3.client("ecr", region_name="us-west-2")
            
            # Try agent_id based repo name first (used by build-agent-package)
            repo_name = f"bedrock-agentcore-{agentId}"
            
            try:
                ecr_response = ecr_client.describe_images(
                    repositoryName=repo_name,
                    filter={"tagStatus": "TAGGED"}
                )
                
                for image in ecr_response.get("imageDetails", []):
                    for tag in image.get("imageTags", []):
                        if tag.startswith("v") and tag[1:].isdigit():
                            version_num = int(tag[1:])
                            ecr_versions[version_num] = {
                                "imagePushedAt": image.get("imagePushedAt"),
                                "imageTag": tag,
                                "repoName": repo_name,
                            }
                
            except ecr_client.exceptions.RepositoryNotFoundException:
                # Fallback: try agent_name based repo name (keep underscores as-is)
                repo_name = f"bedrock-agentcore-{agent_name}"
                try:
                    ecr_response = ecr_client.describe_images(
                        repositoryName=repo_name,
                        filter={"tagStatus": "TAGGED"}
                    )
                    for image in ecr_response.get("imageDetails", []):
                        for tag in image.get("imageTags", []):
                            if tag.startswith("v") and tag[1:].isdigit():
                                version_num = int(tag[1:])
                                ecr_versions[version_num] = {
                                    "imagePushedAt": image.get("imagePushedAt"),
                                    "imageTag": tag,
                                    "repoName": repo_name,
                                }
                except Exception:
                    logger.warning(f"ECR repository not found: {repo_name}")
            except Exception as e:
                logger.error(f"Error listing ECR images: {str(e)}")
        
        # Build version list from v1 to current version
        for v in range(1, current_version + 1):
            ecr_info = ecr_versions.get(v)
            created_at = agent.get("createdAt")
            if ecr_info and ecr_info.get("imagePushedAt"):
                created_at = ecr_info["imagePushedAt"].isoformat() + "Z"
            
            version_entry = {
                "agentId": agentId,
                "agentVersion": v,
                "version": f"v{v}",
                "isActive": v == active_version,
                "imageTag": f"v{v}",
                "containerImageUri": agent.get("containerImageUri"),
                "deploymentStatus": agent.get("deploymentStatus") if v == current_version else "ACTIVE",
                "createdAt": created_at,
                "updatedAt": agent.get("updatedAt") if v == current_version else created_at,
            }
            versions.append(version_entry)
        
        # Sort by version descending
        versions.sort(key=lambda x: x["agentVersion"], reverse=True)
        
        return versions
    
    except Exception as e:
        logger.error(f"Error listing agent versions for {agentId}: {str(e)}")
        return []


@router.resolver(field_name="deleteAgent")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def delete_agent(agentId: str) -> bool:
    """Delete an agent and its resources by invoking cleanup Lambda."""
    import genai_core.auth
    
    if not AGENTS_TABLE_NAME:
        return False
    
    try:
        # Get agent details
        agent = get_agent(agentId)
        if not agent:
            logger.warning(f"Agent {agentId} not found")
            return False
        
        # Prevent deletion of system agents
        if agent.get("isSystemAgent", False):
            logger.error(f"Cannot delete system agent: {agentId}")
            raise Exception("Cannot delete system agent")
        
        # 소유자 또는 admin만 삭제 가능
        current_user_id = genai_core.auth.get_user_id(router)
        user_roles = genai_core.auth.get_user_roles(router) or []
        is_admin = "admin" in user_roles
        is_owner = (agent.get("userId") == current_user_id)
        if not is_admin and not is_owner:
            raise Exception("Only the owner or admin can delete this agent")
        
        # Prevent deletion if agent is used by any team
        runtime_arn = agent.get("agentRuntimeArn", "")
        if runtime_arn:
            tm = get_team_manager()
            if tm.teams_table:
                teams = tm.teams_table.scan().get("Items", [])
                referencing = [t["teamName"] for t in teams
                              if runtime_arn in (t.get("agentArns") or [])]
                if referencing:
                    raise Exception(
                        f"Cannot delete: agent is used by teams: {', '.join(referencing)}"
                    )
        
        user_id = agent.get("userId", genai_core.auth.get_user_id(router))
        
        # Get cleanup Lambda function name from environment
        cleanup_function_name = os.environ.get("CLEANUP_AGENT_FUNCTION_NAME")
        if not cleanup_function_name:
            logger.error("CLEANUP_AGENT_FUNCTION_NAME not configured")
            return False
        
        # Invoke cleanup Lambda
        
        payload = {
            "agentId": agentId,
            "userId": user_id
        }
        
        response = lambda_client.invoke(
            FunctionName=cleanup_function_name,
            InvocationType="RequestResponse",
            Payload=json.dumps(payload)
        )
        
        # Parse response
        response_payload = json.loads(response["Payload"].read())
        
        if response_payload.get("success"):
            logger.info(f"Successfully deleted agent {agentId}")
            
            # 카탈로그에서도 연동 레코드 삭제
            try:
                tm = get_team_manager()
                if tm.catalog_table:
                    # agentCoreAgentId로 카탈로그 레코드 찾기
                    response_cat = tm.catalog_table.scan(
                        FilterExpression="agentCoreAgentId = :aid",
                        ExpressionAttributeValues={":aid": agentId},
                    )
                    for item in response_cat.get("Items", []):
                        tm.delete_agent_card(
                            item["agentCardId"],
                            user_id=current_user_id,
                            user_role="admin" if is_admin else "user",
                            force=True,
                        )
                        logger.info(f"Cleaned up catalog entry: {item['agentCardId']}")
            except Exception as cat_err:
                logger.warning(f"Failed to cleanup catalog for agent {agentId}: {cat_err}")
            
            return True
        else:
            logger.error(f"Failed to delete agent {agentId}: {response_payload}")
            return False
    
    except Exception as e:
        logger.error(f"Error deleting agent {agentId}: {str(e)}", exc_info=True)
        return False


# ========================================================================
# Agent IDE - Source Code Management
# ========================================================================

@router.resolver(field_name="saveAgentSource")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE]
)
def save_agent_source(input: dict[str, Any]) -> dict[str, Any]:
    """Save agent source files to S3 for the Agent IDE."""
    import genai_core.auth

    user_id = genai_core.auth.get_user_id(router)
    agent_id = input.get("agentId")
    agent_name = input.get("agentName", "")
    description = input.get("description", "")
    framework = input.get("framework", "strands")
    entrypoint_file = input.get("entrypointFile", "agent.py")
    files = input.get("files", [])

    if not agent_name:
        return {
            "agentId": "",
            "success": False,
            "message": "Agent name is required",
        }

    if not files:
        return {
            "agentId": "",
            "success": False,
            "message": "At least one file is required",
        }

    # Generate agent ID if not provided (new project)
    if not agent_id:
        agent_id = str(uuid.uuid4()).replace("-", "_")

    timestamp = datetime.utcnow().isoformat() + "Z"
    s3_source_prefix = f"agent-sources/{user_id}/{agent_id}"

    try:
        # Save each file to S3
        for file_entry in files:
            file_path = file_entry.get("path", "")
            file_content = file_entry.get("content", "")
            if not file_path:
                continue

            s3_key = f"{s3_source_prefix}/{file_path}"
            s3_client.put_object(
                Bucket=AGENT_ARTIFACTS_BUCKET_NAME,
                Key=s3_key,
                Body=file_content.encode("utf-8"),
                ContentType="text/plain",
            )

        # Save project metadata to S3
        metadata = {
            "agentId": agent_id,
            "agentName": agent_name,
            "description": description,
            "framework": framework,
            "entrypointFile": entrypoint_file,
            "files": [
                {"path": f["path"], "language": f.get("language", "py")}
                for f in files
            ],
            "updatedAt": timestamp,
            "userId": user_id,
        }
        s3_client.put_object(
            Bucket=AGENT_ARTIFACTS_BUCKET_NAME,
            Key=f"{s3_source_prefix}/_metadata.json",
            Body=json.dumps(metadata).encode("utf-8"),
            ContentType="application/json",
        )

        # Upsert DynamoDB record so the agent appears in the Agents list
        if AGENTS_TABLE_NAME:
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            try:
                existing = table.get_item(Key={"agentId": agent_id})
                if "Item" in existing:
                    table.update_item(
                        Key={"agentId": agent_id},
                        UpdateExpression=(
                            "SET agentName = :name, description = :desc, "
                            "entrypointFile = :entry, updatedAt = :ts"
                        ),
                        ExpressionAttributeValues={
                            ":name": agent_name,
                            ":desc": description,
                            ":entry": entrypoint_file,
                            ":ts": timestamp,
                        },
                    )
                else:
                    table.put_item(
                        Item={
                            "agentId": agent_id,
                            "userId": user_id,
                            "agentName": agent_name,
                            "description": description,
                            "deploymentType": "direct_code",
                            "deploymentStatus": "DRAFT",
                            "entrypointFile": entrypoint_file,
                            "s3SourceKey": f"{s3_source_prefix}/",
                            "agentVersion": 0,
                            "activeVersion": 0,
                            "createdAt": timestamp,
                            "updatedAt": timestamp,
                            "createdBy": user_id,
                        }
                    )
            except Exception as e:
                logger.warning(f"DynamoDB upsert failed (non-fatal): {str(e)}")

        logger.info(
            f"Saved agent source: agentId={agent_id}, "
            f"files={[f['path'] for f in files]}"
        )

        return {
            "agentId": agent_id,
            "success": True,
            "message": f"Saved {len(files)} file(s) successfully",
            "fileCount": len(files),
            "updatedAt": timestamp,
        }

    except Exception as e:
        logger.error(f"Error saving agent source: {str(e)}", exc_info=True)
        return {
            "agentId": agent_id or "",
            "success": False,
            "message": f"Failed to save: {str(e)}",
        }


@router.resolver(field_name="getAgentSource")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE]
)
def get_agent_source(agentId: str) -> dict[str, Any] | None:
    """Load agent source files from S3 for the Agent IDE."""
    import genai_core.auth

    user_id = genai_core.auth.get_user_id(router)

    if not AGENT_ARTIFACTS_BUCKET_NAME:
        return None

    # Try to find metadata
    s3_source_prefix = f"agent-sources/{user_id}/{agentId}"
    metadata_key = f"{s3_source_prefix}/_metadata.json"

    try:
        metadata_obj = s3_client.get_object(
            Bucket=AGENT_ARTIFACTS_BUCKET_NAME, Key=metadata_key
        )
        metadata = json.loads(metadata_obj["Body"].read().decode("utf-8"))
    except s3_client.exceptions.NoSuchKey:
        logger.info(f"No agent source found for agentId={agentId}")
        return None
    except Exception as e:
        logger.error(f"Error reading metadata: {str(e)}")
        return None

    # Load each file's content
    files = []
    for file_meta in metadata.get("files", []):
        file_path = file_meta["path"]
        s3_key = f"{s3_source_prefix}/{file_path}"
        try:
            file_obj = s3_client.get_object(
                Bucket=AGENT_ARTIFACTS_BUCKET_NAME, Key=s3_key
            )
            content = file_obj["Body"].read().decode("utf-8")
            files.append(
                {
                    "path": file_path,
                    "content": content,
                    "language": file_meta.get("language", "py"),
                }
            )
        except Exception as e:
            logger.warning(f"Could not read file {s3_key}: {str(e)}")
            files.append(
                {
                    "path": file_path,
                    "content": f"# Error loading file: {str(e)}",
                    "language": file_meta.get("language", "py"),
                }
            )

    return {
        "agentId": agentId,
        "agentName": metadata.get("agentName", ""),
        "description": metadata.get("description", ""),
        "framework": metadata.get("framework", "strands"),
        "entrypointFile": metadata.get("entrypointFile", "agent.py"),
        "files": files,
        "updatedAt": metadata.get("updatedAt"),
    }


@router.resolver(field_name="deployAgentSource")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE]
)
def deploy_agent_source(input: dict[str, Any]) -> dict[str, Any]:
    """
    Package saved agent source files into a ZIP and trigger deployment.
    This reads files from S3, creates a ZIP archive, and starts the
    deployment pipeline (same as uploadAgent but from saved sources).
    """
    import genai_core.auth
    import io
    import zipfile

    user_id = genai_core.auth.get_user_id(router)
    agent_id = input.get("agentId")

    if not agent_id:
        return {
            "agentId": "",
            "uploadUrl": "",
            "success": False,
            "message": "Agent ID is required",
        }

    if not AGENT_ARTIFACTS_BUCKET_NAME:
        return {
            "agentId": agent_id,
            "uploadUrl": "",
            "success": False,
            "message": "Agent deployment not configured",
        }

    # Load source metadata
    s3_source_prefix = f"agent-sources/{user_id}/{agent_id}"
    metadata_key = f"{s3_source_prefix}/_metadata.json"

    try:
        metadata_obj = s3_client.get_object(
            Bucket=AGENT_ARTIFACTS_BUCKET_NAME, Key=metadata_key
        )
        metadata = json.loads(metadata_obj["Body"].read().decode("utf-8"))
    except Exception as e:
        return {
            "agentId": agent_id,
            "uploadUrl": "",
            "success": False,
            "message": f"Agent source not found. Save first. Error: {str(e)}",
        }

    agent_name = metadata.get("agentName", "")
    description = metadata.get("description", "")
    file_metas = metadata.get("files", [])

    if not agent_name:
        return {
            "agentId": agent_id,
            "uploadUrl": "",
            "success": False,
            "message": "Agent name not found in metadata",
        }

    # Create ZIP archive in memory
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_meta in file_metas:
            file_path = file_meta["path"]
            s3_key = f"{s3_source_prefix}/{file_path}"
            try:
                file_obj = s3_client.get_object(
                    Bucket=AGENT_ARTIFACTS_BUCKET_NAME, Key=s3_key
                )
                content = file_obj["Body"].read()
                zf.writestr(file_path, content)
            except Exception as e:
                logger.warning(f"Skipping file {file_path}: {str(e)}")

    zip_buffer.seek(0)
    zip_bytes = zip_buffer.read()

    # Determine version
    agent_version = 1
    if AGENTS_TABLE_NAME:
        try:
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            resp = table.get_item(Key={"agentId": agent_id})
            if "Item" in resp:
                agent_version = resp["Item"].get("agentVersion", 0) + 1
        except Exception:
            pass

    # Upload ZIP to the deployment path.
    # EventBridge rule watches for "agents/*/source.zip" uploads and
    # automatically triggers the Step Functions deployment workflow.
    deploy_s3_key = f"agents/{user_id}/{agent_id}/source.zip"
    try:
        s3_client.put_object(
            Bucket=AGENT_ARTIFACTS_BUCKET_NAME,
            Key=deploy_s3_key,
            Body=zip_bytes,
            ContentType="application/zip",
        )
        logger.info(
            f"Uploaded source.zip to s3://{AGENT_ARTIFACTS_BUCKET_NAME}/{deploy_s3_key} "
            f"({len(zip_bytes)} bytes). EventBridge will trigger deployment."
        )
    except Exception as e:
        return {
            "agentId": agent_id,
            "uploadUrl": "",
            "success": False,
            "message": f"Failed to upload ZIP: {str(e)}",
        }

    # Update DynamoDB with deployment status
    timestamp = datetime.utcnow().isoformat() + "Z"
    if AGENTS_TABLE_NAME:
        try:
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            table.update_item(
                Key={"agentId": agent_id},
                UpdateExpression=(
                    "SET deploymentStatus = :status, s3SourceKey = :key, "
                    "agentVersion = :ver, activeVersion = :ver, "
                    "updatedAt = :ts, deploymentType = :dtype"
                ),
                ExpressionAttributeValues={
                    ":status": "CREATING",
                    ":key": deploy_s3_key,
                    ":ver": agent_version,
                    ":ts": timestamp,
                    ":dtype": "direct_code",
                },
            )
        except Exception as e:
            logger.warning(f"DynamoDB update failed: {str(e)}")

    return {
        "agentId": agent_id,
        "uploadUrl": "",
        "success": True,
        "message": f"Deployment triggered for {agent_name} v{agent_version}",
    }


# ========================================================================
# Agent Team Resolvers
# ========================================================================

_team_manager = None

def get_team_manager():
    global _team_manager
    if _team_manager is None:
        from services.team_manager import TeamManager
        _team_manager = TeamManager(
            agents_table_name=AGENTS_TABLE_NAME,
        )
    return _team_manager


@router.resolver(field_name="createAgentTeam")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def create_agent_team(input: dict) -> dict:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    user_email = genai_core.auth.get_user_email(router) or user_id
    team_manager = get_team_manager()

    # Resolve agent IDs to runtime ARNs via AgentsTable lookup
    agent_arns = team_manager.resolve_agent_arns(input["agentIds"])

    return team_manager.create_team(
        user_id=user_id,
        agent_arns=agent_arns,
        team_name=input["teamName"],
        description=input.get("description", ""),
        ttl_days=input.get("ttlDays", 30),
        supervisor_model_id=input.get("supervisorModelId"),
        specialist_model_id=input.get("specialistModelId"),
        system_prompt=input.get("systemPrompt"),
        user_email=user_email,
    )


@router.resolver(field_name="listAgentTeams")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def list_agent_teams() -> list:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    team_manager = get_team_manager()
    return team_manager.list_teams(user_id)


@router.resolver(field_name="listAllAgentTeams")
@tracer.capture_method
@permissions.approved_roles([permissions.ADMIN_ROLE])
def list_all_agent_teams() -> list:
    team_manager = get_team_manager()
    return team_manager.list_all_teams()


@router.resolver(field_name="getAgentTeam")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_agent_team(teamId: str) -> dict:
    team_manager = get_team_manager()
    return team_manager.get_team(teamId)


@router.resolver(field_name="deleteAgentTeam")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def delete_agent_team(teamId: str) -> bool:
    team_manager = get_team_manager()
    return team_manager.delete_team(teamId)


@router.resolver(field_name="updateAgentTeamPrompt")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def update_agent_team_prompt(teamId: str, systemPrompt: str) -> dict:
    team_manager = get_team_manager()
    return team_manager.update_team_prompt(teamId, systemPrompt)


@router.resolver(field_name="updateAgentTeamMembers")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def update_agent_team_members(teamId: str, agentIds: list) -> dict:
    team_manager = get_team_manager()
    return team_manager.update_team_members(teamId, agentIds)


@router.resolver(field_name="invokeAgentTeam")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def invoke_agent_team(input: dict) -> dict:
    team_manager = get_team_manager()
    return team_manager.invoke_team(
        team_id=input["teamId"],
        message=input["message"],
        session_id=input.get("sessionId"),
        supervisor_model_id=input.get("supervisorModelId"),
        specialist_model_id=input.get("specialistModelId"),
    )


# ========================================================================
# Agent Catalog Routes
# ========================================================================

@router.resolver(field_name="registerAgentCard")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def register_agent_card(input: dict) -> dict:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    user_email = genai_core.auth.get_user_email(router)
    team_manager = get_team_manager()
    return team_manager.register_agent_card(input, user_id=user_id, user_email=user_email)


@router.resolver(field_name="getAgentCard")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_agent_card(agentCardId: str) -> dict:
    team_manager = get_team_manager()
    return team_manager.get_agent_card(agentCardId)


@router.resolver(field_name="listAgentCards")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def list_agent_cards(status: str = None, deploymentType: str = None) -> list:
    team_manager = get_team_manager()
    return team_manager.list_agent_cards(status=status, deployment_type=deploymentType)


@router.resolver(field_name="updateAgentCard")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def update_agent_card(agentCardId: str, input: dict) -> dict:
    team_manager = get_team_manager()
    return team_manager.update_agent_card(agentCardId, input)


@router.resolver(field_name="deleteAgentCard")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def delete_agent_card(agentCardId: str) -> bool:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    user_roles = genai_core.auth.get_user_roles(router) or []
    user_role = "admin" if "admin" in user_roles else "user"
    team_manager = get_team_manager()
    return team_manager.delete_agent_card(agentCardId, user_id=user_id, user_role=user_role)


@router.resolver(field_name="forceDeleteAgentCard")
@tracer.capture_method
@permissions.approved_roles([permissions.ADMIN_ROLE])
def force_delete_agent_card(agentCardId: str) -> bool:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    team_manager = get_team_manager()
    return team_manager.delete_agent_card(agentCardId, user_id=user_id, user_role="admin", force=True)


@router.resolver(field_name="searchAgents")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def search_agents(query: str, status: str = None, deploymentType: str = None,
                  dataClassification: str = None) -> list:
    team_manager = get_team_manager()
    return team_manager.search_agent_cards(
        query=query, status=status,
        deployment_type=deploymentType,
        data_classification=dataClassification,
    )


# ========================================================================
# Agent Subscription Routes
# ========================================================================

@router.resolver(field_name="subscribeToAgent")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def subscribe_to_agent(agentCardId: str, reason: str = None) -> dict:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    user_email = genai_core.auth.get_user_email(router)
    user_roles = genai_core.auth.get_user_roles(router) or []
    user_role = "admin" if "admin" in user_roles else "user"
    team_manager = get_team_manager()
    return team_manager.subscribe_to_agent(user_id, agentCardId, user_role,
                                           user_email=user_email, reason=reason or "")


@router.resolver(field_name="approveSubscription")
@tracer.capture_method
@permissions.approved_roles([permissions.ADMIN_ROLE])
def approve_subscription(subscriptionId: str) -> dict:
    import genai_core.auth
    approver = genai_core.auth.get_user_id(router)
    team_manager = get_team_manager()
    return team_manager.approve_subscription(subscriptionId, approver)


@router.resolver(field_name="rejectSubscription")
@tracer.capture_method
@permissions.approved_roles([permissions.ADMIN_ROLE])
def reject_subscription(subscriptionId: str) -> bool:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    team_manager = get_team_manager()
    return team_manager.revoke_subscription(subscriptionId, user_id=user_id, user_role="admin", is_rejection=True)


@router.resolver(field_name="revokeSubscription")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def revoke_subscription(subscriptionId: str) -> bool:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    user_roles = genai_core.auth.get_user_roles(router) or []
    user_role = "admin" if "admin" in user_roles else "user"
    team_manager = get_team_manager()
    return team_manager.revoke_subscription(subscriptionId, user_id=user_id, user_role=user_role)


@router.resolver(field_name="listMySubscriptions")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def list_my_subscriptions() -> list:
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    team_manager = get_team_manager()
    return team_manager.list_my_subscriptions(user_id)


@router.resolver(field_name="listAllSubscriptions")
@tracer.capture_method
@permissions.approved_roles([permissions.ADMIN_ROLE])
def list_all_subscriptions() -> list:
    team_manager = get_team_manager()
    return team_manager.list_all_subscriptions()


@router.resolver(field_name="listPendingSubscriptions")
@tracer.capture_method
@permissions.approved_roles([permissions.ADMIN_ROLE])
def list_pending_subscriptions() -> list:
    team_manager = get_team_manager()
    return team_manager.list_pending_subscriptions()


@router.resolver(field_name="grantSubscription")
@tracer.capture_method
@permissions.approved_roles([permissions.ADMIN_ROLE])
def grant_subscription(userId: str, userEmail: str, agentCardId: str):
    """Admin이 특정 user에게 agent 구독을 직접 부여."""
    team_manager = get_team_manager()
    return team_manager.subscribe_to_agent(
        userId, agentCardId, user_role="admin", user_email=userEmail, reason="Granted by admin"
    )


@router.resolver(field_name="listCognitoUsers")
@tracer.capture_method
@permissions.approved_roles([permissions.ADMIN_ROLE])
def list_cognito_users() -> list:
    """Cognito User Pool의 user 목록 조회 (admin only)."""
    import genai_core.auth
    return genai_core.auth.list_cognito_users(router)


@router.resolver(field_name="getAgentAccessInfo")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_agent_access_info(agentCardId: str) -> dict:
    """구독 확인 후 agent 접속 정보 반환. 외부 시스템 연동용."""
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    team_manager = get_team_manager()
    return team_manager.get_agent_access_info(user_id, agentCardId)


@router.resolver(field_name="getAgentTokenEndpoints")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_agent_token_endpoints() -> dict:
    """OAuth 2.0 엔드포인트(issuer, token, revoke, jwks) 반환.

    프론트엔드가 /oauth/token 호출 시 URL을 동적으로 얻기 위함.
    A의 agent 개발자도 등록 후 이 값을 받아 JWKS 검증을 구성.
    """
    team_manager = get_team_manager()
    return team_manager.get_agent_token_endpoints()


@router.resolver(field_name="listMyActiveTokens")
@tracer.capture_method
@permissions.approved_roles(
    [
        permissions.ADMIN_ROLE,
        permissions.WORKSPACES_MANAGER_ROLE,
        permissions.DEVELOPER_ROLE,
    ]
)
def list_my_active_tokens(agentCardId: str = None) -> list:
    """현재 사용자의 미만료 JWT 목록 (activeJtis 기반)."""
    import genai_core.auth
    user_id = genai_core.auth.get_user_id(router)
    team_manager = get_team_manager()
    return team_manager.list_my_active_tokens(user_id, agentCardId)
