import os
import boto3
import botocore
import botocore.config
import genai_core.workspaces
import genai_core.types
import unicodedata

UPLOAD_BUCKET_NAME = os.environ.get("UPLOAD_BUCKET_NAME")
CHATBOT_FILES_BUCKET_NAME = os.environ.get("CHATBOT_FILES_BUCKET_NAME")
# Hmm, why is this below set with 10 * 1000 * 1000 with saying 100Mb limit on UI?
# Fixed it to 100Mb
MAX_FILE_SIZE = 100 * 1000 * 1000  # 100Mb

USE_SIGNATURE_VERSION = True

s3_client = boto3.client(
    "s3",
    config=botocore.config.Config(
        # Presign URLs only work with CMK if sigv4 is used
        # (boto3 default to v2 in some cases)
        signature_version="s3v4" if USE_SIGNATURE_VERSION else None,
    ),
)


def generate_workspace_presigned_post(
    workspace_id: str, file_name: str, expiration=3600
):
    file_name = unicodedata.normalize("NFC", file_name)
    workspace = genai_core.workspaces.get_workspace(workspace_id)
    if not workspace:
        raise genai_core.types.CommonError("Workspace not found")

    file_name = os.path.basename(file_name)
    object_name = f"{workspace_id}/{file_name}"

    conditions = [
        ["content-length-range", 0, MAX_FILE_SIZE],
    ]

    response = s3_client.generate_presigned_post(
        UPLOAD_BUCKET_NAME, object_name, Conditions=conditions, ExpiresIn=expiration
    )

    if not response:
        return None

    response["url"] = f"https://{UPLOAD_BUCKET_NAME}.s3-accelerate.amazonaws.com"

    return response


def generate_user_presigned_post(user_id: str, file_name: str, expiration=3600):
    file_name = unicodedata.normalize("NFC", file_name)
    if not user_id or len(user_id) < 10:
        raise genai_core.types.CommonError("User not set")

    file_name = os.path.basename(file_name)
    object_name = f"private/{user_id}/{file_name}"

    conditions = [
        ["content-length-range", 0, MAX_FILE_SIZE],
    ]

    response = s3_client.generate_presigned_post(
        CHATBOT_FILES_BUCKET_NAME,
        object_name,
        Conditions=conditions,
        ExpiresIn=expiration,
    )

    if not response:
        return None

    response["url"] = f"https://{CHATBOT_FILES_BUCKET_NAME}.s3-accelerate.amazonaws.com"

    return response


def generate_user_presigned_get(user_id: str, file_name: str, expiration=3600):
    file_name = unicodedata.normalize("NFC", file_name)
    if not user_id or len(user_id) < 10:
        raise genai_core.types.CommonError("User not set")

    object_name = f"private/{user_id}/{file_name}"
    try:
        s3_client.head_object(Bucket=CHATBOT_FILES_BUCKET_NAME, Key=object_name)
    except botocore.exceptions.ClientError as e:
        if e.response["Error"]["Code"] == "404":
            raise genai_core.types.CommonError("File does not exist")
        else:
            raise e
    response = s3_client.generate_presigned_url(
        "get_object",
        Params={"Bucket": CHATBOT_FILES_BUCKET_NAME, "Key": object_name},
        ExpiresIn=expiration,
    )

    if not response:
        return None
    return response


def generate_presigned_url_from_s3_uri(s3_uri: str, expiration=3600):
    """
    Generate presigned URL from S3 URI (s3://bucket/key format).

    Args:
        s3_uri: S3 URI in format s3://bucket/key
        expiration: URL expiration time in seconds (default: 1 hour)

    Returns:
        Presigned HTTPS URL

    Raises:
        CommonError: If S3 URI is invalid or object doesn't exist
    """
    if not s3_uri or not s3_uri.startswith("s3://"):
        raise genai_core.types.CommonError("Invalid S3 URI format. Expected s3://bucket/key")

    # Parse S3 URI: s3://bucket/key -> (bucket, key)
    uri_parts = s3_uri[5:].split("/", 1)  # Remove 's3://' and split by first '/'
    if len(uri_parts) != 2:
        raise genai_core.types.CommonError("Invalid S3 URI format. Expected s3://bucket/key")

    bucket_name, object_key = uri_parts

    # Create region-specific S3 client to prevent 307 redirects that lose CORS headers
    # Get AWS region from environment (Lambda automatically sets AWS_REGION)
    aws_region = os.environ.get("AWS_REGION", "ap-northeast-2")

    # Use virtual-hosted-style addressing (bucket.s3.region.amazonaws.com)
    # This ensures CSP compatibility and avoids 307 redirects
    regional_s3_client = boto3.client(
        "s3",
        region_name=aws_region,
        config=botocore.config.Config(
            signature_version="s3v4",
            s3={
                "addressing_style": "virtual",  # Force virtual-hosted-style URLs
            },
        ),
    )

    # Verify object exists
    try:
        regional_s3_client.head_object(Bucket=bucket_name, Key=object_key)
    except botocore.exceptions.ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "404":
            raise genai_core.types.CommonError(f"Object not found: {s3_uri}")
        elif error_code == "403":
            raise genai_core.types.CommonError(f"Access denied to object: {s3_uri}")
        else:
            raise genai_core.types.CommonError(f"Failed to access S3 object: {str(e)}")

    # Generate presigned URL with regional client
    try:
        presigned_url = regional_s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket_name, "Key": object_key},
            ExpiresIn=expiration,
        )
        return presigned_url
    except Exception as e:
        raise genai_core.types.CommonError(f"Failed to generate presigned URL: {str(e)}")

