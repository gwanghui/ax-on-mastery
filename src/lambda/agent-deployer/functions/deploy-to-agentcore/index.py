"""
Lambda function to deploy Agent to AgentCore Runtime.

This function:
1. Creates AgentCore Runtime using CreateAgentRuntime API
2. Uses Direct Code Deploy (S3) - AgentCore handles containerization
3. Sets up network configuration (PUBLIC)
4. Configures lifecycle settings
"""

import os
import json
import time
from typing import Dict, Any
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import boto3
from botocore.exceptions import ClientError

logger = Logger()
tracer = Tracer()

# AgentCore is only available in specific regions
# Use us-west-2 (Oregon) for AgentCore deployment
AGENTCORE_REGION = os.environ.get("AGENTCORE_REGION", "us-west-2")

agentcore_client = boto3.client("bedrock-agentcore-control", region_name=AGENTCORE_REGION)
dynamodb = boto3.resource("dynamodb")

AGENTS_TABLE_NAME = os.environ["AGENTS_TABLE_NAME"]
AWS_REGION = os.environ["AWS_REGION"]


@tracer.capture_method
def create_agentcore_runtime_with_retry(
    agent_id: str,
    agent_name: str,
    execution_role_arn: str,
    deployment_type: str = "direct_code",
    s3_bucket: str = None,
    s3_key: str = None,
    image_uri: str = None,
    entrypoint_file: str = None,
    max_retries: int = 5,
    initial_delay: float = 2.0,
) -> Dict[str, Any]:
    """
    Create AgentCore Runtime with retry logic and exponential backoff.
    
    Supports both deployment types:
    - Direct Code Deploy: AgentCore automatically handles containerization from S3
    - Container Deploy: Uses pre-built Docker image from ECR
    
    This handles IAM propagation delays by retrying ValidationException errors
    related to role validation with exponential backoff.
    
    Args:
        agent_id: Unique agent identifier
        agent_name: Human-readable agent name
        execution_role_arn: IAM role ARN for AgentCore Runtime
        deployment_type: Either 'direct_code' or 'container'
        s3_bucket: S3 bucket containing agent code zip (for direct_code)
        s3_key: S3 key for agent code zip (for direct_code)
        image_uri: ECR image URI (for container)
        entrypoint_file: Entrypoint Python file name (for direct_code, default: agent.py)
        max_retries: Maximum number of retry attempts (default: 5)
        initial_delay: Initial delay in seconds before first retry (default: 2.0)
    
    Returns:
        Dict containing agentRuntimeArn, agentRuntimeId, and status
    
    Raises:
        RuntimeError: If all retry attempts fail
    """
    # Use agent_name for runtime name (user-friendly name)
    # AgentCore will append a unique suffix automatically
    runtime_name = agent_name
    
    logger.info(f"Creating AgentCore Runtime: {runtime_name}")
    logger.info(f"Deployment type: {deployment_type}")
    logger.info(f"Parameters: roleArn={execution_role_arn}")
    
    # Prepare artifact configuration based on deployment type
    if deployment_type == "direct_code":
        if not s3_bucket or not s3_key:
            raise ValueError("s3_bucket and s3_key are required for direct_code deployment")
        
        # Get entrypoint file from parameter, fallback to agent.py for backward compatibility
        entrypoint = entrypoint_file if entrypoint_file else "agent.py"
        
        logger.info(f"Direct Code Deploy: s3://{s3_bucket}/{s3_key}")
        logger.info(f"Entrypoint file: {entrypoint}")
        artifact_config = {
            "codeConfiguration": {
                "code": {
                    "s3": {
                        "bucket": s3_bucket,
                        "prefix": s3_key,  # AgentCore uses 'prefix' not 'key'
                    }
                },
                "entryPoint": [entrypoint],  # Use detected entrypoint
                "runtime": "PYTHON_3_11",
            }
        }
    
    elif deployment_type == "container":
        if not image_uri:
            raise ValueError("image_uri is required for container deployment")
        
        logger.info(f"Container Deploy: {image_uri}")
        artifact_config = {
            "containerConfiguration": {
                "containerUri": image_uri,
            }
        }
    
    else:
        raise ValueError(f"Invalid deployment_type: {deployment_type}. Must be 'direct_code' or 'container'")
    
    logger.info(f"Retry configuration: max_retries={max_retries}, initial_delay={initial_delay}s")
    
    # Get infrastructure config from environment for AgentCore Runtime
    workspaces_table_name = os.environ.get("WORKSPACES_TABLE_NAME", "")
    opensearch_endpoint = os.environ.get("OPEN_SEARCH_COLLECTION_ENDPOINT", "")
    workspaces_gsi_name = os.environ.get("WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME", "")
    gateway_mcp_url = os.environ.get("GATEWAY_MCP_URL", "")
    
    # Prepare environment variables for AgentCore Runtime
    # These will be available to the agent code at runtime
    agent_env_vars = {
        "AWS_REGION": AGENTCORE_REGION,  # us-west-2 (AgentCore Runtime region)
    }
    
    # Add Gateway MCP URL if available (required for Supervisor Agent)
    if gateway_mcp_url:
        agent_env_vars["GATEWAY_MCP_URL"] = gateway_mcp_url
        logger.info(f"Adding GATEWAY_MCP_URL to agent environment: {gateway_mcp_url}")
    
    # Add RAG infrastructure config if available (for agents that need workspace access)
    # Note: RAG infrastructure (DynamoDB, OpenSearch) may be in a different region than AgentCore Runtime
    if workspaces_table_name:
        agent_env_vars["WORKSPACES_TABLE_NAME"] = workspaces_table_name
        # Get RAG region from environment variable (set by CDK stack)
        rag_region = os.environ.get("RAG_REGION", AWS_REGION)
        agent_env_vars["WORKSPACES_TABLE_REGION"] = rag_region
        logger.info(f"Adding WORKSPACES_TABLE_NAME to agent environment: {workspaces_table_name}")
        logger.info(f"Adding WORKSPACES_TABLE_REGION to agent environment: {rag_region}")
    
    if opensearch_endpoint:
        agent_env_vars["OPEN_SEARCH_COLLECTION_ENDPOINT"] = opensearch_endpoint
        # Get RAG region from environment variable (set by CDK stack)
        rag_region = os.environ.get("RAG_REGION", AWS_REGION)
        agent_env_vars["OPEN_SEARCH_REGION"] = rag_region
        logger.info(f"Adding OPEN_SEARCH_COLLECTION_ENDPOINT to agent environment: {opensearch_endpoint}")
        logger.info(f"Adding OPEN_SEARCH_REGION to agent environment: {rag_region}")
    
    if workspaces_gsi_name:
        agent_env_vars["WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME"] = workspaces_gsi_name
        logger.info(f"Adding WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME to agent environment: {workspaces_gsi_name}")
    
    # Add WORKSPACE_ID for workspace-bound Agentic RAG agents
    # Read from AgentsTable where workspaceId was set during workspace creation
    agents_table_name = os.environ.get("AGENTS_TABLE_NAME", "")
    if agents_table_name and agent_id:
        try:
            agents_table = boto3.resource("dynamodb").Table(agents_table_name)
            agent_record = agents_table.get_item(Key={"agentId": agent_id}).get("Item", {})
            workspace_id = agent_record.get("workspaceId", "")
            if workspace_id:
                agent_env_vars["WORKSPACE_ID"] = workspace_id
                logger.info(f"Adding WORKSPACE_ID to agent environment: {workspace_id}")
        except Exception as e:
            logger.warning(f"Failed to read workspaceId from AgentsTable: {e}")
    
    # Prepare the request parameters
    create_runtime_params = {
        "agentRuntimeName": runtime_name,
        "description": f"Agent: {agent_name} ({deployment_type})",
        "roleArn": execution_role_arn,
        "agentRuntimeArtifact": artifact_config,
        "networkConfiguration": {
            "networkMode": "PUBLIC",
        },
        "lifecycleConfiguration": {
            "idleRuntimeSessionTimeout": 1800,  # 30 minutes in seconds
            "maxLifetime": 28800,  # 8 hours in seconds
        },
        "environmentVariables": agent_env_vars,  # Pass environment variables to AgentCore Runtime
        "tags": {
            "ManagedBy": "CAESAR",
            "AgentId": agent_id,
            "AgentName": agent_name,
            "DeploymentType": deployment_type,
        },
    }
    
    logger.info(f"CreateAgentRuntime request: {json.dumps(create_runtime_params, indent=2)}")
    
    # Retry loop with exponential backoff
    last_exception = None
    for attempt in range(max_retries):
        try:
            logger.info(f"Attempt {attempt + 1}/{max_retries} to create AgentCore Runtime")
            
            response = agentcore_client.create_agent_runtime(**create_runtime_params)
            
            agent_runtime_arn = response["agentRuntimeArn"]
            agent_runtime_id = response["agentRuntimeId"]
            status = response["status"]
            
            logger.info(f"✓ AgentCore Runtime created successfully: {agent_runtime_arn}")
            logger.info(f"Status: {status}")
            
            return {
                "agentRuntimeArn": agent_runtime_arn,
                "agentRuntimeId": agent_runtime_id,
                "status": status,
            }
        
        except agentcore_client.exceptions.ConflictException:
            logger.warning(f"AgentCore Runtime already exists with name: {runtime_name}")
            
            # List existing runtimes to find the one with matching name prefix
            try:
                logger.info("Searching for existing runtime to update...")
                logger.info(f"Calling list_agent_runtimes in region: {AGENTCORE_REGION}")
                logger.info(f"Looking for runtime with name: {runtime_name}")
                
                # Handle pagination - list_agent_runtimes may return paginated results
                all_runtimes = []
                next_token = None
                
                while True:
                    if next_token:
                        list_response = agentcore_client.list_agent_runtimes(nextToken=next_token)
                    else:
                        list_response = agentcore_client.list_agent_runtimes()
                    
                    # API returns 'agentRuntimes' not 'agentRuntimeSummaries'
                    runtimes = list_response.get("agentRuntimes", [])
                    all_runtimes.extend(runtimes)
                    
                    next_token = list_response.get("nextToken")
                    if not next_token:
                        break
                
                # Log all runtimes for debugging
                logger.info(f"Found {len(all_runtimes)} total runtimes in region {AGENTCORE_REGION}")
                for rt in all_runtimes:
                    logger.info(f"  - Name: {rt.get('agentRuntimeName')}, ID: {rt.get('agentRuntimeId')}, ARN: {rt.get('agentRuntimeArn', 'N/A')}")
                
                matching_runtime = None
                
                for runtime in all_runtimes:
                    runtime_name_in_list = runtime.get("agentRuntimeName", "")
                    runtime_id_in_list = runtime.get("agentRuntimeId", "")
                    
                    # Try multiple matching strategies:
                    # 1. Exact name match
                    # 2. Name starts with our runtime_name (handles suffix)
                    # 3. Runtime ID starts with our runtime_name
                    logger.debug(f"Checking runtime: name='{runtime_name_in_list}', id='{runtime_id_in_list}'")
                    
                    if (runtime_name_in_list == runtime_name or 
                        runtime_name_in_list.startswith(runtime_name + "-") or
                        runtime_id_in_list == runtime_name or
                        runtime_id_in_list.startswith(runtime_name + "-")):
                        matching_runtime = runtime
                        logger.info(f"✓ Found matching runtime: name={runtime_name_in_list}, id={runtime_id_in_list}")
                        break
                
                if not matching_runtime:
                    logger.error(
                        f"Runtime with name '{runtime_name}' exists (ConflictException) "
                        f"but was not found in list_agent_runtimes response. "
                        f"Total runtimes in list: {len(all_runtimes)}"
                    )
                    raise RuntimeError(
                        f"Runtime with name '{runtime_name}' exists but could not be found in list. "
                        f"This may indicate a permissions issue or the runtime is in another region. "
                        f"Found {len(all_runtimes)} runtimes in {AGENTCORE_REGION}."
                    )
                
                existing_runtime_id = matching_runtime["agentRuntimeId"]
                logger.info(f"Updating existing runtime: {existing_runtime_id}")
                
                # Prepare update parameters (same as create, but with agentRuntimeId)
                update_params = {
                    "agentRuntimeId": existing_runtime_id,
                    "roleArn": execution_role_arn,
                    "agentRuntimeArtifact": artifact_config,
                    "networkConfiguration": {
                        "networkMode": "PUBLIC",
                    },
                    "lifecycleConfiguration": {
                        "idleRuntimeSessionTimeout": 1800,
                        "maxLifetime": 28800,
                    },
                    "environmentVariables": agent_env_vars,  # Pass environment variables to AgentCore Runtime
                }
                
                logger.info(f"UpdateAgentRuntime request: {json.dumps(update_params, indent=2)}")
                
                response = agentcore_client.update_agent_runtime(**update_params)
                
                agent_runtime_arn = response["agentRuntimeArn"]
                agent_runtime_id = response["agentRuntimeId"]
                status = response["status"]
                
                logger.info(f"✓ AgentCore Runtime updated successfully: {agent_runtime_arn}")
                logger.info(f"Status: {status}")
                logger.info(f"A new version has been created. DEFAULT endpoint will point to the new version.")
                
                return {
                    "agentRuntimeArn": agent_runtime_arn,
                    "agentRuntimeId": agent_runtime_id,
                    "status": status,
                }
            
            except Exception as update_error:
                logger.error(f"Failed to update existing runtime: {str(update_error)}", exc_info=True)
                raise RuntimeError(
                    f"Runtime '{runtime_name}' exists but update failed: {str(update_error)}"
                ) from update_error
        
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "Unknown")
            error_message = e.response.get("Error", {}).get("Message", str(e))
            
            # Check if this is a retryable error (IAM propagation delay)
            is_role_validation_error = (
                error_code == "ValidationException" and
                "role validation failed" in error_message.lower()
            )
            
            if is_role_validation_error and attempt < max_retries - 1:
                # Calculate exponential backoff delay
                delay = initial_delay * (2 ** attempt)
                
                logger.warning(
                    f"Role validation failed (likely IAM propagation delay). "
                    f"Retrying in {delay:.1f}s... (attempt {attempt + 1}/{max_retries})",
                    extra={
                        "error_code": error_code,
                        "error_message": error_message,
                        "attempt": attempt + 1,
                        "max_retries": max_retries,
                        "delay_seconds": delay,
                    }
                )
                
                time.sleep(delay)
                last_exception = e
                continue
            
            # Non-retryable error or max retries reached
            logger.error(
                f"Failed to create AgentCore Runtime: {error_code}: {error_message}",
                exc_info=True,
                extra={
                    "error_code": error_code,
                    "error_message": error_message,
                    "runtime_name": runtime_name,
                    "execution_role_arn": execution_role_arn,
                    "s3_location": f"s3://{s3_bucket}/{s3_key}",
                    "attempt": attempt + 1,
                    "max_retries": max_retries,
                }
            )
            
            raise RuntimeError(
                f"Failed to create AgentCore Runtime '{runtime_name}': {error_code}: {error_message}"
            ) from e
        
        except Exception as e:
            error_type = type(e).__name__
            error_message = str(e)
            
            logger.error(
                f"Unexpected error creating AgentCore Runtime: {error_type}: {error_message}",
                exc_info=True,
                extra={
                    "error_type": error_type,
                    "error_message": error_message,
                    "runtime_name": runtime_name,
                    "execution_role_arn": execution_role_arn,
                    "s3_location": f"s3://{s3_bucket}/{s3_key}",
                    "attempt": attempt + 1,
                    "max_retries": max_retries,
                }
            )
            
            raise RuntimeError(
                f"Failed to create AgentCore Runtime '{runtime_name}': {error_type}: {error_message}"
            ) from e
    
    # All retries exhausted
    if last_exception:
        error_code = last_exception.response.get("Error", {}).get("Code", "Unknown")
        error_message = last_exception.response.get("Error", {}).get("Message", str(last_exception))
        
        logger.error(
            f"All {max_retries} retry attempts exhausted for AgentCore Runtime creation",
            extra={
                "runtime_name": runtime_name,
                "execution_role_arn": execution_role_arn,
                "last_error_code": error_code,
                "last_error_message": error_message,
            }
        )
        
        raise RuntimeError(
            f"Failed to create AgentCore Runtime '{runtime_name}' after {max_retries} attempts: "
            f"{error_code}: {error_message}"
        ) from last_exception
    
    # Should never reach here
    raise RuntimeError(f"Failed to create AgentCore Runtime '{runtime_name}': Unknown error")


@tracer.capture_method
def create_agentcore_runtime(
    agent_id: str,
    agent_name: str,
    s3_bucket: str,
    s3_key: str,
    execution_role_arn: str,
) -> Dict[str, Any]:
    """
    Create AgentCore Runtime with Direct Code Deploy.
    
    This is a wrapper around create_agentcore_runtime_with_retry for backward compatibility.
    """
    return create_agentcore_runtime_with_retry(
        agent_id=agent_id,
        agent_name=agent_name,
        s3_bucket=s3_bucket,
        s3_key=s3_key,
        execution_role_arn=execution_role_arn,
    )


@tracer.capture_method
def update_agent_status(agent_id: str, status: str, runtime_arn: str = None, runtime_id: str = None):
    """Update agent deployment status in DynamoDB."""
    from datetime import datetime
    table = dynamodb.Table(AGENTS_TABLE_NAME)
    
    update_expression = "SET deploymentStatus = :status, updatedAt = :updated_at"
    expression_values = {
        ":status": status,
        ":updated_at": datetime.utcnow().isoformat() + "Z",
    }
    
    if runtime_arn:
        update_expression += ", agentRuntimeArn = :runtime_arn"
        expression_values[":runtime_arn"] = runtime_arn
    
    if runtime_id:
        update_expression += ", agentRuntimeId = :runtime_id"
        expression_values[":runtime_id"] = runtime_id
    
    try:
        table.update_item(
            Key={"agentId": agent_id},
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expression_values,
        )
        logger.info(f"Updated agent {agent_id} status to {status}")
    except Exception as e:
        logger.error(f"Failed to update agent status: {str(e)}")
        # Don't raise - this is not critical


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to deploy agent to AgentCore Runtime.
    
    Supports both deployment types:
    - Direct Code Deploy: AgentCore automatically containerizes the code from S3
    - Container Deploy: Uses pre-built Docker image from ECR
    
    Expected input (after BuildAgentPackage step):
    For direct_code:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "agentName": "MyAgent",
        "deploymentType": "direct_code",
        "builtBucket": "bedrock-agentcore-codebuild-sources-{account}-us-west-2",
        "builtKey": "agents/{userId}/{agentId}/built.zip",
        "executionRoleArn": "arn:aws:iam::..."
    }
    
    For container:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "agentName": "MyAgent",
        "deploymentType": "container",
        "imageUri": "123456789012.dkr.ecr.ap-northeast-2.amazonaws.com/bedrock-agentcore-agents:tag",
        "executionRoleArn": "arn:aws:iam::..."
    }
    
    Output:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "deploymentType": "direct_code" | "container",
        "agentRuntimeArn": "...",
        "agentRuntimeId": "...",
        "status": "CREATING"
    }
    """
    logger.info("Deploying agent to AgentCore Runtime", extra={"event": event})
    
    agent_id = event.get("agentId")
    user_id = event.get("userId")
    agent_name = event.get("agentName", f"agent-{agent_id}")
    deployment_type = event.get("deploymentType", "direct_code")
    execution_role_arn = event.get("executionRoleArn")
    
    if not all([agent_id, user_id, execution_role_arn]):
        raise ValueError(
            f"Missing required parameters: agentId={agent_id}, userId={user_id}, "
            f"executionRoleArn={execution_role_arn}"
        )
    
    try:
        # Update status to DEPLOYING
        update_agent_status(agent_id, "DEPLOYING")
        
        # Create AgentCore Runtime based on deployment type
        if deployment_type == "direct_code":
            # Use builtBucket/builtKey from BuildAgentPackage step (built.zip with dependencies)
            # Fall back to targetBucket/targetKey for backward compatibility
            s3_bucket = event.get("builtBucket") or event.get("targetBucket") or event.get("s3Bucket")
            s3_key = event.get("builtKey") or event.get("targetKey") or event.get("s3Key")
            
            if not s3_bucket or not s3_key:
                raise ValueError(f"Missing S3 location for direct_code deployment: bucket={s3_bucket}, key={s3_key}")
            
            # Get entrypoint file from event (detected by ValidateAgentZip)
            entrypoint_file = event.get("entrypointFile")
            
            logger.info(f"Direct Code Deploy: s3://{s3_bucket}/{s3_key}")
            if entrypoint_file:
                logger.info(f"Using detected entrypoint: {entrypoint_file}")
            else:
                logger.info("No entrypoint specified, will use default: agent.py")
            
            runtime_result = create_agentcore_runtime_with_retry(
                agent_id=agent_id,
                agent_name=agent_name,
                execution_role_arn=execution_role_arn,
                deployment_type="direct_code",
                s3_bucket=s3_bucket,
                s3_key=s3_key,
                entrypoint_file=entrypoint_file,
            )
        
        elif deployment_type == "container":
            image_uri = event.get("imageUri")
            
            if not image_uri:
                raise ValueError("Missing imageUri for container deployment")
            
            logger.info(f"Container Deploy: {image_uri}")
            
            runtime_result = create_agentcore_runtime_with_retry(
                agent_id=agent_id,
                agent_name=agent_name,
                execution_role_arn=execution_role_arn,
                deployment_type="container",
                image_uri=image_uri,
            )
        
        else:
            raise ValueError(f"Invalid deployment_type: {deployment_type}")
        
        # Update status with runtime info
        update_agent_status(
            agent_id,
            runtime_result["status"],
            runtime_result["agentRuntimeArn"],
            runtime_result["agentRuntimeId"],
        )
        
        return {
            "agentId": agent_id,
            "userId": user_id,
            "agentName": agent_name,
            "deploymentType": deployment_type,
            "executionRoleArn": execution_role_arn,
            "agentRuntimeArn": runtime_result["agentRuntimeArn"],
            "agentRuntimeId": runtime_result["agentRuntimeId"],
            "status": runtime_result["status"],
        }
    
    except Exception as e:
        logger.error(f"Failed to deploy to AgentCore: {str(e)}", exc_info=True)
        update_agent_status(agent_id, "FAILED")
        raise
