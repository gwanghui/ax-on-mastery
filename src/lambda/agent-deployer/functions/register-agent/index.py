"""
Agent Registration Lambda Handler

Automatically registers agents as Gateway targets after deployment.
Triggered by agent deployment completion event.

Event structure:
{
    "agentName": "new_agent",
    "agentDescription": "Agent description",
    "runtimeArn": "arn:aws:bedrock-agentcore:..."
}
"""

import boto3
import json
import os
from datetime import datetime
from typing import Dict, Any

# AWS clients
agentcore_client = boto3.client('bedrock-agentcore-control')
dynamodb = boto3.resource('dynamodb')
cloudwatch = boto3.client('cloudwatch')

# Environment variables
GATEWAY_ID = os.environ.get('GATEWAY_ID')
PROXY_LAMBDA_ARN = os.environ.get('PROXY_LAMBDA_ARN')
AGENTS_TABLE_NAME = os.environ.get('AGENTS_TABLE_NAME')  # Changed from RUNTIME_MAPPING_TABLE

# DynamoDB table
agents_table = dynamodb.Table(AGENTS_TABLE_NAME)  # Changed from mapping_table


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Register agent as Gateway target after deployment.
    
    Args:
        event: Agent deployment event containing agentName, agentDescription, runtimeArn
        context: Lambda context
        
    Returns:
        Response with registration status
    """
    print(f"Received registration event: {json.dumps(event)}")
    
    # Extract event data
    agent_id = event.get('agentId')  # Required for AGENTS_TABLE
    agent_name = event.get('agentName')
    
    # Skip Gateway registration for team supervisors
    # Team supervisors are invoked directly via runtime ARN, not through Gateway
    if agent_name and agent_name.startswith("team_supervisor_"):
        return {
            "message": "Team supervisor skipped - no Gateway registration needed",
            "targetId": "",
            "agentId": event.get("agentId", ""),
            "userId": event.get("userId", ""),
            "agentName": agent_name,
            "runtimeArn": event.get("runtimeArn", ""),
        }
    
    agent_description = event.get('agentDescription', '')
    runtime_arn = event.get('runtimeArn')
    user_id = event.get('userId', '')
    
    # Validate required fields
    if not agent_id:
        error_msg = "Missing required field: agentId"
        print(f"Error: {error_msg}")
        emit_metric('RegistrationError', 1, {'ErrorType': 'MissingAgentId'})
        raise Exception(error_msg)
    
    if not agent_name:
        error_msg = "Missing required field: agentName"
        print(f"Error: {error_msg}")
        emit_metric('RegistrationError', 1, {'ErrorType': 'MissingAgentName'})
        raise Exception(error_msg)
    
    if not runtime_arn:
        error_msg = "Missing required field: runtimeArn"
        print(f"Error: {error_msg}")
        emit_metric('RegistrationError', 1, {'ErrorType': 'MissingRuntimeArn'})
        raise Exception(error_msg)
    
    # Convert agent name to Gateway Target name format
    # Runtime name: [a-zA-Z][a-zA-Z0-9_]{0,47} (underscores allowed)
    # Target name: ([0-9a-zA-Z][-]?){1,100} (hyphens allowed, underscores NOT allowed)
    target_name = agent_name.replace('_', '-')
    print(f"Agent name: {agent_name}, Target name: {target_name}")
    
    try:
        # Step 1: Add target to Gateway
        print(f"Adding Gateway target for agent: {agent_name}")
        
        target_response = agentcore_client.create_gateway_target(
            gatewayIdentifier=GATEWAY_ID,
            name=target_name,  # Use converted name (hyphens instead of underscores)
            targetConfiguration={
                'mcp': {
                    'lambda': {
                        'lambdaArn': PROXY_LAMBDA_ARN,
                        'toolSchema': {
                            'inlinePayload': [{
                                'name': agent_name,  # Tool name can use underscores
                                'description': agent_description or f"Agent: {agent_name}",
                                'inputSchema': {
                                    'type': 'object',
                                    'properties': {
                                        'prompt': {
                                            'type': 'string',
                                            'description': 'User query to the agent'
                                        },
                                        'modelId': {
                                            'type': 'string',
                                            'description': 'Optional model ID to use for processing. If not provided, uses default model.'
                                        },
                                        'workspaceId': {
                                            'type': 'string',
                                            'description': 'Optional workspace ID for RAG agents that need to search documents. Required for agentic-rag agent.'
                                        }
                                    },
                                    'required': ['prompt']
                                }
                            }]
                        }
                    }
                }
            },
            credentialProviderConfigurations=[{
                'credentialProviderType': 'GATEWAY_IAM_ROLE'
            }]
        )
        
        target_id = target_response.get('targetId')
        print(f"Gateway target created successfully: {target_id}")
        
        # Step 2: Update AGENTS_TABLE with targetId
        print(f"Updating AGENTS_TABLE with targetId for agent: {agent_id}")
        
        agents_table.update_item(
            Key={'agentId': agent_id},
            UpdateExpression='SET targetId = :tid, updatedAt = :updated',
            ExpressionAttributeValues={
                ':tid': target_id,
                ':updated': datetime.utcnow().isoformat()
            }
        )
        
        print(f"AGENTS_TABLE updated successfully with targetId: {target_id}")
        
        # Emit success metrics
        emit_metric('RegistrationSuccess', 1)
        emit_metric('RegistrationDuration', 
                   context.get_remaining_time_in_millis() if context else 0)
        
        # Extract agentId and userId from event (passed from previous step)
        agent_id = event.get('agentId', '')
        user_id = event.get('userId', '')
        
        # Return direct object for Step Functions (not HTTP response format)
        return {
            'message': f'Agent {agent_name} registered successfully',
            'targetId': target_id,
            'agentId': agent_id,
            'userId': user_id,
            'agentName': agent_name,
            'runtimeArn': runtime_arn
        }
        
    except agentcore_client.exceptions.ConflictException as e:
        # Target already exists - update it instead of deleting and recreating
        error_msg = f"Gateway target already exists for agent {agent_name}, updating..."
        print(f"Info: {error_msg}")
        emit_metric('RegistrationUpdate', 1, {'ErrorType': 'TargetAlreadyExists'})
        
        # Try to update the existing target
        try:
            agent_id = event.get('agentId', '')
            user_id = event.get('userId', '')
            
            # List targets to find the existing one
            targets_response = agentcore_client.list_gateway_targets(
                gatewayIdentifier=GATEWAY_ID,
                maxResults=100
            )
            
            existing_target_id = None
            for target in targets_response.get('items', []):
                if target.get('name') == target_name:
                    existing_target_id = target.get('targetId')
                    print(f"Found existing target: {target_name} (ID: {existing_target_id})")
                    break
            
            if existing_target_id:
                # Update the existing target (no deletion, no targetId change)
                print(f"Updating existing Gateway target: {existing_target_id}")
                update_response = agentcore_client.update_gateway_target(
                    gatewayIdentifier=GATEWAY_ID,
                    targetId=existing_target_id,
                    name=target_name,
                    targetConfiguration={
                        'mcp': {
                            'lambda': {
                                'lambdaArn': PROXY_LAMBDA_ARN,
                                'toolSchema': {
                                    'inlinePayload': [{
                                        'name': agent_name,
                                        'description': agent_description or f"Agent: {agent_name}",
                                        'inputSchema': {
                                            'type': 'object',
                                            'properties': {
                                                'prompt': {
                                                    'type': 'string',
                                                    'description': 'User query to the agent'
                                                },
                                                'modelId': {
                                                    'type': 'string',
                                                    'description': 'Optional model ID to use for processing. If not provided, uses default model.'
                                                },
                                                'workspaceId': {
                                                    'type': 'string',
                                                    'description': 'Optional workspace ID for RAG agents that need to search documents. Required for agentic-rag agent.'
                                                }
                                            },
                                            'required': ['prompt']
                                        }
                                    }]
                                }
                            }
                        }
                    },
                    credentialProviderConfigurations=[{
                        'credentialProviderType': 'GATEWAY_IAM_ROLE'
                    }]
                )
                
                print(f"Gateway target updated successfully: {existing_target_id}")
                
                # Update AGENTS_TABLE timestamp (targetId remains the same)
                print(f"Updating AGENTS_TABLE timestamp for agent: {agent_id}")
                agents_table.update_item(
                    Key={'agentId': agent_id},
                    UpdateExpression='SET targetId = :tid, updatedAt = :updated',
                    ExpressionAttributeValues={
                        ':tid': existing_target_id,
                        ':updated': datetime.utcnow().isoformat()
                    }
                )
                
                print(f"AGENTS_TABLE updated successfully")
                
                # Return success with existing target ID
                return {
                    'message': f'Agent {agent_name} updated successfully',
                    'targetId': existing_target_id,
                    'agentId': agent_id,
                    'userId': user_id,
                    'agentName': agent_name,
                    'runtimeArn': runtime_arn
                }
            
            # If target not found, update AGENTS_TABLE anyway (target exists but not found in list)
            print(f"Target not found in list, updating AGENTS_TABLE without targetId")
            agents_table.update_item(
                Key={'agentId': agent_id},
                UpdateExpression='SET updatedAt = :updated',
                ExpressionAttributeValues={
                    ':updated': datetime.utcnow().isoformat()
                }
            )
            
            # Return success
            return {
                'message': error_msg,
                'agentId': agent_id,
                'userId': user_id,
                'agentName': agent_name,
                'runtimeArn': runtime_arn
            }
            
        except Exception as lookup_error:
            print(f"Error updating existing target: {str(lookup_error)}")
            # Return success anyway since target exists
            return {
                'message': error_msg,
                'agentId': agent_id,
                'userId': user_id,
                'agentName': agent_name,
                'runtimeArn': runtime_arn
            }
        
    except agentcore_client.exceptions.ResourceNotFoundException as e:
        # Gateway not found
        error_msg = f"Gateway not found: {GATEWAY_ID}"
        print(f"Error: {error_msg}")
        emit_metric('RegistrationError', 1, {'ErrorType': 'GatewayNotFound'})
        raise Exception(error_msg)
        
    except agentcore_client.exceptions.ValidationException as e:
        # Invalid request parameters
        error_msg = f"Validation error: {str(e)}"
        print(f"Error: {error_msg}")
        emit_metric('RegistrationError', 1, {'ErrorType': 'ValidationError'})
        raise Exception(error_msg)
        
    except Exception as e:
        # Unexpected error
        error_msg = f"Unexpected error registering agent: {str(e)}"
        print(f"Error: {error_msg}")
        emit_metric('RegistrationError', 1, {'ErrorType': 'UnexpectedError'})
        raise


def emit_metric(metric_name: str, value: float, dimensions: Dict[str, str] = None) -> None:
    """
    Emit CloudWatch metric for monitoring.
    
    Args:
        metric_name: Name of the metric
        value: Metric value
        dimensions: Optional metric dimensions
    """
    try:
        metric_data = {
            'MetricName': metric_name,
            'Value': value,
            'Unit': 'Count',
            'Timestamp': datetime.utcnow()
        }
        
        if dimensions:
            metric_data['Dimensions'] = [
                {'Name': k, 'Value': v} for k, v in dimensions.items()
            ]
        
        cloudwatch.put_metric_data(
            Namespace='CAESAR/AgentRegistration',
            MetricData=[metric_data]
        )
    except Exception as e:
        # Don't fail the function if metrics fail
        print(f"Warning: Failed to emit metric {metric_name}: {str(e)}")
