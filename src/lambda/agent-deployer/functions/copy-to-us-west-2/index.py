"""
Lambda function to copy Agent ZIP from ap-northeast-2 to us-west-2.

This function handles the cross-region S3 copy required because:
- AgentCore Runtime (us-west-2) cannot access S3 buckets in other regions
- AgentCore's internal S3 client doesn't handle HTTP 301 redirects
- Solution: Copy ZIP to us-west-2 bucket before deployment

Flow:
1. Download ZIP from ap-northeast-2 source bucket
2. Upload ZIP to us-west-2 target bucket
3. Return us-west-2 S3 location for AgentCore deployment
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

# Source region (CAESAR stack)
SOURCE_REGION = os.environ.get("AWS_REGION", "ap-northeast-2")

# Target region (AgentCore)
TARGET_REGION = "us-west-2"

# S3 clients for both regions
s3_source = boto3.client("s3", region_name=SOURCE_REGION)
s3_target = boto3.client("s3", region_name=TARGET_REGION)

# Target bucket name pattern
TARGET_BUCKET_NAME = os.environ.get(
    "TARGET_BUCKET_NAME",
    f"bedrock-agentcore-codebuild-sources-{os.environ.get('AWS_ACCOUNT_ID', 'unknown')}-us-west-2"
)


@tracer.capture_method
def copy_file_to_us_west_2(
    source_bucket: str,
    source_key: str,
    target_bucket: str,
    target_key: str,
    file_description: str = "file",
) -> None:
    """
    Copy a single file from source to target bucket.
    
    Args:
        source_bucket: Source S3 bucket
        source_key: Source S3 key
        target_bucket: Target S3 bucket
        target_key: Target S3 key
        file_description: Description for logging
    
    Raises:
        RuntimeError: If copy fails
    """
    try:
        # Check if source exists
        try:
            source_metadata = s3_source.head_object(
                Bucket=source_bucket,
                Key=source_key
            )
            source_size = source_metadata["ContentLength"]
            logger.info(f"Copying {file_description}: {source_key} ({source_size:,} bytes)")
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") == "404":
                logger.warning(f"{file_description} not found: {source_key}, skipping")
                return
            raise
        
        # Copy object
        copy_source = {
            "Bucket": source_bucket,
            "Key": source_key
        }
        
        s3_target.copy_object(
            CopySource=copy_source,
            Bucket=target_bucket,
            Key=target_key,
            ServerSideEncryption="AES256",
            TaggingDirective="COPY",
            MetadataDirective="COPY",
        )
        
        # Verify
        target_metadata = s3_target.head_object(
            Bucket=target_bucket,
            Key=target_key
        )
        
        target_size = target_metadata["ContentLength"]
        
        if source_size != target_size:
            raise RuntimeError(
                f"Size mismatch for {file_description}: source={source_size}, target={target_size}"
            )
        
        logger.info(f"✓ {file_description} copied successfully")
        
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_message = e.response.get("Error", {}).get("Message", str(e))
        
        logger.error(
            f"Failed to copy {file_description}: {error_code}: {error_message}",
            exc_info=True
        )
        
        raise RuntimeError(
            f"Failed to copy {file_description}: {error_code}: {error_message}"
        ) from e


@tracer.capture_method
def copy_to_us_west_2(
    source_bucket: str,
    source_key: str,
    agent_id: str,
    user_id: str,
    dockerfile_key: str = None,
    dockerignore_key: str = None,
) -> Dict[str, str]:
    """
    Copy Agent files from ap-northeast-2 to us-west-2.
    
    Copies:
    1. source.zip (required)
    2. Dockerfile (if provided)
    3. .dockerignore (if provided)
    
    Args:
        source_bucket: Source S3 bucket (ap-northeast-2)
        source_key: Source S3 key for ZIP
        agent_id: Agent ID
        user_id: User ID
        dockerfile_key: Optional Dockerfile S3 key
        dockerignore_key: Optional .dockerignore S3 key
    
    Returns:
        Dict with targetBucket, targetKey, and s3Location
    
    Raises:
        RuntimeError: If copy fails
    """
    logger.info(f"Copying agent files from {source_bucket} to us-west-2")
    
    # Target bucket is pre-created by CDK
    target_bucket = TARGET_BUCKET_NAME
    target_key = source_key
    
    try:
        # 1. Copy source.zip (required)
        copy_file_to_us_west_2(
            source_bucket=source_bucket,
            source_key=source_key,
            target_bucket=target_bucket,
            target_key=target_key,
            file_description="source.zip"
        )
        
        # 2. Copy Dockerfile (if provided)
        if dockerfile_key:
            target_dockerfile_key = dockerfile_key
            copy_file_to_us_west_2(
                source_bucket=source_bucket,
                source_key=dockerfile_key,
                target_bucket=target_bucket,
                target_key=target_dockerfile_key,
                file_description="Dockerfile"
            )
        
        # 3. Copy .dockerignore (if provided)
        if dockerignore_key:
            target_dockerignore_key = dockerignore_key
            copy_file_to_us_west_2(
                source_bucket=source_bucket,
                source_key=dockerignore_key,
                target_bucket=target_bucket,
                target_key=target_dockerignore_key,
                file_description=".dockerignore"
            )
        
        s3_location = f"s3://{target_bucket}/{target_key}"
        
        logger.info(f"✓ All agent files copied to us-west-2: {s3_location}")
        
        return {
            "targetBucket": target_bucket,
            "targetKey": target_key,
            "s3Location": s3_location,
        }
    
    except Exception as e:
        error_type = type(e).__name__
        error_message = str(e)
        
        logger.error(
            f"Unexpected error copying to us-west-2: {error_type}: {error_message}",
            exc_info=True,
            extra={
                "error_type": error_type,
                "error_message": error_message,
                "source_bucket": source_bucket,
                "source_key": source_key,
                "target_bucket": target_bucket,
                "target_key": target_key,
            }
        )
        
        raise RuntimeError(
            f"Failed to copy to us-west-2: {error_type}: {error_message}"
        ) from e


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to copy Agent ZIP from ap-northeast-2 to us-west-2.
    
    Expected input:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "sourceBucket": "agentcore-artifacts-ap-northeast-2-{account}",
        "sourceKey": "agents/{userId}/{agentId}/source.zip",
        "deploymentType": "direct_code" | "container",  # Passed through from previous steps
        "agentName": "MyAgent",  # Passed through from previous steps
        "executionRoleArn": "...",  # Passed through from previous steps
        ... (other fields from previous steps)
    }
    
    Output:
    {
        ... (all input fields preserved),
        "targetBucket": "bedrock-agentcore-codebuild-sources-{account}-us-west-2",
        "targetKey": "agents/{userId}/{agentId}/source.zip",
        "s3Location": "s3://bedrock-agentcore-codebuild-sources-{account}-us-west-2/agents/{userId}/{agentId}/source.zip"
    }
    
    CRITICAL: This function preserves all input fields in the output to maintain
    context through Step Function workflow. Fields like deploymentType, agentName,
    executionRoleArn, etc. must be passed through to subsequent steps.
    """
    logger.info("Copying Agent ZIP to us-west-2", extra={"event": event})
    
    agent_id = event.get("agentId")
    user_id = event.get("userId")
    source_bucket = event.get("sourceBucket") or event.get("s3Bucket")
    source_key = event.get("sourceKey") or event.get("s3Key")
    
    if not all([agent_id, user_id, source_bucket, source_key]):
        raise ValueError(
            f"Missing required parameters: agentId={agent_id}, userId={user_id}, "
            f"sourceBucket={source_bucket}, sourceKey={source_key}"
        )
    
    try:
        result = copy_to_us_west_2(
            source_bucket=source_bucket,
            source_key=source_key,
            agent_id=agent_id,
            user_id=user_id,
            dockerfile_key=event.get("dockerfileKey"),
            dockerignore_key=event.get("dockerignoreKey"),
        )
        
        # Preserve all input fields and merge with copy result
        # Copy result fields will override input fields if they have the same key
        return {
            **event,  # Preserve all input fields (deploymentType, agentName, etc.)
            "sourceBucket": source_bucket,  # Normalize field name
            "sourceKey": source_key,  # Normalize field name
            **result,  # Add copy result (targetBucket, targetKey, s3Location)
        }
    
    except Exception as e:
        logger.error(f"Failed to copy to us-west-2: {str(e)}", exc_info=True)
        raise
