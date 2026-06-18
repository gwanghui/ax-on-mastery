"""
Lambda function to prepare Dockerfile for container builds.

This function:
1. Checks if user provided a custom Dockerfile in the uploaded ZIP
2. If not, generates a default Dockerfile using AgentCore base image
3. Supports nested directory structures and automatic module path calculation
4. Uploads the Dockerfile and .dockerignore to S3 for CodeBuild to use
"""

import os
import json
import zipfile
import tempfile
from typing import Dict, Any, Tuple, Optional
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import boto3

logger = Logger()
tracer = Tracer()

s3_client = boto3.client("s3")

# .dockerignore template for optimized builds
DOCKERIGNORE_TEMPLATE = """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
*.egg-info/
dist/
build/

# Virtual environments
.venv/
venv/
ENV/
env/

# IDE
.vscode/
.idea/
*.swp
*.swo
*.sublime-*

# Git
.git/
.gitignore
.gitattributes

# Tests
tests/
test_*.py
*_test.py
pytest.ini
.pytest_cache/

# Documentation
docs/
*.md
README*

# OS
.DS_Store
Thumbs.db
*.log

# AgentCore config
.bedrock_agentcore.yaml

# Build artifacts
*.zip
Dockerfile
.dockerignore
"""


@tracer.capture_method
def calculate_module_path(agent_file_path: str) -> Tuple[str, str, bool]:
    """
    Calculate Python module path from file path within ZIP.
    
    Args:
        agent_file_path: Relative path within ZIP (e.g., "src/agents/my_agent.py" or "agent.py")
    
    Returns:
        Tuple of (module_path, agent_filename, is_nested)
        - module_path: Python module path (e.g., "src.agents.my_agent")
        - agent_filename: Just the filename (e.g., "my_agent.py")
        - is_nested: True if in subdirectory, False if at root
    
    Raises:
        ValueError: If directory names contain hyphens (invalid in Python)
    """
    # Normalize path separators
    agent_file_path = agent_file_path.replace("\\", "/")
    
    # Split into directory parts and filename
    path_parts = agent_file_path.split("/")
    agent_filename = path_parts[-1]
    directory_parts = path_parts[:-1]
    
    # Check if nested
    is_nested = len(directory_parts) > 0
    
    # Validate directory names (no hyphens allowed in Python module paths)
    for part in directory_parts:
        if "-" in part:
            raise ValueError(
                f"Directory name '{part}' contains hyphens which are not valid in Python module paths. "
                f"Please rename '{part}' to '{part.replace('-', '_')}' or move your agent file to a "
                f"directory with valid Python identifiers (use underscores instead)."
            )
    
    # Calculate module path
    if is_nested:
        # "src/agents/my_agent.py" -> "src.agents.my_agent"
        module_name = agent_filename.replace(".py", "")
        module_parts = directory_parts + [module_name]
        module_path = ".".join(module_parts)
    else:
        # "agent.py" -> "agent"
        module_path = agent_filename.replace(".py", "")
    
    logger.info(f"Calculated module path: {agent_file_path} -> {module_path}")
    
    return module_path, agent_filename, is_nested


@tracer.capture_method
def find_entrypoint_file(bucket: str, key: str) -> Optional[str]:
    """
    Find the Python file containing @app.entrypoint decorator.
    
    Args:
        bucket: S3 bucket name
        key: S3 key to ZIP file
    
    Returns:
        Relative path to entrypoint file within ZIP, or None if not found
    """
    try:
        # Download ZIP to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:
            s3_client.download_fileobj(bucket, key, tmp_file)
            tmp_path = tmp_file.name
        
        entrypoint_file = None
        
        with zipfile.ZipFile(tmp_path, 'r') as zip_ref:
            # Look for Python files
            python_files = [f for f in zip_ref.namelist() if f.endswith('.py') and not f.startswith('__')]
            
            logger.info(f"Found {len(python_files)} Python files in ZIP")
            
            # Check each Python file for @app.entrypoint
            for py_file in python_files:
                try:
                    content = zip_ref.read(py_file).decode('utf-8')
                    if '@app.entrypoint' in content or 'BedrockAgentCoreApp' in content:
                        entrypoint_file = py_file
                        logger.info(f"Found entrypoint file: {py_file}")
                        break
                except Exception as e:
                    logger.warning(f"Could not read {py_file}: {str(e)}")
                    continue
            
            # Fallback: look for common names
            if not entrypoint_file:
                common_names = ['agent.py', 'main.py', 'app.py', 'handler.py']
                for name in common_names:
                    if name in python_files:
                        entrypoint_file = name
                        logger.info(f"Using fallback entrypoint: {name}")
                        break
            
            # Last resort: use first Python file at root level
            if not entrypoint_file:
                root_files = [f for f in python_files if '/' not in f]
                if root_files:
                    entrypoint_file = root_files[0]
                    logger.warning(f"No entrypoint found, using first root file: {entrypoint_file}")
        
        # Cleanup
        os.unlink(tmp_path)
        
        return entrypoint_file
    
    except Exception as e:
        logger.error(f"Error finding entrypoint file: {str(e)}", exc_info=True)
        return None


@tracer.capture_method
def check_requirements_file(bucket: str, key: str) -> bool:
    """Check if the uploaded ZIP contains requirements.txt."""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:
            s3_client.download_fileobj(bucket, key, tmp_file)
            tmp_path = tmp_file.name
        
        has_requirements = False
        with zipfile.ZipFile(tmp_path, 'r') as zip_ref:
            file_list = zip_ref.namelist()
            has_requirements = 'requirements.txt' in file_list
            
            if has_requirements:
                logger.info("requirements.txt found in ZIP")
        
        os.unlink(tmp_path)
        return has_requirements
    
    except Exception as e:
        logger.error(f"Error checking for requirements.txt: {str(e)}", exc_info=True)
        return False


@tracer.capture_method
def generate_dockerfile(module_path: str, has_requirements: bool, is_nested: bool) -> str:
    """
    Generate Dockerfile with proper module path.
    
    Args:
        module_path: Python module path (e.g., "src.agents.my_agent" or "agent")
        has_requirements: Whether requirements.txt exists
        is_nested: Whether agent is in subdirectory
    
    Returns:
        Dockerfile content as string
    """
    dockerfile = """FROM public.ecr.aws/docker/library/python:3.11-slim

WORKDIR /app

"""
    
    # Add requirements installation if needed
    if has_requirements:
        dockerfile += """# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

"""
    
    # Copy all code
    dockerfile += """# Copy all agent code
COPY . .

# Expose port for AgentCore Runtime
EXPOSE 8080

"""
    
    # Add CMD with module path
    # Use -m flag for proper Python module execution
    dockerfile += f"""# Run agent using Python module path
CMD ["python", "-m", "{module_path}"]
"""
    
    return dockerfile


@tracer.capture_method
def upload_dockerignore(bucket: str, agent_id: str, user_id: str) -> str:
    """Upload .dockerignore to S3 for optimized builds."""
    dockerignore_key = f"agents/{user_id}/{agent_id}/.dockerignore"
    
    try:
        s3_client.put_object(
            Bucket=bucket,
            Key=dockerignore_key,
            Body=DOCKERIGNORE_TEMPLATE.encode('utf-8'),
            ContentType='text/plain'
        )
        
        logger.info(f".dockerignore uploaded to s3://{bucket}/{dockerignore_key}")
        return dockerignore_key
    
    except Exception as e:
        logger.error(f"Failed to upload .dockerignore: {str(e)}", exc_info=True)
        # Non-critical, continue without .dockerignore
        return None


@tracer.capture_method
def check_custom_dockerfile(bucket: str, key: str) -> bool:
    """Check if the uploaded ZIP contains a custom Dockerfile."""
    try:
        # Download ZIP to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:
            s3_client.download_fileobj(bucket, key, tmp_file)
            tmp_path = tmp_file.name
        
        # Check if Dockerfile exists in ZIP
        has_dockerfile = False
        with zipfile.ZipFile(tmp_path, 'r') as zip_ref:
            file_list = zip_ref.namelist()
            # Check for Dockerfile at root level
            has_dockerfile = 'Dockerfile' in file_list or 'dockerfile' in file_list
            
            if has_dockerfile:
                logger.info(f"Custom Dockerfile found in ZIP: {file_list}")
        
        # Cleanup
        os.unlink(tmp_path)
        
        return has_dockerfile
    
    except Exception as e:
        logger.error(f"Error checking for Dockerfile: {str(e)}", exc_info=True)
        # If we can't check, assume no custom Dockerfile
        return False


@tracer.capture_method
def upload_dockerfile(bucket: str, agent_id: str, user_id: str, dockerfile_content: str) -> str:
    """Upload generated Dockerfile to S3."""
    dockerfile_key = f"agents/{user_id}/{agent_id}/Dockerfile"
    
    try:
        s3_client.put_object(
            Bucket=bucket,
            Key=dockerfile_key,
            Body=dockerfile_content.encode('utf-8'),
            ContentType='text/plain'
        )
        
        logger.info(f"Dockerfile uploaded to s3://{bucket}/{dockerfile_key}")
        return dockerfile_key
    
    except Exception as e:
        logger.error(f"Failed to upload Dockerfile: {str(e)}", exc_info=True)
        raise


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to prepare Dockerfile for container builds.
    
    This function now supports:
    - Nested directory structures (e.g., src/agents/my_agent.py)
    - Automatic Python module path calculation
    - Directory name validation (no hyphens)
    - .dockerignore generation for optimized builds
    - Automatic entrypoint detection
    
    Expected input:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "s3Bucket": "bucket-name",
        "s3Key": "agents/{userId}/{agentId}/source.zip",
        "deploymentType": "container",
        ...
    }
    
    Output:
    {
        ...event,
        "hasCustomDockerfile": true/false,
        "dockerfileKey": "agents/{userId}/{agentId}/Dockerfile" (if generated),
        "entrypointFile": "src/agents/my_agent.py" (detected entrypoint),
        "modulePath": "src.agents.my_agent" (calculated module path),
        "isNested": true/false (whether in subdirectory)
    }
    """
    logger.info("Preparing Dockerfile with nested directory support", extra={"event": event})
    
    agent_id = event.get("agentId")
    user_id = event.get("userId")
    s3_bucket = event.get("s3Bucket")
    s3_key = event.get("s3Key")
    
    if not all([agent_id, user_id, s3_bucket, s3_key]):
        error_msg = f"Missing required fields: agentId={agent_id}, userId={user_id}, bucket={s3_bucket}, key={s3_key}"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    try:
        # Check if user provided custom Dockerfile
        has_custom = check_custom_dockerfile(s3_bucket, s3_key)
        
        result = {
            **event,
            "hasCustomDockerfile": has_custom,
        }
        
        if has_custom:
            logger.info("Custom Dockerfile found in ZIP, will be used by CodeBuild")
            return result
        
        # Generate default Dockerfile with nested directory support
        logger.info("No custom Dockerfile found, generating with module path detection")
        
        # Step 1: Find entrypoint file
        entrypoint_file = find_entrypoint_file(s3_bucket, s3_key)
        if not entrypoint_file:
            error_msg = "Could not find Python entrypoint file with @app.entrypoint decorator"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.info(f"Detected entrypoint file: {entrypoint_file}")
        
        # Step 2: Calculate module path
        try:
            module_path, agent_filename, is_nested = calculate_module_path(entrypoint_file)
        except ValueError as e:
            # Re-raise validation errors (e.g., hyphens in directory names)
            logger.error(f"Module path validation failed: {str(e)}")
            raise
        
        # Step 3: Check for requirements.txt
        has_requirements = check_requirements_file(s3_bucket, s3_key)
        
        # Step 4: Generate Dockerfile
        dockerfile_content = generate_dockerfile(module_path, has_requirements, is_nested)
        
        # Step 5: Upload Dockerfile
        dockerfile_key = upload_dockerfile(s3_bucket, agent_id, user_id, dockerfile_content)
        
        # Step 6: Upload .dockerignore for optimized builds
        dockerignore_key = upload_dockerignore(s3_bucket, agent_id, user_id)
        
        # Add metadata to result
        result.update({
            "dockerfileKey": dockerfile_key,
            "entrypointFile": entrypoint_file,
            "modulePath": module_path,
            "isNested": is_nested,
            "hasRequirements": has_requirements,
        })
        
        if dockerignore_key:
            result["dockerignoreKey"] = dockerignore_key
        
        logger.info(
            "Dockerfile prepared successfully",
            extra={
                "entrypoint": entrypoint_file,
                "modulePath": module_path,
                "isNested": is_nested,
                "hasRequirements": has_requirements,
            }
        )
        
        return result
    
    except Exception as e:
        logger.error(f"Failed to prepare Dockerfile: {str(e)}", exc_info=True)
        raise
