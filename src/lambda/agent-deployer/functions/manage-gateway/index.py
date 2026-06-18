"""
Custom Resource Lambda to manage BedrockAgentCore Gateway lifecycle.
This ensures proper cleanup by deleting all targets before deleting the gateway.

Includes IAM permission propagation delay handling to prevent AccessDenied errors
during initial deployment.
"""

import json
import logging
import time
import boto3
from typing import Any, Dict, List
from urllib.request import Request, urlopen
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

agentcore_client = boto3.client("bedrock-agentcore-control")

# IAM propagation delay constants
IAM_PROPAGATION_DELAY = 10  # Initial delay in seconds
MAX_IAM_RETRIES = 18  # Maximum retries for IAM propagation (~13 minutes total with exponential backoff)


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
    Retry function on AccessDenied errors with exponential backoff.
    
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
            
            # Retry on AccessDenied (IAM propagation delay)
            if error_code == "AccessDeniedException":
                last_exception = e
                if attempt < max_retries - 1:
                    wait_time = min(2 ** attempt, 60)  # Exponential backoff, max 60s
                    logger.warning(
                        f"Access denied (attempt {attempt + 1}/{max_retries}), "
                        f"likely IAM propagation delay. Retrying in {wait_time}s... "
                        f"Error: {error_code}"
                    )
                    time.sleep(wait_time)
                else:
                    logger.error(
                        f"Access denied after {max_retries} attempts (~13 minutes). "
                        f"IAM permissions may not be properly configured."
                    )
                    raise
            else:
                # Not an IAM propagation issue, raise immediately
                raise
    
    # Should not reach here, but raise last exception if we do
    if last_exception:
        raise last_exception


def wait_for_gateway_ready(gateway_id: str, max_attempts: int = 30) -> bool:
    """Wait for gateway to be in READY state."""
    for attempt in range(max_attempts):
        try:
            response = agentcore_client.get_gateway(gatewayIdentifier=gateway_id)
            status = response.get("status")
            logger.info(f"Gateway {gateway_id} status: {status} (attempt {attempt + 1}/{max_attempts})")
            
            if status == "READY":
                return True
            elif status in ["FAILED", "UPDATE_UNSUCCESSFUL"]:
                logger.error(f"Gateway {gateway_id} in failed state: {status}")
                return False
            
            time.sleep(10)  # Wait 10 seconds between checks
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "ResourceNotFoundException":
                logger.warning(f"Gateway {gateway_id} not found yet")
                time.sleep(10)
            else:
                raise
    
    logger.warning(f"Gateway {gateway_id} did not reach READY state after {max_attempts} attempts")
    return False


def list_all_gateway_targets(gateway_id: str) -> List[Dict[str, Any]]:
    """List all targets for a gateway with pagination and IAM retry logic."""
    targets = []
    next_token = None
    
    def _list_targets():
        nonlocal next_token, targets
        while True:
            try:
                params = {"gatewayIdentifier": gateway_id, "maxResults": 100}
                if next_token:
                    params["nextToken"] = next_token
                
                response = agentcore_client.list_gateway_targets(**params)
                targets.extend(response.get("items", []))
                
                next_token = response.get("nextToken")
                if not next_token:
                    break
            except ClientError as e:
                error_code = e.response["Error"]["Code"]
                if error_code == "ResourceNotFoundException":
                    logger.info(f"Gateway {gateway_id} not found, no targets to list")
                    break
                else:
                    raise
        return targets
    
    # Retry on access denied (IAM propagation delay)
    return retry_on_access_denied(_list_targets)


def delete_gateway_target(gateway_id: str, target_id: str) -> bool:
    """Delete a single gateway target with retry logic."""
    max_retries = 5
    for attempt in range(max_retries):
        try:
            agentcore_client.delete_gateway_target(
                gatewayIdentifier=gateway_id,
                targetId=target_id
            )
            logger.info(f"Deleted gateway target: {target_id}")
            
            # Wait for target deletion to complete
            time.sleep(2)
            return True
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "ResourceNotFoundException":
                logger.info(f"Target {target_id} already deleted")
                return True
            elif error_code == "ConflictException" and attempt < max_retries - 1:
                wait_time = 2 ** attempt
                logger.warning(
                    f"Conflict deleting target {target_id}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
            else:
                raise
    
    return False


def delete_all_gateway_targets(gateway_id: str) -> None:
    """Delete all targets associated with a gateway."""
    logger.info(f"Listing all targets for gateway: {gateway_id}")
    targets = list_all_gateway_targets(gateway_id)
    
    if not targets:
        logger.info(f"No targets found for gateway: {gateway_id}")
        return
    
    logger.info(f"Found {len(targets)} targets to delete")
    
    for target in targets:
        target_id = target.get("targetId")
        target_name = target.get("name", "unknown")
        logger.info(f"Deleting target: {target_name} (ID: {target_id})")
        
        try:
            delete_gateway_target(gateway_id, target_id)
        except Exception as e:
            logger.error(f"Failed to delete target {target_id}: {str(e)}")
            # Continue with other targets even if one fails
    
    # Wait for all deletions to complete
    logger.info("Waiting for all target deletions to complete...")
    time.sleep(5)


def create_gateway(
    gateway_name: str,
    role_arn: str,
    authorizer_type: str,
    protocol_type: str,
    search_type: str,
) -> Dict[str, Any]:
    """Create a BedrockAgentCore Gateway with IAM propagation handling."""
    
    def _create_gateway():
        # Build create_gateway parameters
        # authorizerConfiguration is optional for AWS_IAM per AWS API documentation
        create_params = {
            "name": gateway_name,
            "authorizerType": authorizer_type,
            "protocolType": protocol_type,
            "roleArn": role_arn,
            "protocolConfiguration": {
                "mcp": {
                    "searchType": search_type,
                }
            },
        }
        
        logger.info(f"Creating gateway with params: {json.dumps(create_params, default=str)}")
        
        response = agentcore_client.create_gateway(**create_params)
        
        gateway_id = response.get("gatewayId")
        gateway_arn = response.get("gatewayArn")
        
        logger.info(f"Created gateway: {gateway_name} (ID: {gateway_id})")
        
        # Wait for gateway to be ready
        if wait_for_gateway_ready(gateway_id):
            logger.info(f"Gateway {gateway_id} is ready")
        else:
            logger.warning(f"Gateway {gateway_id} may not be fully ready")
        
        return {
            "gatewayId": gateway_id,
            "gatewayArn": gateway_arn,
            "status": response.get("status"),
        }
    
    try:
        # Retry on access denied (IAM propagation delay)
        return retry_on_access_denied(_create_gateway)
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "ConflictException":
            logger.warning(f"Gateway {gateway_name} already exists")
            # Try to get existing gateway
            try:
                # List gateways to find the existing one
                response = agentcore_client.list_gateways(maxResults=100)
                for gateway in response.get("items", []):
                    if gateway.get("name") == gateway_name:
                        gateway_id = gateway.get("gatewayId")
                        logger.info(f"Found existing gateway: {gateway_name} (ID: {gateway_id})")
                        
                        # Get full gateway details
                        details = agentcore_client.get_gateway(gatewayIdentifier=gateway_id)
                        return {
                            "gatewayId": gateway_id,
                            "gatewayArn": details.get("gatewayArn"),
                            "status": details.get("status"),
                        }
            except Exception as lookup_error:
                logger.error(f"Failed to lookup existing gateway: {str(lookup_error)}")
        raise


def delete_gateway(gateway_id: str) -> None:
    """Delete a BedrockAgentCore Gateway after removing all targets."""
    try:
        # Step 1: Delete all targets first
        logger.info(f"Deleting all targets for gateway: {gateway_id}")
        delete_all_gateway_targets(gateway_id)
        
        # Step 2: Delete the gateway
        logger.info(f"Deleting gateway: {gateway_id}")
        agentcore_client.delete_gateway(gatewayIdentifier=gateway_id)
        logger.info(f"Gateway deletion initiated: {gateway_id}")
        
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "ResourceNotFoundException":
            logger.info(f"Gateway {gateway_id} already deleted")
        else:
            raise


def handler(event: Dict[str, Any], context: Any) -> None:
    """
    Custom Resource handler for BedrockAgentCore Gateway management.
    
    Handles CREATE, UPDATE, and DELETE events from CloudFormation.
    On DELETE, removes all gateway targets before deleting the gateway.
    """
    logger.info(f"Received event: {json.dumps(event)}")

    request_type = event["RequestType"]
    resource_properties = event["ResourceProperties"]
    
    gateway_name = resource_properties["GatewayName"]
    role_arn = resource_properties["RoleArn"]
    authorizer_type = resource_properties.get("AuthorizerType", "AWS_IAM")
    protocol_type = resource_properties.get("ProtocolType", "MCP")
    search_type = resource_properties.get("SearchType", "SEMANTIC")
    
    # Physical resource ID format
    physical_resource_id = f"Gateway-{gateway_name}"

    try:
        if request_type == "Create":
            logger.info(f"Creating gateway: {gateway_name}")
            
            # Wait for IAM permissions to propagate before first operation
            wait_for_iam_propagation()
            
            result = create_gateway(
                gateway_name=gateway_name,
                role_arn=role_arn,
                authorizer_type=authorizer_type,
                protocol_type=protocol_type,
                search_type=search_type,
            )
            
            # Update physical resource ID to include gateway ID
            physical_resource_id = f"Gateway-{result['gatewayId']}"
            
            send_response(
                event,
                context,
                "SUCCESS",
                result,
                physical_resource_id,
                f"Successfully created gateway {gateway_name}",
            )

        elif request_type == "Update":
            logger.info(f"Update requested for gateway: {gateway_name}")
            
            # Extract gateway ID from physical resource ID
            old_physical_id = event.get("PhysicalResourceId", "")
            if old_physical_id.startswith("Gateway-"):
                gateway_id = old_physical_id.replace("Gateway-", "")
                
                # Get current gateway details
                try:
                    response = agentcore_client.get_gateway(gatewayIdentifier=gateway_id)
                    result = {
                        "gatewayId": gateway_id,
                        "gatewayArn": response.get("gatewayArn"),
                        "status": response.get("status"),
                    }
                    
                    send_response(
                        event,
                        context,
                        "SUCCESS",
                        result,
                        old_physical_id,
                        f"Gateway {gateway_name} unchanged (updates not supported)",
                    )
                except ClientError as e:
                    if e.response["Error"]["Code"] == "ResourceNotFoundException":
                        # Gateway was deleted, recreate it
                        logger.warning(f"Gateway {gateway_id} not found, recreating...")
                        result = create_gateway(
                            gateway_name=gateway_name,
                            role_arn=role_arn,
                            authorizer_type=authorizer_type,
                            protocol_type=protocol_type,
                            search_type=search_type,
                        )
                        physical_resource_id = f"Gateway-{result['gatewayId']}"
                        
                        send_response(
                            event,
                            context,
                            "SUCCESS",
                            result,
                            physical_resource_id,
                            f"Recreated gateway {gateway_name}",
                        )
                    else:
                        raise
            else:
                send_response(
                    event,
                    context,
                    "SUCCESS",
                    {},
                    old_physical_id,
                    "Invalid physical resource ID format",
                )

        elif request_type == "Delete":
            logger.info(f"Delete requested for gateway: {gateway_name}")
            
            # Extract gateway ID from physical resource ID
            old_physical_id = event.get("PhysicalResourceId", "")
            if old_physical_id.startswith("Gateway-"):
                gateway_id_or_name = old_physical_id.replace("Gateway-", "")
                logger.info(f"Extracted from PhysicalResourceId: {gateway_id_or_name}")
                
                # Determine if this is a full gateway ID or just a name
                # Full gateway IDs contain a random suffix (e.g., caesar-multi-agent-gateway-kbd43ozh1e)
                # Names don't have the suffix (e.g., caesar-multi-agent-gateway)
                
                gateway_id = None
                
                # First, try to use it as-is (might be a full ID)
                try:
                    response = agentcore_client.get_gateway(gatewayIdentifier=gateway_id_or_name)
                    gateway_id = response.get("gatewayId")
                    logger.info(f"Successfully found gateway using extracted value as ID: {gateway_id}")
                except ClientError as e:
                    if e.response["Error"]["Code"] == "ResourceNotFoundException":
                        # Not found by ID, it might be just a name - search by name
                        logger.info(f"Not found as ID, searching by name: {gateway_id_or_name}")
                        try:
                            response = agentcore_client.list_gateways(maxResults=100)
                            for gateway in response.get("items", []):
                                if gateway.get("name") == gateway_id_or_name:
                                    gateway_id = gateway.get("gatewayId")
                                    logger.info(f"Found gateway by name '{gateway_id_or_name}' -> ID: {gateway_id}")
                                    break
                            
                            if not gateway_id:
                                logger.info(f"Gateway '{gateway_id_or_name}' not found by name either, already deleted")
                        except Exception as list_error:
                            logger.warning(f"Failed to list gateways: {str(list_error)}")
                    else:
                        # Some other error, log but continue
                        logger.warning(f"Error checking gateway: {str(e)}")
                
                # Delete gateway if found
                if gateway_id:
                    logger.info(f"Proceeding to delete gateway ID: {gateway_id}")
                    delete_gateway(gateway_id)
                else:
                    logger.info(f"Gateway not found, considering it already deleted")
            else:
                logger.warning(f"Invalid physical resource ID format: {old_physical_id}")
            
            send_response(
                event,
                context,
                "SUCCESS",
                {},
                old_physical_id,
                f"Gateway {gateway_name} deleted successfully",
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
