#!/usr/bin/env python3
"""
Temporarily add AWS Marketplace permissions to agentic_rag agent execution role.
This allows the agent to invoke Anthropic models that require Marketplace subscription.
"""
import boto3
import json

# IAM client
iam = boto3.client('iam')

# Role name for agentic_rag agent
ROLE_NAME = "agent-1ea83d53_6b2c_41a4_a964_ddd22e83c2fa-execution"
POLICY_NAME = "AgentExecutionPolicy"

def add_marketplace_permissions():
    """Add AWS Marketplace permissions to the agent execution role."""
    
    print(f"Adding AWS Marketplace permissions to role: {ROLE_NAME}")
    
    # Get current policy
    try:
        response = iam.get_role_policy(
            RoleName=ROLE_NAME,
            PolicyName=POLICY_NAME
        )
        current_policy = response['PolicyDocument']
        print("✅ Retrieved current policy")
    except Exception as e:
        print(f"❌ Error retrieving current policy: {e}")
        return False
    
    # Add AWS Marketplace statement
    marketplace_statement = {
        "Sid": "AWSMarketplaceModelAccess",
        "Effect": "Allow",
        "Action": [
            "aws-marketplace:ViewSubscriptions",
            "aws-marketplace:Subscribe"
        ],
        "Resource": "*"
    }
    
    # Check if statement already exists
    statements = current_policy.get('Statement', [])
    has_marketplace = any(
        stmt.get('Sid') == 'AWSMarketplaceModelAccess' 
        for stmt in statements
    )
    
    if has_marketplace:
        print("⚠️  AWS Marketplace permissions already exist")
        return True
    
    # Add the new statement
    statements.append(marketplace_statement)
    current_policy['Statement'] = statements
    
    # Update the policy
    try:
        iam.put_role_policy(
            RoleName=ROLE_NAME,
            PolicyName=POLICY_NAME,
            PolicyDocument=json.dumps(current_policy)
        )
        print("✅ Successfully added AWS Marketplace permissions")
        print("\nAdded statement:")
        print(json.dumps(marketplace_statement, indent=2))
        return True
    except Exception as e:
        print(f"❌ Error updating policy: {e}")
        return False

if __name__ == "__main__":
    print("=" * 70)
    print("Adding AWS Marketplace Permissions to Agent Execution Role")
    print("=" * 70)
    print()
    
    success = add_marketplace_permissions()
    
    print()
    print("=" * 70)
    if success:
        print("✅ SUCCESS: Marketplace permissions added")
        print()
        print("Next steps:")
        print("1. Wait 2 minutes for IAM changes to propagate")
        print("2. Try invoking the agentic_rag agent again")
        print("3. The model should now be accessible")
    else:
        print("❌ FAILED: Could not add permissions")
    print("=" * 70)
