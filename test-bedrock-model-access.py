#!/usr/bin/env python3
"""
Test Bedrock model access to trigger Marketplace subscription.
"""
import boto3
import json

bedrock = boto3.client('bedrock-runtime', region_name='us-west-2')

model_id = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"

print(f"Testing model access: {model_id}")
print("This will trigger AWS Marketplace subscription if needed...")
print()

try:
    response = bedrock.invoke_model(
        modelId=model_id,
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "messages": [{"role": "user", "content": "Hello"}],
            "max_tokens": 10
        })
    )
    
    result = json.loads(response['body'].read())
    print("✅ SUCCESS: Model is accessible!")
    print(f"Response: {result}")
    
except Exception as e:
    error_msg = str(e)
    print(f"❌ ERROR: {error_msg}")
    
    if "AccessDeniedException" in error_msg and "Marketplace" in error_msg:
        print()
        print("This error means:")
        print("- The model requires AWS Marketplace subscription")
        print("- Your IAM role needs aws-marketplace:Subscribe permission")
        print("- Once subscribed by a user with Marketplace permissions,")
        print("  all users in the account can use the model")
