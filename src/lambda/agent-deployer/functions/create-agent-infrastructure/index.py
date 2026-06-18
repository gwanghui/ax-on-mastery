"""
Lambda function to create Agent infrastructure (IAM Role and ECR Repository).

This function creates:
1. IAM Execution Role for AgentCore Runtime
2. ECR Repository for container deployments (if deployment_type is 'container')
3. Updates OpenSearch Data Access Policy to grant access to the execution role
"""

import os
import json
import re
from typing import Dict, Any, Optional
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
import boto3
from botocore.exceptions import ClientError

logger = Logger()
tracer = Tracer()

# AgentCore is only available in specific regions
AGENTCORE_REGION = os.environ.get("AGENTCORE_REGION", "us-west-2")

# Create clients
iam_client = boto3.client("iam")
ecr_client = boto3.client("ecr", region_name="us-west-2")  # ECR in us-west-2 (same as AgentCore)
dynamodb = boto3.resource("dynamodb")

AGENTS_TABLE_NAME = os.environ["AGENTS_TABLE_NAME"]
AWS_ACCOUNT_ID = os.environ.get("AWS_ACCOUNT_ID", "")
AWS_REGION = os.environ.get("AWS_REGION", "")  # Lambda runtime provides this automatically


def sanitize_agent_name_for_ecr(agent_name: str) -> str:
    """Sanitize agent name for ECR repository naming.
    
    ECR repository naming rules:
    - Lowercase letters, numbers, hyphens, underscores, and forward slashes
    - 2-256 characters
    - Must start with a letter or number
    
    Args:
        agent_name: Original agent name
        
    Returns:
        Sanitized repository name
    """
    # Convert to lowercase
    name = agent_name.lower()
    
    # Replace spaces and special characters with hyphens
    name = re.sub(r'[^a-z0-9-_/]', '-', name)
    
    # Remove consecutive hyphens
    name = re.sub(r'-+', '-', name)
    
    # Remove leading/trailing hyphens
    name = name.strip('-')
    
    # Ensure it starts with alphanumeric
    if name and not name[0].isalnum():
        name = 'agent-' + name
    
    # Limit length to 256 characters
    name = name[:256]
    
    # Fallback if empty
    if not name:
        name = 'agent'
    
    return name


@tracer.capture_method
def create_ecr_repository(agent_name: str, agent_id: str) -> Dict[str, str]:
    """Create ECR repository for agent container images in us-west-2.
    
    Args:
        agent_name: Agent name (used for repository naming)
        agent_id: Agent ID (used for tagging)
        
    Returns:
        Dict with repositoryUri and repositoryArn
    """
    # Sanitize agent name for ECR repository naming
    sanitized_name = sanitize_agent_name_for_ecr(agent_name)
    repository_name = f"bedrock-agentcore-{sanitized_name}"
    
    try:
        logger.info(f"Creating ECR repository: {repository_name} (from agentName: {agent_name}) in us-west-2")
        
        response = ecr_client.create_repository(
            repositoryName=repository_name,
            imageScanningConfiguration={
                "scanOnPush": True
            },
            imageTagMutability="MUTABLE",
            encryptionConfiguration={
                "encryptionType": "AES256"
            },
            tags=[
                {"Key": "ManagedBy", "Value": "CAESAR"},
                {"Key": "AgentId", "Value": agent_id},
                {"Key": "AgentName", "Value": agent_name},
            ]
        )
        
        repository_uri = response["repository"]["repositoryUri"]
        repository_arn = response["repository"]["repositoryArn"]
        
        logger.info(f"ECR repository created: {repository_uri}")
        
        # Set lifecycle policy
        try:
            ecr_client.put_lifecycle_policy(
                repositoryName=repository_name,
                lifecyclePolicyText=json.dumps({
                    "rules": [
                        {
                            "rulePriority": 1,
                            "description": "Remove untagged images after 7 days",
                            "selection": {
                                "tagStatus": "untagged",
                                "countType": "sinceImagePushed",
                                "countUnit": "days",
                                "countNumber": 7
                            },
                            "action": {
                                "type": "expire"
                            }
                        },
                        {
                            "rulePriority": 2,
                            "description": "Keep last 10 images",
                            "selection": {
                                "tagStatus": "any",
                                "countType": "imageCountMoreThan",
                                "countNumber": 10
                            },
                            "action": {
                                "type": "expire"
                            }
                        }
                    ]
                })
            )
            logger.info(f"Lifecycle policy set for {repository_name}")
        except Exception as e:
            logger.warning(f"Failed to set lifecycle policy: {str(e)}")
        
        # Set repository policy to allow AgentCore service principal
        try:
            ecr_client.set_repository_policy(
                repositoryName=repository_name,
                policyText=json.dumps({
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Sid": "AllowAgentCorePull",
                            "Effect": "Allow",
                            "Principal": {
                                "Service": "bedrock-agentcore.amazonaws.com"
                            },
                            "Action": [
                                "ecr:GetDownloadUrlForLayer",
                                "ecr:BatchGetImage",
                                "ecr:BatchCheckLayerAvailability"
                            ]
                        }
                    ]
                })
            )
            logger.info(f"Repository policy set for {repository_name}")
        except Exception as e:
            logger.warning(f"Failed to set repository policy: {str(e)}")
        
        return {
            "repositoryUri": repository_uri,
            "repositoryArn": repository_arn,
            "repositoryName": repository_name,
        }
    
    except ecr_client.exceptions.RepositoryAlreadyExistsException:
        logger.info(
            f"✓ ECR repository already exists (reusing): {repository_name} "
            f"for agentName: {agent_name}, agentId: {agent_id}"
        )
        response = ecr_client.describe_repositories(repositoryNames=[repository_name])
        repository = response["repositories"][0]
        return {
            "repositoryUri": repository["repositoryUri"],
            "repositoryArn": repository["repositoryArn"],
            "repositoryName": repository_name,
        }
    except ClientError as e:
        logger.error(f"Failed to create ECR repository: {str(e)}", exc_info=True)
        raise


@tracer.capture_method
def create_execution_role(agent_id: str, agent_name: str, deployment_type: str = "direct_code", opensearch_collection_id: Optional[str] = None) -> Dict[str, str]:
    """Create IAM execution role for AgentCore Runtime.
    
    Args:
        agent_id: Unique identifier for the agent
        agent_name: Agent name (used for ECR repository naming)
        deployment_type: Either 'direct_code' or 'container'
        opensearch_collection_id: OpenSearch collection ID (if available) for least-privilege IAM policy
    """
    role_name = f"agent-{agent_id}-execution"
    
    # Trust policy for AgentCore with account and region restrictions
    trust_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "AssumeRolePolicy",
                "Effect": "Allow",
                "Principal": {"Service": "bedrock-agentcore.amazonaws.com"},
                "Action": "sts:AssumeRole",
                "Condition": {
                    "StringEquals": {
                        "aws:SourceAccount": AWS_ACCOUNT_ID
                    },
                    "ArnLike": {
                        "aws:SourceArn": f"arn:aws:bedrock-agentcore:{AGENTCORE_REGION}:{AWS_ACCOUNT_ID}:*"
                    }
                }
            }
        ],
    }
    
    # Base execution policy - common for both deployment types
    execution_policy_statements = [
        {
            "Sid": "BedrockModelInvocation",
            "Effect": "Allow",
            "Action": [
                "bedrock:InvokeModel",
                "bedrock:InvokeModelWithResponseStream",
            ],
            "Resource": "*",
        },
        {
            "Sid": "MarketplaceModelAccess",
            "Effect": "Allow",
            "Action": [
                "aws-marketplace:ViewSubscriptions",
                "aws-marketplace:Subscribe",
            ],
            "Resource": "*",
        },
        {
            "Sid": "CloudWatchLogs",
            "Effect": "Allow",
            "Action": [
                "logs:CreateLogGroup",
                "logs:CreateLogStream",
                "logs:PutLogEvents",
                "logs:DescribeLogStreams",
                "logs:DescribeLogGroups",
            ],
            "Resource": "*",
        },
        {
            "Sid": "XRayTracing",
            "Effect": "Allow",
            "Action": [
                "xray:PutTraceSegments",
                "xray:PutTelemetryRecords",
                "xray:GetSamplingRules",
                "xray:GetSamplingTargets",
            ],
            "Resource": "*",
        },
        {
            "Sid": "CloudWatchMetrics",
            "Effect": "Allow",
            "Action": [
                "cloudwatch:PutMetricData",
            ],
            "Resource": "*",
            "Condition": {
                "StringEquals": {
                    "cloudwatch:namespace": "bedrock-agentcore"
                }
            },
        },
        {
            "Sid": "GetAgentAccessToken",
            "Effect": "Allow",
            "Action": [
                "bedrock-agentcore:GetWorkloadAccessToken",
            ],
            "Resource": "*",
        },
    ]
    
    # Add Gateway MCP access for Supervisor Agent
    if agent_name == "supervisor_agent":
        # Playground supervisor: shared Gateway only
        gateway_mcp_url = os.environ.get("GATEWAY_MCP_URL", "")
        if gateway_mcp_url:
            import re
            gateway_match = re.search(r'https://([^.]+)\.gateway\.bedrock-agentcore\.([a-z0-9-]+)\.amazonaws\.com', gateway_mcp_url)
            if gateway_match:
                gateway_id = gateway_match.group(1)
                gateway_region = gateway_match.group(2)
                execution_policy_statements.append({
                    "Sid": "GatewayMCPAccess",
                    "Effect": "Allow",
                    "Action": ["bedrock-agentcore:InvokeGateway"],
                    "Resource": [f"arn:aws:bedrock-agentcore:{gateway_region}:{AWS_ACCOUNT_ID}:gateway/{gateway_id}"],
                })
                logger.info(f"Added shared Gateway access for playground supervisor: {gateway_id}")
    elif agent_name.startswith("team_supervisor_"):
        # Team supervisor: team-dedicated Gateway only
        team_id = agent_name.replace("team_supervisor_", "")
        teams_table_name = os.environ.get("TEAMS_TABLE_NAME", "")
        if teams_table_name:
            try:
                teams_table = dynamodb.Table(teams_table_name)
                team_resp = teams_table.get_item(Key={"teamId": team_id})
                team_gateway_id = team_resp.get("Item", {}).get("gatewayId", "")
                if team_gateway_id:
                    team_gw_url = team_resp.get("Item", {}).get("gatewayUrl", "")
                    team_gw_region = AWS_REGION
                    if team_gw_url:
                        import re as _re
                        m = _re.search(r'bedrock-agentcore\.([a-z0-9-]+)\.amazonaws', team_gw_url)
                        if m:
                            team_gw_region = m.group(1)
                    execution_policy_statements.append({
                        "Sid": "TeamGatewayMCPAccess",
                        "Effect": "Allow",
                        "Action": ["bedrock-agentcore:InvokeGateway"],
                        "Resource": [f"arn:aws:bedrock-agentcore:{team_gw_region}:{AWS_ACCOUNT_ID}:gateway/{team_gateway_id}"],
                    })
                    logger.info(f"Added team Gateway access for team supervisor: {team_gateway_id}")
                else:
                    logger.warning(f"Team {team_id} has no gatewayId")
            except Exception as e:
                logger.warning(f"Failed to look up team gateway for {team_id}: {e}")
    
    # Add AgentCore Memory access for team supervisors
    if agent_name.startswith("team_supervisor_"):
        execution_policy_statements.append({
            "Sid": "AgentCoreMemoryAccess",
            "Effect": "Allow",
            "Action": [
                "bedrock-agentcore:CreateEvent",
                "bedrock-agentcore:GetEvent",
                "bedrock-agentcore:ListEvents",
                "bedrock-agentcore:ListSessions",
                "bedrock-agentcore:RetrieveMemoryRecords",
                "bedrock-agentcore:ListMemoryRecords",
                "bedrock-agentcore:GetMemoryRecord",
            ],
            "Resource": ["*"],
        })
        logger.info("Added AgentCore Memory access for team supervisor")

    # Add RAG infrastructure access (DynamoDB and OpenSearch) if available
    # These resources may be in a different region than AgentCore Runtime
    workspaces_table_name = os.environ.get("WORKSPACES_TABLE_NAME", "")
    opensearch_endpoint = os.environ.get("OPEN_SEARCH_COLLECTION_ENDPOINT", "")
    
    if workspaces_table_name:
        # Add DynamoDB access for workspace metadata
        execution_policy_statements.append({
            "Sid": "DynamoDBWorkspaceAccess",
            "Effect": "Allow",
            "Action": [
                "dynamodb:GetItem",
                "dynamodb:Query",
                "dynamodb:Scan",
            ],
            "Resource": [
                f"arn:aws:dynamodb:*:{AWS_ACCOUNT_ID}:table/{workspaces_table_name}",
                f"arn:aws:dynamodb:*:{AWS_ACCOUNT_ID}:table/{workspaces_table_name}/index/*",
            ],
        })
        logger.info(f"Added DynamoDB access for table: {workspaces_table_name}")
        
        # Add KMS decrypt permission for DynamoDB table encryption
        # DynamoDB tables are often encrypted with KMS keys
        execution_policy_statements.append({
            "Sid": "KMSDecryptForDynamoDB",
            "Effect": "Allow",
            "Action": [
                "kms:Decrypt",
                "kms:DescribeKey",
            ],
            "Resource": f"arn:aws:kms:*:{AWS_ACCOUNT_ID}:key/*",
            "Condition": {
                "StringEquals": {
                    "kms:ViaService": [
                        f"dynamodb.{AWS_REGION}.amazonaws.com",
                    ]
                }
            },
        })
        logger.info(f"Added KMS decrypt permission for DynamoDB encryption")
    
    if opensearch_endpoint:
        # Add OpenSearch access for document search
        # Use the collection ID passed from handler for least-privilege access
        if opensearch_collection_id:
            # Use specific collection ID for least-privilege access
            execution_policy_statements.append({
                "Sid": "OpenSearchAccess",
                "Effect": "Allow",
                "Action": [
                    "aoss:APIAccessAll",
                ],
                "Resource": [
                    f"arn:aws:aoss:*:{AWS_ACCOUNT_ID}:collection/{opensearch_collection_id}",
                ],
            })
            logger.info(f"Added OpenSearch access for collection ID: {opensearch_collection_id}")
        else:
            # Fallback to wildcard if collection ID cannot be determined
            logger.warning("Collection ID not provided, using wildcard for OpenSearch access")
            execution_policy_statements.append({
                "Sid": "OpenSearchAccess",
                "Effect": "Allow",
                "Action": [
                    "aoss:APIAccessAll",
                ],
                "Resource": [
                    f"arn:aws:aoss:*:{AWS_ACCOUNT_ID}:collection/*",
                ],
            })
            logger.info(f"Added OpenSearch access with wildcard for endpoint: {opensearch_endpoint}")
    
    # Add deployment-type specific permissions
    if deployment_type == "direct_code":
        # S3 access for Direct Code Deploy
        execution_policy_statements.append({
            "Sid": "S3SourceCodeAccess",
            "Effect": "Allow",
            "Action": [
                "s3:GetObject",
                "s3:GetObjectVersion",
                "s3:ListBucket",
            ],
            "Resource": [
                f"arn:aws:s3:::agentcore-artifacts-{AWS_REGION}-{AWS_ACCOUNT_ID}",
                f"arn:aws:s3:::agentcore-artifacts-{AWS_REGION}-{AWS_ACCOUNT_ID}/*",
            ],
        })
    elif deployment_type == "container":
        # ECR access for Container Deploy
        # ECR repository is per-agent: bedrock-agentcore-{sanitized_agent_name}
        sanitized_name = sanitize_agent_name_for_ecr(agent_name)
        ecr_repository_name = f"bedrock-agentcore-{sanitized_name}"
        
        execution_policy_statements.extend([
            {
                "Sid": "ECRImageAccess",
                "Effect": "Allow",
                "Action": [
                    "ecr:BatchGetImage",
                    "ecr:GetDownloadUrlForLayer",
                    "ecr:BatchCheckLayerAvailability",
                ],
                "Resource": [
                    f"arn:aws:ecr:us-west-2:{AWS_ACCOUNT_ID}:repository/{ecr_repository_name}",
                ],
            },
            {
                "Sid": "ECRTokenAccess",
                "Effect": "Allow",
                "Action": [
                    "ecr:GetAuthorizationToken",
                ],
                "Resource": "*",
            },
        ])
    
    execution_policy = {
        "Version": "2012-10-17",
        "Statement": execution_policy_statements,
    }
    
    try:
        logger.info(f"Creating IAM role: {role_name}")
        response = iam_client.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
            Description=f"Execution role for Agent {agent_id}",
            Tags=[
                {"Key": "ManagedBy", "Value": "CAESAR"},
                {"Key": "AgentId", "Value": agent_id},
            ],
        )
        
        role_arn = response["Role"]["Arn"]
        
        # Attach inline policy
        iam_client.put_role_policy(
            RoleName=role_name,
            PolicyName="AgentExecutionPolicy",
            PolicyDocument=json.dumps(execution_policy),
        )
        
        logger.info(f"IAM role created: {role_arn}")
        return {
            "roleArn": role_arn,
            "roleName": role_name,
        }
    
    except iam_client.exceptions.EntityAlreadyExistsException:
        logger.info(f"IAM role already exists: {role_name}")
        
        # Update the existing role's policy
        logger.info(f"Updating existing role policy: {role_name}")
        try:
            iam_client.put_role_policy(
                RoleName=role_name,
                PolicyName="AgentExecutionPolicy",
                PolicyDocument=json.dumps(execution_policy),
            )
            logger.info(f"Successfully updated role policy: {role_name}")
        except Exception as e:
            logger.warning(f"Failed to update role policy: {str(e)}")
        
        response = iam_client.get_role(RoleName=role_name)
        return {
            "roleArn": response["Role"]["Arn"],
            "roleName": role_name,
        }


@tracer.capture_method
def get_opensearch_collection_info(opensearch_endpoint: str) -> Optional[Dict[str, str]]:
    """
    Get OpenSearch Serverless collection ID and name from endpoint URL.
    
    Args:
        opensearch_endpoint: OpenSearch Serverless endpoint (e.g., https://xxx.region.aoss.amazonaws.com)
        
    Returns:
        Dict with collection_id and collection_name, or None if not found
    """
    if not opensearch_endpoint:
        return None
    
    try:
        # Extract region from endpoint
        endpoint_parts = opensearch_endpoint.replace("https://", "").replace("http://", "").split(".")
        opensearch_region = endpoint_parts[1] if len(endpoint_parts) > 1 else AWS_REGION
        
        # Create OpenSearch Serverless client in the correct region
        aoss_client = boto3.client("opensearchserverless", region_name=opensearch_region)
        
        # Get collection info from endpoint by listing collections
        collections_response = aoss_client.list_collections()
        
        for collection in collections_response.get("collectionSummaries", []):
            # Check by ID in the endpoint
            collection_id_from_endpoint = endpoint_parts[0]
            if collection.get("id") == collection_id_from_endpoint:
                collection_id = collection.get("id")
                collection_name = collection.get("name")
                logger.info(f"Found collection - ID: {collection_id}, Name: {collection_name} for endpoint: {opensearch_endpoint}")
                return {
                    "collection_id": collection_id,
                    "collection_name": collection_name
                }
        
        logger.warning(f"Could not find collection for endpoint: {opensearch_endpoint}")
        logger.info(f"Available collections: {[c.get('name') for c in collections_response.get('collectionSummaries', [])]}")
        return None
        
    except Exception as e:
        logger.error(f"Error getting collection info: {str(e)}", exc_info=True)
        return None


@tracer.capture_method
def update_opensearch_data_access_policy(role_arn: str, opensearch_endpoint: str, collection_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Update OpenSearch Serverless Data Access Policy to grant access to the execution role.
    
    OpenSearch Serverless requires both IAM permissions AND Data Access Policy.
    This function adds the execution role to the Data Access Policy.
    
    Args:
        role_arn: ARN of the execution role to grant access
        opensearch_endpoint: OpenSearch Serverless endpoint (e.g., xxx.region.aoss.amazonaws.com)
        collection_name: Collection name (if already determined by caller)
        
    Returns:
        Dict with update result or None if OpenSearch is not configured
    """
    if not opensearch_endpoint:
        logger.info("OpenSearch endpoint not configured, skipping Data Access Policy update")
        return None
    
    try:
        # Extract region from endpoint
        endpoint_parts = opensearch_endpoint.replace("https://", "").replace("http://", "").split(".")
        opensearch_region = endpoint_parts[1] if len(endpoint_parts) > 1 else AWS_REGION
        
        # Create OpenSearch Serverless client in the correct region
        aoss_client = boto3.client("opensearchserverless", region_name=opensearch_region)
        
        # Collection name must be provided by caller
        if not collection_name:
            logger.error("Collection name not provided to update_opensearch_data_access_policy")
            return None
        
        logger.info(f"Updating OpenSearch Data Access Policy for collection: {collection_name} in region: {opensearch_region}")
        
        # List all data access policies to find the one for this collection
        # Common naming patterns: {prefix}-genaichatbot-data-policy, {prefix}-data-access-policy
        list_response = aoss_client.list_access_policies(type="data")
        
        target_policy_name = None
        for policy_summary in list_response.get("accessPolicySummaries", []):
            policy_name = policy_summary.get("name", "")
            # Look for policies that might be related to the main application
            # Common patterns: contains "genaichatbot", "data-policy", or matches collection prefix
            if any(keyword in policy_name.lower() for keyword in ["genaichatbot", "data-policy", "access-policy"]):
                target_policy_name = policy_name
                logger.info(f"Found potential data access policy: {policy_name}")
                break
        
        if not target_policy_name:
            logger.warning("Could not find OpenSearch Data Access Policy to update")
            logger.info(f"Available policies: {[p.get('name') for p in list_response.get('accessPolicySummaries', [])]}")
            return None
        
        # Get the current policy
        get_response = aoss_client.get_access_policy(
            name=target_policy_name,
            type="data"
        )
        
        # The policy field is already a list, not a JSON string
        current_policy = get_response["accessPolicyDetail"]["policy"]
        if isinstance(current_policy, str):
            current_policy = json.loads(current_policy)
        
        logger.info(f"Current policy structure: {json.dumps(current_policy, indent=2)}")
        
        # Update the policy to include the new role
        # OpenSearch Data Access Policy format:
        # [
        #   {
        #     "Rules": [
        #       {
        #         "Resource": ["collection/{collection-id}"],
        #         "Permission": ["aoss:*"],
        #         "ResourceType": "collection"
        #       },
        #       {
        #         "Resource": ["index/{collection-id}/*"],
        #         "Permission": ["aoss:*"],
        #         "ResourceType": "index"
        #       }
        #     ],
        #     "Principal": ["arn:aws:iam::account:role/role-name", ...]
        #   }
        # ]
        
        policy_updated = False
        
        # Ensure policy is a list
        if not isinstance(current_policy, list):
            current_policy = [current_policy]
        
        # Find the rule that applies to this collection and add the role
        for rule_set in current_policy:
            principals = rule_set.get("Principal", [])
            
            # Check if this rule applies to our collection
            rules = rule_set.get("Rules", [])
            applies_to_collection = any(
                collection_name in str(rule.get("Resource", []))
                for rule in rules
            )
            
            if applies_to_collection:
                # Add the role ARN if not already present
                # Per AWS documentation, Data Access Policies should only contain IAM role ARNs
                # When the role is assumed, permissions automatically apply
                if role_arn not in principals:
                    principals.append(role_arn)
                    policy_updated = True
                    logger.info(f"Added role {role_arn} to Data Access Policy")
                    rule_set["Principal"] = principals
                else:
                    logger.info(f"Role {role_arn} already in Data Access Policy")
        
        # If no existing rule applies to this collection, create a new rule set
        if not policy_updated:
            logger.info(f"Creating new rule set for collection {collection_name}")
            
            # Per AWS documentation, Data Access Policies should only contain IAM role ARNs
            # When the role is assumed, permissions automatically apply
            new_rule_set = {
                "Rules": [
                    {
                        "Resource": [f"collection/{collection_name}"],
                        "Permission": ["aoss:*"],
                        "ResourceType": "collection"
                    },
                    {
                        "Resource": [f"index/{collection_name}/*"],
                        "Permission": ["aoss:*"],
                        "ResourceType": "index"
                    }
                ],
                "Principal": [role_arn]
            }
            current_policy.append(new_rule_set)
            policy_updated = True
            logger.info(f"Added role {role_arn} to new rule set")
        
        if policy_updated:
            # Update the policy
            updated_policy_str = json.dumps(current_policy)
            
            # Get the current policy version (required for update)
            current_policy_version = get_response["accessPolicyDetail"]["policyVersion"]
            
            update_response = aoss_client.update_access_policy(
                name=target_policy_name,
                type="data",
                policy=updated_policy_str,
                policyVersion=current_policy_version,
                description=f"Updated by CAESAR Agent Deployer to grant access to {role_arn}"
            )
            
            logger.info(f"Successfully updated OpenSearch Data Access Policy: {target_policy_name}")
            return {
                "policyName": target_policy_name,
                "policyVersion": update_response["accessPolicyDetail"]["policyVersion"],
                "updated": True
            }
        else:
            logger.info("No policy update needed")
            return {
                "policyName": target_policy_name,
                "updated": False
            }
    
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_message = e.response.get("Error", {}).get("Message", str(e))
        logger.error(
            f"Failed to update OpenSearch Data Access Policy: {error_code}: {error_message}",
            exc_info=True
        )
        # Don't fail the entire deployment if Data Access Policy update fails
        # The IAM policy is already in place, admin can manually update Data Access Policy
        return {
            "error": f"{error_code}: {error_message}",
            "updated": False
        }
    except Exception as e:
        logger.error(f"Unexpected error updating OpenSearch Data Access Policy: {str(e)}", exc_info=True)
        return {
            "error": str(e),
            "updated": False
        }


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Dict[str, Any]:
    """
    Lambda handler to create agent infrastructure.
    
    Expected input from S3 EventBridge event:
    {
        "bucket": {"name": "bucket-name"},
        "object": {"key": "agents/{userId}/{agentId}/source.zip"}
    }
    
    Note: deploymentType is NOT in the S3 event. It must be retrieved from DynamoDB.
    
    Output:
    {
        "agentId": "uuid",
        "userId": "cognito-user-id",
        "agentName": "MyAgent",
        "s3Bucket": "bucket-name",
        "s3Key": "agents/{userId}/{agentId}/source.zip",
        "deploymentType": "direct_code" | "container",  # Retrieved from DynamoDB
        "executionRoleArn": "..."
    }
    """
    logger.info("Creating agent infrastructure", extra={"event": event})
    
    # Parse S3 event structure (deploymentType is NOT in S3 event - must query DynamoDB)
    s3_bucket = event.get("bucket", {}).get("name")
    s3_key = event.get("object", {}).get("key")
    
    if not s3_bucket or not s3_key:
        error_msg = f"Invalid S3 event structure. bucket={s3_bucket}, key={s3_key}"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    # Parse userId and agentId from S3 key: agents/{userId}/{agentId}/source.zip
    try:
        key_parts = s3_key.split("/")
        if len(key_parts) < 4 or key_parts[0] != "agents":
            raise ValueError(f"Invalid S3 key format: {s3_key}. Expected: agents/{{userId}}/{{agentId}}/source.zip")
        
        user_id = key_parts[1]
        agent_id = key_parts[2]
        
        logger.info(f"Parsed from S3 key - userId: {user_id}, agentId: {agent_id}")
    except Exception as e:
        error_msg = f"Failed to parse S3 key {s3_key}: {str(e)}"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    try:
        # Get agent metadata from DynamoDB (including deploymentType)
        table = dynamodb.Table(AGENTS_TABLE_NAME)
        response = table.get_item(Key={"agentId": agent_id})
        
        agent_name = "agent"  # default
        actual_deployment_type = "direct_code"  # default
        
        if "Item" in response:
            agent_name = response["Item"].get("agentName", f"agent-{agent_id}")
            # CRITICAL: Get deploymentType from DynamoDB, not from S3 event
            # S3 event doesn't contain deploymentType - it's only in DynamoDB
            actual_deployment_type = response["Item"].get("deploymentType", "direct_code")
            logger.info(f"Found agent in DynamoDB - name: {agent_name}, deploymentType: {actual_deployment_type}")
        else:
            logger.warning(f"Agent {agent_id} not found in DynamoDB, using defaults")
            agent_name = f"agent-{agent_id}"
            actual_deployment_type = "direct_code"
        
        # Get OpenSearch collection ID and name if configured (used by both IAM policy and Data Access Policy)
        opensearch_endpoint = os.environ.get("OPEN_SEARCH_COLLECTION_ENDPOINT", "")
        opensearch_collection_id = None
        opensearch_collection_name = None
        if opensearch_endpoint:
            collection_info = get_opensearch_collection_info(opensearch_endpoint)
            if collection_info:
                opensearch_collection_id = collection_info["collection_id"]
                opensearch_collection_name = collection_info["collection_name"]
                logger.info(f"Found OpenSearch collection - ID: {opensearch_collection_id}, Name: {opensearch_collection_name}")
            else:
                logger.warning("Could not determine OpenSearch collection info")
        
        # Create IAM execution role with deployment-type specific permissions
        # Use actual_deployment_type from DynamoDB, not from event
        iam_result = create_execution_role(agent_id, agent_name, actual_deployment_type, opensearch_collection_id)
        
        # Update OpenSearch Data Access Policy if OpenSearch is configured
        if opensearch_endpoint:
            logger.info("OpenSearch endpoint configured, updating Data Access Policy")
            opensearch_result = update_opensearch_data_access_policy(
                role_arn=iam_result["roleArn"],
                opensearch_endpoint=opensearch_endpoint,
                collection_name=opensearch_collection_name
            )
            if opensearch_result:
                logger.info(f"OpenSearch Data Access Policy update result: {opensearch_result}")
        
        # Preserve all input fields from ValidateAgentZip (including entrypointFile)
        result = {
            **event,  # Preserve all input fields (entrypointFile, requirementsFile, etc.)
            "agentId": agent_id,
            "userId": user_id,
            "agentName": agent_name,
            "s3Bucket": s3_bucket,
            "s3Key": s3_key,
            "deploymentType": actual_deployment_type,
            "executionRoleArn": iam_result["roleArn"],
        }
        
        # Create ECR repository for container deployments
        if actual_deployment_type == "container":
            ecr_result = create_ecr_repository(agent_name, agent_id)
            result["ecrRepositoryUri"] = ecr_result["repositoryUri"]
            result["ecrRepositoryName"] = ecr_result["repositoryName"]
            logger.info(f"ECR repository created/reused: {ecr_result['repositoryUri']}")
        
        return result
    
    except Exception as e:
        logger.error(f"Failed to create infrastructure: {str(e)}", exc_info=True)
        raise
