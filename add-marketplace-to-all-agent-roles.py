#!/usr/bin/env python3
"""
Add AWS Marketplace permissions to all agent execution roles.
"""
import boto3
import json

iam = boto3.client('iam')

def get_all_agent_execution_roles():
    """Get all agent execution roles."""
    roles = []
    paginator = iam.get_paginator('list_roles')
    
    for page in paginator.paginate():
        for role in page['Roles']:
            role_name = role['RoleName']
            # Match pattern: agent-{uuid}-execution
            if role_name.startswith('agent-') and role_name.endswith('-execution'):
                roles.append(role_name)
    
    return roles

def add_marketplace_to_role(role_name):
    """Add AWS Marketplace permissions to a role."""
    policy_name = "AgentExecutionPolicy"
    
    try:
        # Get current policy
        response = iam.get_role_policy(
            RoleName=role_name,
            PolicyName=policy_name
        )
        current_policy = response['PolicyDocument']
        
        # Check if Marketplace statement exists
        statements = current_policy.get('Statement', [])
        has_marketplace = any(
            stmt.get('Sid') == 'AWSMarketplaceModelAccess' 
            for stmt in statements
        )
        
        if has_marketplace:
            print(f"  ⏭️  {role_name}: Already has Marketplace permissions")
            return True
        
        # Add Marketplace statement
        marketplace_statement = {
            "Sid": "AWSMarketplaceModelAccess",
            "Effect": "Allow",
            "Action": [
                "aws-marketplace:ViewSubscriptions",
                "aws-marketplace:Subscribe"
            ],
            "Resource": "*"
        }
        
        statements.append(marketplace_statement)
        current_policy['Statement'] = statements
        
        # Update policy
        iam.put_role_policy(
            RoleName=role_name,
            PolicyName=policy_name,
            PolicyDocument=json.dumps(current_policy)
        )
        
        print(f"  ✅ {role_name}: Added Marketplace permissions")
        return True
        
    except iam.exceptions.NoSuchEntityException:
        print(f"  ⚠️  {role_name}: Policy not found")
        return False
    except Exception as e:
        print(f"  ❌ {role_name}: Error - {e}")
        return False

if __name__ == "__main__":
    print("=" * 70)
    print("Adding AWS Marketplace Permissions to All Agent Execution Roles")
    print("=" * 70)
    print()
    
    # Get all agent execution roles
    print("🔍 Finding agent execution roles...")
    roles = get_all_agent_execution_roles()
    print(f"Found {len(roles)} agent execution role(s)")
    print()
    
    if not roles:
        print("No agent execution roles found.")
        exit(0)
    
    # Add Marketplace permissions to each role
    print("📝 Adding Marketplace permissions...")
    success_count = 0
    for role_name in roles:
        if add_marketplace_to_role(role_name):
            success_count += 1
    
    print()
    print("=" * 70)
    print(f"✅ SUCCESS: Updated {success_count}/{len(roles)} role(s)")
    print()
    print("Next steps:")
    print("1. Wait 2 minutes for IAM changes to propagate")
    print("2. Try invoking agents again")
    print("=" * 70)
