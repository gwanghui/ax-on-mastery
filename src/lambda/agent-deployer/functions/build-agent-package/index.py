"""
Lambda function to trigger CodeBuild for building agent packages with dependencies.

This function:
1. Triggers CodeBuild project to install dependencies
2. Polls build status until completion
3. Returns built package S3 location

This solves the 30-second initialization timeout issue by pre-installing
all dependencies (like Strands) before deployment to AgentCore Runtime.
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

codebuild_client = boto3.client("codebuild")
dynamodb = boto3.resource("dynamodb")

CODEBUILD_PROJECT_NAME = os.environ["CODEBUILD_PROJECT_NAME"]
CODEBUILD_CONTAINER_PROJECT_NAME = os.environ.get("CODEBUILD_CONTAINER_PROJECT_NAME", "agent-builder-container")
TARGET_BUCKET_NAME = os.environ["TARGET_BUCKET_NAME"]
AGENTS_TABLE_NAME = os.environ.get("AGENTS_TABLE_NAME", "")


@tracer.capture_method
def start_build(
    agent_id: str,
    user_id: str,
    source_bucket: str,
    source_key: str,
    deployment_type: str = "direct_code",
    agent_version: int = 1,
    ecr_repository: str = None,
) -> Dict[str, Any]:
    """
    Start CodeBuild project to build agent package with dependencies.
    
    Args:
        agent_id: Unique agent identifier
        user_id: User ID
        source_bucket: S3 bucket containing source.zip
        source_key: S3 key for source.zip
        deployment_type: "direct_code" or "container"
        agent_version: Agent version number (for image tagging)
        ecr_repository: ECR repository name (for container builds)
    
    Returns:
        Dict containing buildId and initial status
    """
    # Select CodeBuild project based on deployment type
    if deployment_type == "container":
        project_name = CODEBUILD_CONTAINER_PROJECT_NAME
        # For container builds, target is imageDetail.json (not built.zip)
        target_key = source_key.replace("source.zip", "imageDetail.json")
    else:
        project_name = CODEBUILD_PROJECT_NAME
        # For direct code builds, target is built.zip
        target_key = source_key.replace("source.zip", "built.zip")
    
    logger.info(f"Starting CodeBuild for agent {agent_id} (deployment_type: {deployment_type})")
    logger.info(f"Project: {project_name}")
    logger.info(f"Source: s3://{source_bucket}/{source_key}")
    logger.info(f"Target: s3://{TARGET_BUCKET_NAME}/{target_key}")
    
    # Base environment variables
    env_vars = [
        {
            "name": "SOURCE_BUCKET",
            "value": source_bucket,
            "type": "PLAINTEXT",
        },
        {
            "name": "SOURCE_KEY",
            "value": source_key,
            "type": "PLAINTEXT",
        },
        {
            "name": "TARGET_BUCKET",
            "value": TARGET_BUCKET_NAME,
            "type": "PLAINTEXT",
        },
        {
            "name": "TARGET_KEY",
            "value": target_key,
            "type": "PLAINTEXT",
        },
        {
            "name": "AGENT_ID",
            "value": agent_id,
            "type": "PLAINTEXT",
        },
        {
            "name": "USER_ID",
            "value": user_id,
            "type": "PLAINTEXT",
        },
    ]
    
    # Add container-specific environment variables
    if deployment_type == "container":
        # ECR repository details (us-west-2 - same region as AgentCore)
        ecr_registry = f"{os.environ.get('AWS_ACCOUNT_ID', '515241426461')}.dkr.ecr.us-west-2.amazonaws.com"
        # Use provided ECR repository name or fallback to agent_id based naming
        if not ecr_repository:
            ecr_repository = f"bedrock-agentcore-{agent_id}"
        # Use version-based tag: v1, v2, v3, etc.
        image_tag = f"v{agent_version}"
        
        logger.info(
            f"✓ Container build configuration - "
            f"ECR: {ecr_registry}/{ecr_repository}, "
            f"Tag: {image_tag}, "
            f"agentVersion: {agent_version}"
        )
        
        env_vars.extend([
            {
                "name": "ECR_REGISTRY",
                "value": ecr_registry,
                "type": "PLAINTEXT",
            },
            {
                "name": "ECR_REPOSITORY",
                "value": ecr_repository,
                "type": "PLAINTEXT",
            },
            {
                "name": "IMAGE_TAG",
                "value": image_tag,
                "type": "PLAINTEXT",
            },
            {
                "name": "ECR_REGION",
                "value": "us-west-2",
                "type": "PLAINTEXT",
            },
        ])
    
    try:
        response = codebuild_client.start_build(
            projectName=project_name,
            environmentVariablesOverride=env_vars,
        )
        
        build_id = response["build"]["id"]
        build_status = response["build"]["buildStatus"]
        
        logger.info(f"✓ CodeBuild started: {build_id}")
        logger.info(f"Initial status: {build_status}")
        
        return {
            "buildId": build_id,
            "buildStatus": build_status,
            "builtBucket": TARGET_BUCKET_NAME,
            "builtKey": target_key,
            "deploymentType": deployment_type,
        }
    
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_message = e.response.get("Error", {}).get("Message", str(e))
        
        logger.error(
            f"Failed to start CodeBuild: {error_code}: {error_message}",
            exc_info=True,
            extra={
                "error_code": error_code,
                "error_message": error_message,
                "project_name": project_name,
                "source_location": f"s3://{source_bucket}/{source_key}",
            }
        )
        
        raise RuntimeError(
            f"Failed to start CodeBuild: {error_code}: {error_message}"
        ) from e


@tracer.capture_method
def get_build_status(build_id: str, deployment_type: str = "direct_code", built_bucket: str = None, built_key: str = None) -> Dict[str, Any]:
    """
    Get current build status from CodeBuild.
    
    Args:
        build_id: CodeBuild build ID
        deployment_type: "direct_code" or "container"
        built_bucket: S3 bucket containing build output
        built_key: S3 key for build output
    
    Returns:
        Dict containing buildStatus and optional error information
    """
    try:
        response = codebuild_client.batch_get_builds(ids=[build_id])
        
        if not response.get("builds"):
            raise RuntimeError(f"Build not found: {build_id}")
        
        build = response["builds"][0]
        build_status = build["buildStatus"]
        
        logger.info(f"Build {build_id} status: {build_status}")
        
        result = {
            "buildId": build_id,
            "buildStatus": build_status,
        }
        
        # For container builds, extract imageUri from imageDetail.json when build succeeds
        if build_status == "SUCCEEDED" and deployment_type == "container" and built_bucket and built_key:
            try:
                s3_client = boto3.client("s3", region_name="us-west-2")
                logger.info(f"Reading imageDetail.json from s3://{built_bucket}/{built_key}")
                
                response = s3_client.get_object(Bucket=built_bucket, Key=built_key)
                image_detail = json.loads(response["Body"].read().decode("utf-8"))
                image_uri = image_detail.get("imageUri")
                
                if image_uri:
                    result["imageUri"] = image_uri
                    logger.info(f"✓ Extracted imageUri: {image_uri}")
                else:
                    logger.warning("imageDetail.json does not contain imageUri")
            
            except Exception as e:
                logger.error(f"Failed to read imageDetail.json: {str(e)}", exc_info=True)
                # Don't fail the build status check, just log the error
        
        # Add error information if build failed
        if build_status in ["FAILED", "FAULT", "STOPPED", "TIMED_OUT"]:
            phases = build.get("phases", [])
            failed_phase = next(
                (p for p in phases if p.get("phaseStatus") == "FAILED"),
                None
            )
            
            if failed_phase:
                result["failureReason"] = (
                    f"Build failed in {failed_phase.get('phaseType')} phase"
                )
                
                # Get phase context for more details
                contexts = failed_phase.get("contexts", [])
                if contexts:
                    result["failureDetails"] = contexts[0].get("message", "")
        
        return result
    
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_message = e.response.get("Error", {}).get("Message", str(e))
        
        logger.error(
            f"Failed to get build status: {error_code}: {error_message}",
            exc_info=True,
            extra={
                "error_code": error_code,
                "error_message": error_message,
                "build_id": build_id,
            }
        )
        
        raise RuntimeError(
            f"Failed to get build status: {error_code}: {error_message}"
        ) from e


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to trigger and monitor CodeBuild for agent package building.
    
    Expected input (from CopyToUsWest2 step):
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "agentName": "MyAgent",
        "deploymentType": "direct_code" | "container",
        "targetBucket": "bedrock-agentcore-codebuild-sources-{account}-us-west-2",
        "targetKey": "agents/{userId}/{agentId}/source.zip",
        "executionRoleArn": "arn:aws:iam::..."
    }
    
    OR (from previous BuildAgentPackage invocation - polling):
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "agentName": "MyAgent",
        "deploymentType": "direct_code" | "container",
        "buildId": "agent-builder:uuid",
        "buildStatus": "IN_PROGRESS",
        "builtBucket": "...",
        "builtKey": "...",
        "executionRoleArn": "arn:aws:iam::..."
    }
    
    Output:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "agentName": "MyAgent",
        "deploymentType": "direct_code" | "container",
        "buildId": "agent-builder:uuid",
        "buildStatus": "SUCCEEDED" | "IN_PROGRESS" | "FAILED",
        "builtBucket": "bedrock-agentcore-codebuild-sources-{account}-us-west-2",
        "builtKey": "agents/{userId}/{agentId}/built.zip" | "agents/{userId}/{agentId}/imageDetail.json",
        "executionRoleArn": "arn:aws:iam::...",
        "failureReason": "..." (if failed)
    }
    """
    logger.info("Building agent package with dependencies", extra={"event": event})
    
    agent_id = event.get("agentId")
    user_id = event.get("userId")
    agent_name = event.get("agentName", f"agent-{agent_id}")
    deployment_type = event.get("deploymentType", "direct_code")
    execution_role_arn = event.get("executionRoleArn")
    
    # Get agentVersion and ecrRepositoryName from event (passed from previous step)
    agent_version = 1  # default
    ecr_repository = event.get("ecrRepositoryName")  # Try from CreateInfrastructure step first
    
    if AGENTS_TABLE_NAME and agent_id:
        try:
            table = dynamodb.Table(AGENTS_TABLE_NAME)
            response = table.get_item(Key={"agentId": agent_id})
            
            if "Item" in response:
                agent_version = response["Item"].get("agentVersion", 1)
                logger.info(
                    f"✓ Retrieved from DynamoDB - agentId: {agent_id}, "
                    f"agentName: {agent_name}, agentVersion: {agent_version}, "
                    f"ecrRepositoryName: {ecr_repository}"
                )
            else:
                logger.warning(f"Agent {agent_id} not found in DynamoDB, using default version 1")
        except Exception as e:
            logger.warning(f"Failed to get agent version from DynamoDB: {str(e)}")
    
    if not ecr_repository and deployment_type == "container":
        raise ValueError(
            f"ecrRepositoryName is required for container deployment but not provided in event. "
            f"This should be passed from CreateInfrastructure step. Event keys: {list(event.keys())}"
        )
    
    # Check if this is a new build or polling existing build
    build_id = event.get("buildId")
    
    if build_id:
        # Polling existing build
        logger.info(f"Polling build status for {build_id}")
        
        built_bucket = event.get("builtBucket")
        built_key = event.get("builtKey")
        
        build_info = get_build_status(
            build_id=build_id,
            deployment_type=deployment_type,
            built_bucket=built_bucket,
            built_key=built_key,
        )
        
        # Preserve all input fields and merge with build status
        return {
            **event,  # Preserve all input fields (including entrypointFile)
            **build_info,  # Add/update build status fields
        }
    else:
        # Start new build
        source_bucket = event.get("targetBucket")
        source_key = event.get("targetKey")
        
        if not all([agent_id, user_id, source_bucket, source_key, execution_role_arn]):
            raise ValueError(
                f"Missing required parameters: agentId={agent_id}, userId={user_id}, "
                f"sourceBucket={source_bucket}, sourceKey={source_key}, "
                f"executionRoleArn={execution_role_arn}"
            )
        
        logger.info(f"Starting new build for agent {agent_id} (deployment_type: {deployment_type})")
        
        build_info = start_build(
            agent_id=agent_id,
            user_id=user_id,
            source_bucket=source_bucket,
            source_key=source_key,
            deployment_type=deployment_type,
            agent_version=agent_version,
            ecr_repository=ecr_repository,
        )
        
        return {
            **event,  # Preserve all input fields (including entrypointFile)
            "agentId": agent_id,
            "userId": user_id,
            "agentName": agent_name,
            "deploymentType": deployment_type,
            "buildId": build_info["buildId"],
            "buildStatus": build_info["buildStatus"],
            "builtBucket": build_info["builtBucket"],
            "builtKey": build_info["builtKey"],
            "executionRoleArn": execution_role_arn,
        }
