"""
Custom Resource Lambda to configure S3 bucket with all settings sequentially.
This prevents "conflicting conditional operation" errors by ensuring operations
are executed one at a time with proper error handling and retries.

Includes IAM permission propagation delay handling to prevent 403 Forbidden errors
during initial deployment.
"""

import json
import logging
import time
import boto3
from typing import Any, Dict
from urllib.request import Request, urlopen
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# S3 client will be created per-region as needed
s3_client = None

# IAM propagation delay constants
IAM_PROPAGATION_DELAY = 10  # Initial delay in seconds
MAX_IAM_RETRIES = 12  # Maximum retries for IAM propagation (2 minutes total)


def send_response(
    event: Dict[str, Any],
    context: Any,
    response_status: str,
    response_data: Dict[str, Any],
    physical_resource_id: str,
    reason: str = None,
) -> None:
    """Send response to CloudFormation."""
    response_body = {
        "Status": response_status,
        "Reason": reason or f"See CloudWatch Log Stream: {context.log_stream_name}",
        "PhysicalResourceId": physical_resource_id,
        "StackId": event["StackId"],
        "RequestId": event["RequestId"],
        "LogicalResourceId": event["LogicalResourceId"],
        "Data": response_data,
    }

    logger.info(f"Response body: {json.dumps(response_body)}")

    try:
        req = Request(
            event["ResponseURL"],
            data=json.dumps(response_body).encode("utf-8"),
            headers={"Content-Type": ""},
            method="PUT",
        )
        with urlopen(req) as response:
            logger.info(f"Status code: {response.status}")
    except Exception as e:
        logger.error(f"Failed to send response: {e}")


def get_s3_client(region: str):
    """Get S3 client for the specified region."""
    return boto3.client("s3", region_name=region)


def wait_for_iam_propagation(initial_delay: int = IAM_PROPAGATION_DELAY) -> None:
    """
    Wait for IAM permissions to propagate globally.
    
    IAM uses eventual consistency, so newly created roles and policies
    may not be immediately available across all AWS endpoints.
    
    Args:
        initial_delay: Initial delay in seconds before first operation
    """
    logger.info(f"Waiting {initial_delay}s for IAM permission propagation...")
    time.sleep(initial_delay)


def retry_on_access_denied(func, *args, max_retries: int = MAX_IAM_RETRIES, **kwargs):
    """
    Retry function on AccessDenied/403 errors with exponential backoff.
    
    This handles IAM eventual consistency issues where permissions
    are defined but not yet propagated to all AWS endpoints.
    
    Args:
        func: Function to retry
        max_retries: Maximum number of retry attempts
        *args, **kwargs: Arguments to pass to the function
        
    Returns:
        Result of the function call
        
    Raises:
        Last exception if all retries fail
    """
    last_exception = None
    
    for attempt in range(max_retries):
        try:
            return func(*args, **kwargs)
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            http_status = e.response["ResponseMetadata"]["HTTPStatusCode"]
            
            # Retry on AccessDenied or 403 Forbidden (IAM propagation delay)
            if error_code in ["AccessDenied", "Forbidden"] or http_status == 403:
                last_exception = e
                if attempt < max_retries - 1:
                    wait_time = min(2 ** attempt, 30)  # Exponential backoff, max 30s
                    logger.warning(
                        f"Access denied (attempt {attempt + 1}/{max_retries}), "
                        f"likely IAM propagation delay. Retrying in {wait_time}s... "
                        f"Error: {error_code}"
                    )
                    time.sleep(wait_time)
                else:
                    logger.error(
                        f"Access denied after {max_retries} attempts. "
                        f"IAM permissions may not be properly configured."
                    )
                    raise
            else:
                # Not an IAM propagation issue, raise immediately
                raise
    
    # Should not reach here, but raise last exception if we do
    if last_exception:
        raise last_exception


def wait_for_bucket_exists(bucket_name: str, region: str, max_attempts: int = 10) -> bool:
    """Wait for bucket to be fully created and available."""
    client = get_s3_client(region)
    for attempt in range(max_attempts):
        try:
            client.head_bucket(Bucket=bucket_name)
            logger.info(f"Bucket {bucket_name} is available")
            return True
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "404":
                logger.info(f"Waiting for bucket {bucket_name} (attempt {attempt + 1}/{max_attempts})")
                time.sleep(2)
            else:
                raise
    return False


def create_bucket(bucket_name: str, region: str) -> None:
    """Create S3 bucket in specified region with IAM propagation handling."""
    client = get_s3_client(region)
    
    def _create_bucket():
        if region == "us-east-1":
            client.create_bucket(Bucket=bucket_name)
        else:
            client.create_bucket(
                Bucket=bucket_name,
                CreateBucketConfiguration={"LocationConstraint": region},
            )
        logger.info(f"Created bucket: {bucket_name} in region: {region}")
    
    try:
        # Retry on access denied (IAM propagation delay)
        retry_on_access_denied(_create_bucket)
        
        # Wait for bucket to be fully available
        if not wait_for_bucket_exists(bucket_name, region):
            raise Exception(f"Bucket {bucket_name} not available after creation")
            
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "BucketAlreadyOwnedByYou":
            logger.info(f"Bucket {bucket_name} already exists and is owned by you")
        elif error_code == "BucketAlreadyExists":
            logger.warning(f"Bucket {bucket_name} already exists")
        else:
            raise


def configure_bucket_versioning(bucket_name: str, region: str) -> None:
    """Enable versioning on S3 bucket with retry logic."""
    client = get_s3_client(region)
    max_retries = 5
    for attempt in range(max_retries):
        try:
            client.put_bucket_versioning(
                Bucket=bucket_name,
                VersioningConfiguration={"Status": "Enabled"},
            )
            logger.info(f"Enabled versioning on bucket: {bucket_name}")
            return
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "OperationAborted" and attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff
                logger.warning(
                    f"Conflicting operation on {bucket_name}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
            else:
                raise


def configure_bucket_encryption(bucket_name: str, region: str) -> None:
    """Enable encryption on S3 bucket with retry logic."""
    client = get_s3_client(region)
    max_retries = 5
    for attempt in range(max_retries):
        try:
            client.put_bucket_encryption(
                Bucket=bucket_name,
                ServerSideEncryptionConfiguration={
                    "Rules": [
                        {
                            "ApplyServerSideEncryptionByDefault": {
                                "SSEAlgorithm": "AES256"
                            }
                        }
                    ]
                },
            )
            logger.info(f"Enabled encryption on bucket: {bucket_name}")
            return
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "OperationAborted" and attempt < max_retries - 1:
                wait_time = 2 ** attempt
                logger.warning(
                    f"Conflicting operation on {bucket_name}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
            else:
                raise


def configure_public_access_block(bucket_name: str, region: str) -> None:
    """Block public access on S3 bucket with retry logic."""
    client = get_s3_client(region)
    max_retries = 5
    for attempt in range(max_retries):
        try:
            client.put_public_access_block(
                Bucket=bucket_name,
                PublicAccessBlockConfiguration={
                    "BlockPublicAcls": True,
                    "IgnorePublicAcls": True,
                    "BlockPublicPolicy": True,
                    "RestrictPublicBuckets": True,
                },
            )
            logger.info(f"Configured public access block on bucket: {bucket_name}")
            return
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "OperationAborted" and attempt < max_retries - 1:
                wait_time = 2 ** attempt
                logger.warning(
                    f"Conflicting operation on {bucket_name}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
            else:
                raise


def delete_bucket_contents(bucket_name: str, region: str) -> None:
    """Delete all objects and versions from S3 bucket."""
    client = get_s3_client(region)

    try:
        # Delete all object versions and delete markers
        logger.info(f"Deleting all objects and versions from bucket: {bucket_name}")

        paginator = client.get_paginator('list_object_versions')
        page_iterator = paginator.paginate(Bucket=bucket_name)

        for page in page_iterator:
            objects_to_delete = []

            # Add all versions
            if 'Versions' in page:
                for version in page['Versions']:
                    objects_to_delete.append({
                        'Key': version['Key'],
                        'VersionId': version['VersionId']
                    })

            # Add all delete markers
            if 'DeleteMarkers' in page:
                for marker in page['DeleteMarkers']:
                    objects_to_delete.append({
                        'Key': marker['Key'],
                        'VersionId': marker['VersionId']
                    })

            # Delete objects in batches
            if objects_to_delete:
                logger.info(f"Deleting {len(objects_to_delete)} objects/versions")
                client.delete_objects(
                    Bucket=bucket_name,
                    Delete={'Objects': objects_to_delete}
                )

        logger.info(f"Successfully deleted all contents from bucket: {bucket_name}")

    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "NoSuchBucket":
            logger.info(f"Bucket {bucket_name} does not exist, nothing to delete")
        else:
            raise


def delete_bucket(bucket_name: str, region: str) -> None:
    """Delete S3 bucket after removing all contents."""
    client = get_s3_client(region)

    try:
        # First, delete all bucket contents
        delete_bucket_contents(bucket_name, region)

        # Wait a moment for deletions to propagate
        time.sleep(2)

        # Delete the bucket
        logger.info(f"Deleting bucket: {bucket_name}")
        client.delete_bucket(Bucket=bucket_name)
        logger.info(f"Successfully deleted bucket: {bucket_name}")

    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "NoSuchBucket":
            logger.info(f"Bucket {bucket_name} does not exist, nothing to delete")
        else:
            raise


def handler(event: Dict[str, Any], context: Any) -> None:
    """
    Custom Resource handler for S3 bucket configuration.
    
    Handles CREATE, UPDATE, and DELETE events from CloudFormation.
    Configures bucket with versioning, encryption, and public access block.
    """
    logger.info(f"Received event: {json.dumps(event)}")

    request_type = event["RequestType"]
    resource_properties = event["ResourceProperties"]
    bucket_name = resource_properties["BucketName"]
    region = resource_properties["Region"]
    physical_resource_id = f"S3BucketConfig-{bucket_name}"

    try:
        if request_type == "Create":
            logger.info(f"Creating and configuring S3 bucket: {bucket_name}")
            
            # Wait for IAM permissions to propagate before first operation
            wait_for_iam_propagation()
            
            # Step 1: Create bucket
            create_bucket(bucket_name, region)
            
            # Step 2: Configure versioning (with delay)
            time.sleep(2)
            configure_bucket_versioning(bucket_name, region)
            
            # Step 3: Configure encryption (with delay)
            time.sleep(2)
            configure_bucket_encryption(bucket_name, region)
            
            # Step 4: Configure public access block (with delay)
            time.sleep(2)
            configure_public_access_block(bucket_name, region)
            
            send_response(
                event,
                context,
                "SUCCESS",
                {"BucketName": bucket_name},
                physical_resource_id,
                f"Successfully configured bucket {bucket_name}",
            )

        elif request_type == "Update":
            logger.info(f"Updating S3 bucket configuration: {bucket_name}")
            
            # Update all configurations
            configure_bucket_versioning(bucket_name, region)
            time.sleep(1)
            configure_bucket_encryption(bucket_name, region)
            time.sleep(1)
            configure_public_access_block(bucket_name, region)
            
            send_response(
                event,
                context,
                "SUCCESS",
                {"BucketName": bucket_name},
                physical_resource_id,
                f"Successfully updated bucket {bucket_name}",
            )

        elif request_type == "Delete":
            logger.info(f"Delete requested for bucket: {bucket_name}")

            # Delete bucket and all its contents
            delete_bucket(bucket_name, region)

            send_response(
                event,
                context,
                "SUCCESS",
                {},
                physical_resource_id,
                f"Successfully deleted bucket {bucket_name}",
            )

    except Exception as e:
        logger.error(f"Error: {str(e)}", exc_info=True)
        send_response(
            event,
            context,
            "FAILED",
            {},
            physical_resource_id,
            str(e),
        )
