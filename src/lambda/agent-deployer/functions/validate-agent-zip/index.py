"""
Lambda function to validate Agent zip file structure and required files.

This function checks:
1. Zip file size (< 200MB)
2. Required files existence:
   - Python file with BedrockAgentCoreApp import
   - requirements.txt with bedrock-agentcore
   - @app.entrypoint decorator
   - app.run() call
"""

import os
import json
import zipfile
import tempfile
import re
from typing import Dict, List, Any
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import boto3

logger = Logger()
tracer = Tracer()

# S3 bucket is in us-west-2 for AgentCore compatibility
s3_client = boto3.client("s3", region_name="us-west-2")

# Maximum zip file size: 200MB
MAX_ZIP_SIZE_BYTES = 200 * 1024 * 1024

# Required patterns to find in Python files
REQUIRED_PATTERNS = {
    "bedrock_agentcore_import": r"from\s+bedrock_agentcore\s+import\s+BedrockAgentCoreApp",
    "app_initialization": r"app\s*=\s*BedrockAgentCoreApp\s*\(",
    "entrypoint_decorator": r"@app\.entrypoint",
    "app_run": r"app\.run\s*\(",
}


@tracer.capture_method
def download_zip_from_s3(bucket: str, key: str) -> str:
    """Download zip file from S3 to temporary directory."""
    logger.info(f"Downloading zip file from s3://{bucket}/{key}")
    
    # Create temporary file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    temp_file_path = temp_file.name
    temp_file.close()
    
    try:
        s3_client.download_file(bucket, key, temp_file_path)
        logger.info(f"Downloaded to {temp_file_path}")
        return temp_file_path
    except Exception as e:
        logger.error(f"Failed to download zip file: {str(e)}")
        if os.path.exists(temp_file_path):
            os.unlink(temp_file_path)
        raise


@tracer.capture_method
def validate_zip_size(zip_path: str) -> Dict[str, Any]:
    """Validate zip file size."""
    file_size = os.path.getsize(zip_path)
    logger.info(f"Zip file size: {file_size} bytes ({file_size / 1024 / 1024:.2f} MB)")
    
    if file_size > MAX_ZIP_SIZE_BYTES:
        return {
            "valid": False,
            "error": f"Zip file size ({file_size / 1024 / 1024:.2f} MB) exceeds maximum allowed size (200 MB)",
        }
    
    return {"valid": True}


@tracer.capture_method
def find_python_files(zip_file: zipfile.ZipFile) -> List[str]:
    """Find all Python files in the zip."""
    python_files = [
        name for name in zip_file.namelist()
        if name.endswith(".py") and not name.startswith("__pycache__")
    ]
    logger.info(f"Found {len(python_files)} Python files")
    return python_files


@tracer.capture_method
def check_requirements_txt(zip_file: zipfile.ZipFile) -> Dict[str, Any]:
    """Check if requirements.txt exists and contains bedrock-agentcore."""
    requirements_files = [
        name for name in zip_file.namelist()
        if name.endswith("requirements.txt")
    ]
    
    if not requirements_files:
        return {
            "valid": False,
            "error": "requirements.txt not found in zip file",
        }
    
    # Check if bedrock-agentcore is in requirements.txt
    for req_file in requirements_files:
        content = zip_file.read(req_file).decode("utf-8")
        if "bedrock-agentcore" in content.lower():
            logger.info(f"Found bedrock-agentcore in {req_file}")
            
            # Normalize the requirements.txt path for built.zip structure
            normalized_path = req_file
            path_parts = req_file.split('/')
            
            # Find the agent folder (skip common parent folders)
            agent_folder_idx = -1
            for i, part in enumerate(path_parts[:-1]):  # Exclude filename
                if part not in ['test-agents', 'agents', 'src']:
                    agent_folder_idx = i
                    break
            
            if agent_folder_idx >= 0:
                normalized_path = '/'.join(path_parts[agent_folder_idx:])
                logger.info(f"Normalized requirements path: {req_file} -> {normalized_path}")
            
            return {"valid": True, "requirementsFile": normalized_path}  # Use camelCase
    
    return {
        "valid": False,
        "error": "bedrock-agentcore not found in requirements.txt",
    }


@tracer.capture_method
def validate_python_file(zip_file: zipfile.ZipFile, python_file: str) -> Dict[str, Any]:
    """Validate a Python file for required AgentCore patterns."""
    try:
        content = zip_file.read(python_file).decode("utf-8")
        
        # Check for required patterns
        found_patterns = {}
        for pattern_name, pattern in REQUIRED_PATTERNS.items():
            if re.search(pattern, content, re.MULTILINE):
                found_patterns[pattern_name] = True
                logger.debug(f"Found pattern '{pattern_name}' in {python_file}")
            else:
                found_patterns[pattern_name] = False
        
        # Check if all required patterns are found
        all_found = all(found_patterns.values())
        
        return {
            "valid": all_found,
            "file": python_file,
            "patterns": found_patterns,
        }
    except Exception as e:
        logger.error(f"Error validating {python_file}: {str(e)}")
        return {
            "valid": False,
            "file": python_file,
            "error": str(e),
        }


@tracer.capture_method
def find_entrypoint_file(zip_file: zipfile.ZipFile) -> Dict[str, Any]:
    """Find the entrypoint Python file with all required patterns."""
    python_files = find_python_files(zip_file)
    
    if not python_files:
        return {
            "valid": False,
            "error": "No Python files found in zip",
        }
    
    # Check each Python file for required patterns
    valid_files = []
    for py_file in python_files:
        result = validate_python_file(zip_file, py_file)
        if result["valid"]:
            valid_files.append(py_file)
            logger.info(f"Valid entrypoint file found: {py_file}")
    
    if not valid_files:
        return {
            "valid": False,
            "error": "No valid entrypoint file found. Required: BedrockAgentCoreApp import, @app.entrypoint decorator, and app.run() call",
        }
    
    # Normalize the entrypoint path for built.zip structure
    # The buildspec strips parent directories and keeps only the agent folder
    # Example: test-agents/my_first_agent/agentcore_wrapper.py -> my_first_agent/agentcore_wrapper.py
    entrypoint_path = valid_files[0]
    
    # Find the agent folder name (the deepest folder before the filename)
    # Split path and find the agent root folder
    path_parts = entrypoint_path.split('/')
    
    # Find the agent folder (typically the second-to-last or third-to-last directory)
    # Look for common agent folder patterns
    agent_folder_idx = -1
    for i, part in enumerate(path_parts[:-1]):  # Exclude filename
        # Skip common parent folders
        if part not in ['test-agents', 'agents', 'src']:
            agent_folder_idx = i
            break
    
    if agent_folder_idx >= 0:
        # Reconstruct path starting from agent folder
        normalized_path = '/'.join(path_parts[agent_folder_idx:])
        logger.info(f"Normalized entrypoint path: {entrypoint_path} -> {normalized_path}")
        entrypoint_path = normalized_path
    else:
        logger.warning(f"Could not normalize path, using original: {entrypoint_path}")
    
    logger.info(f"Selected entrypoint: {entrypoint_path}")
    
    # Return the first valid file as entrypoint (with normalized path)
    return {
        "valid": True,
        "entrypointFile": entrypoint_path,  # Normalized path for built.zip
        "allValidFiles": valid_files,
    }


@tracer.capture_method
def validate_zip_structure(zip_path: str) -> Dict[str, Any]:
    """Validate the complete zip file structure."""
    try:
        with zipfile.ZipFile(zip_path, "r") as zip_file:
            # Check requirements.txt
            req_result = check_requirements_txt(zip_file)
            if not req_result["valid"]:
                return req_result
            
            # Find entrypoint file
            entrypoint_result = find_entrypoint_file(zip_file)
            if not entrypoint_result["valid"]:
                return entrypoint_result
            
            return {
                "valid": True,
                "entrypointFile": entrypoint_result["entrypointFile"],
                "requirementsFile": req_result["requirementsFile"],  # Use camelCase
            }
    except zipfile.BadZipFile:
        return {
            "valid": False,
            "error": "Invalid zip file format",
        }
    except Exception as e:
        logger.error(f"Error validating zip structure: {str(e)}")
        return {
            "valid": False,
            "error": f"Validation error: {str(e)}",
        }


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to validate Agent zip file.
    
    Expected input from EventBridge (S3 Object Created event):
    {
        "bucket": {
            "name": "bucket-name"
        },
        "object": {
            "key": "agents/{userId}/{agentId}/source.zip",
            "size": 12345
        },
        "request-id": "...",
        "requester": "...",
        "source-ip-address": "...",
        "reason": "PutObject"
    }
    
    Output (preserves input structure + adds validation results):
    {
        "bucket": {
            "name": "bucket-name"
        },
        "object": {
            "key": "agents/{userId}/{agentId}/source.zip",
            "size": 12345
        },
        "request-id": "...",
        "requester": "...",
        "source-ip-address": "...",
        "reason": "PutObject",
        "valid": true/false,
        "entrypointFile": "agentcore_wrapper.py",
        "requirementsFile": "requirements.txt",
        "error": "error message if invalid"
    }
    """
    logger.info("Starting agent zip validation", extra={"event": event})
    
    # Extract S3 bucket and key from EventBridge event format
    try:
        s3_bucket = event.get("bucket", {}).get("name")
        s3_key = event.get("object", {}).get("key")
    except Exception as e:
        logger.error(f"Failed to parse EventBridge event: {str(e)}")
        return {
            **event,  # Preserve input event
            "valid": False,
            "error": f"Invalid event format: {str(e)}",
        }
    
    if not all([s3_bucket, s3_key]):
        return {
            **event,  # Preserve input event
            "valid": False,
            "error": "Missing required parameters: bucket.name, object.key",
        }
    
    # Parse S3 key to extract userId and agentId
    # Expected format: agents/{userId}/{agentId}/source.zip
    try:
        key_parts = s3_key.split("/")
        if len(key_parts) != 4 or key_parts[0] != "agents" or key_parts[3] != "source.zip":
            return {
                **event,  # Preserve input event
                "valid": False,
                "error": f"Invalid S3 key format. Expected: agents/{{userId}}/{{agentId}}/source.zip, got: {s3_key}",
            }
        
        user_id = key_parts[1]
        agent_id = key_parts[2]
        
        logger.info(f"Parsed S3 key: userId={user_id}, agentId={agent_id}")
    except Exception as e:
        logger.error(f"Failed to parse S3 key: {str(e)}")
        return {
            **event,  # Preserve input event
            "valid": False,
            "error": f"Failed to parse S3 key: {str(e)}",
        }
    
    zip_path = None
    try:
        # Download zip file from S3
        zip_path = download_zip_from_s3(s3_bucket, s3_key)
        
        # Validate zip size
        size_result = validate_zip_size(zip_path)
        if not size_result["valid"]:
            return {
                **event,  # Preserve input event
                **size_result,
            }
        
        # Validate zip structure
        structure_result = validate_zip_structure(zip_path)
        
        # Return input event + validation results
        return {
            **event,  # Preserve input event (bucket, object, etc.)
            **structure_result,  # Add validation results (valid, entrypointFile, etc.)
        }
    
    except Exception as e:
        logger.error(f"Unexpected error during validation: {str(e)}", exc_info=True)
        return {
            **event,  # Preserve input event
            "valid": False,
            "error": f"Validation failed: {str(e)}",
        }
    
    finally:
        # Clean up temporary file
        if zip_path and os.path.exists(zip_path):
            try:
                os.unlink(zip_path)
                logger.debug(f"Cleaned up temporary file: {zip_path}")
            except Exception as e:
                logger.warning(f"Failed to clean up temporary file: {str(e)}")
