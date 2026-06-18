#!/usr/bin/env python3

"""
Bedrock Embedding Model Activation Script
This script activates Bedrock embedding models using current AWS credentials.
Specifically designed for models requiring AWS Marketplace subscription (e.g., Cohere Embed v4).
"""

import json
import sys
import argparse
import boto3
from botocore.exceptions import ClientError, NoCredentialsError


# Color codes for terminal output
class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    BLUE = '\033[0;34m'
    NC = '\033[0m'  # No Color


def print_banner():
    """Print script banner"""
    print(f"{Colors.YELLOW}========================================{Colors.NC}")
    print(f"{Colors.YELLOW}Bedrock Embedding Model Activation{Colors.NC}")
    print(f"{Colors.YELLOW}========================================{Colors.NC}")
    print()


def get_aws_identity():
    """Get current AWS identity information"""
    try:
        sts = boto3.client('sts')
        identity = sts.get_caller_identity()
        return {
            'account': identity['Account'],
            'arn': identity['Arn'],
            'user_id': identity['UserId']
        }
    except NoCredentialsError:
        print(f"{Colors.RED}✗ AWS credentials are not configured{Colors.NC}")
        print("Please configure AWS credentials using 'aws configure' or environment variables")
        sys.exit(1)
    except Exception as e:
        print(f"{Colors.RED}✗ Failed to get AWS identity: {e}{Colors.NC}")
        sys.exit(1)


def activate_embedding_model(model_id, region):
    """
    Activate the Bedrock embedding model by invoking it once

    Args:
        model_id: The Bedrock embedding model ID to activate
        region: AWS region

    Returns:
        tuple: (success, response_or_error)
    """
    try:
        # Create Bedrock Runtime client
        bedrock_runtime = boto3.client(
            service_name='bedrock-runtime',
            region_name=region
        )

        # Prepare request body for embedding models
        # Different models have different request formats
        if 'cohere' in model_id.lower():
            # Cohere Embed v4 format
            request_body = {
                "texts": ["Hello, this is a test message to activate the embedding model."],
                "input_type": "search_document"
            }
        elif 'amazon.titan-embed' in model_id.lower():
            # Amazon Titan Embeddings format
            request_body = {
                "inputText": "Hello, this is a test message to activate the embedding model."
            }
        else:
            # Generic format - try Cohere format as default
            request_body = {
                "texts": ["Hello, this is a test message to activate the embedding model."],
                "input_type": "search_document"
            }

        print(f"{Colors.BLUE}Request body format:{Colors.NC}")
        print(json.dumps(request_body, indent=2))
        print()

        # Invoke the model
        print(f"{Colors.BLUE}Invoking model...{Colors.NC}")
        response = bedrock_runtime.invoke_model(
            modelId=model_id,
            body=json.dumps(request_body)
        )

        # Read response
        response_body = json.loads(response['body'].read())

        return True, response_body

    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_message = e.response['Error']['Message']
        return False, {'code': error_code, 'message': error_message}
    except Exception as e:
        return False, {'code': 'UnknownError', 'message': str(e)}


def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description='Activate Bedrock embedding models (e.g., Cohere Embed v4) using current AWS credentials',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Activate Cohere Embed v4 (default)
  %(prog)s --yes

  # With custom embedding model and region
  %(prog)s --aws-bedrock-region us-east-1 amazon.titan-embed-text-v1 --yes

  # Activate Cohere Embed v4 in us-west-2
  %(prog)s --aws-bedrock-region us-west-2 us.cohere.embed-v4:0 --yes
"""
    )

    parser.add_argument(
        'model_id',
        nargs='?',
        default='us.cohere.embed-v4:0',
        help='Bedrock embedding model ID (default: us.cohere.embed-v4:0)'
    )
    parser.add_argument(
        '--aws-bedrock-region',
        dest='aws_bedrock_region',
        default='us-west-2',
        help='AWS Bedrock region (default: us-west-2)'
    )
    parser.add_argument(
        '-y', '--yes',
        action='store_true',
        help='Skip confirmation prompt'
    )

    args = parser.parse_args()

    # Determine region
    region = args.aws_bedrock_region

    # Print banner
    print_banner()

    print(f"Model ID: {args.model_id}")
    print(f"Region:   {region}")
    print()

    # Get and display current AWS identity
    identity = get_aws_identity()
    print(f"{Colors.YELLOW}Current AWS Identity:{Colors.NC}")
    print(f"  Account: {identity['account']}")
    print(f"  User ID: {identity['user_id']}")
    print(f"  ARN:     {identity['arn']}")
    print()

    # Display important information
    print(f"{Colors.YELLOW}Important:{Colors.NC}")
    print("  - This script will use your current AWS credentials")
    print("  - Your IAM user/role must have bedrock:InvokeModel permission")
    print("  - For Marketplace models (e.g., Cohere), you need:")
    print("    * aws-marketplace:ViewSubscriptions")
    print("    * aws-marketplace:Subscribe")
    print("  - First-time invocation will activate the model for the entire AWS account")
    print("  - This resolves AccessDeniedException for embedding model access")
    print()

    # Confirmation prompt
    if not args.yes:
        response = input("Press Enter to continue or Ctrl+C to abort...")
        print()

    # Activate model
    print(f"{Colors.YELLOW}Activating embedding model...{Colors.NC}")
    print(f"Invoking model: {args.model_id}")
    print()

    success, result = activate_embedding_model(args.model_id, region)

    if success:
        print(f"{Colors.GREEN}✓ Embedding model activated successfully!{Colors.NC}")
        print()
        print("Response (sample):")

        # Recursively truncate embedding arrays to show only first 5 values
        def truncate_embeddings(obj, max_display=5):
            if isinstance(obj, dict):
                return {k: truncate_embeddings(v, max_display) for k, v in obj.items()}
            elif isinstance(obj, list) and len(obj) > 0:
                if isinstance(obj[0], (int, float)):
                    # Array of numbers - show first max_display values
                    if len(obj) <= max_display:
                        return obj
                    preview = obj[:max_display]
                    return preview + [f"... ({len(obj) - max_display} more values, total {len(obj)} dimensions)"]
                elif isinstance(obj[0], list):
                    # Nested list - recursively truncate each element
                    return [truncate_embeddings(item, max_display) for item in obj]
                else:
                    return obj
            else:
                return obj

        if isinstance(result, dict):
            sample_result = truncate_embeddings(result, max_display=5)
            print(json.dumps(sample_result, indent=2))
        else:
            print(json.dumps(result, indent=2))
        print()
        print(f"{Colors.GREEN}The embedding model is now available for all users and roles in your AWS account.{Colors.NC}")
        print(f"{Colors.GREEN}Lambda functions and batch jobs can now use this model.{Colors.NC}")
        print()
        print(f"{Colors.BLUE}Next steps:{Colors.NC}")
        print("  1. Try invoking the model again from your application")
        print("  2. If still failing, wait 2 minutes and retry")
        print("  3. Verify your IAM role has bedrock:InvokeModel permission")
        sys.exit(0)
    else:
        print(f"{Colors.RED}✗ Embedding model activation failed{Colors.NC}")
        print()

        error_code = result.get('code', 'Unknown')
        error_message = result.get('message', 'Unknown error')

        # Handle specific error codes
        if error_code == 'AccessDeniedException':
            print(f"{Colors.RED}Error: Access Denied{Colors.NC}")
            print(f"Your current identity does not have sufficient permissions.")
            print()
            print("Required permissions:")
            print("  - bedrock:InvokeModel")
            print("  - aws-marketplace:ViewSubscriptions")
            print("  - aws-marketplace:Subscribe")
            print()
            print("To fix this, attach a policy with these permissions:")
            print(json.dumps({
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Action": [
                            "bedrock:InvokeModel",
                            "bedrock:InvokeModelWithResponseStream"
                        ],
                        "Resource": f"arn:aws:bedrock:{region}::foundation-model/*"
                    },
                    {
                        "Effect": "Allow",
                        "Action": [
                            "aws-marketplace:ViewSubscriptions",
                            "aws-marketplace:Subscribe"
                        ],
                        "Resource": "*"
                    }
                ]
            }, indent=2))
        elif error_code == 'ValidationException':
            print(f"{Colors.RED}Error: Validation Error{Colors.NC}")
            print("The model ID or request format may be incorrect.")
            print(f"Please verify the model ID: {args.model_id}")
            print()
            print("Supported embedding models:")
            print("  - us.cohere.embed-v4:0 (Cohere Embed v4)")
            print("  - amazon.titan-embed-text-v1 (Titan Embeddings)")
            print("  - amazon.titan-embed-text-v2:0 (Titan Embeddings v2)")
        elif error_code == 'ResourceNotFoundException':
            print(f"{Colors.RED}Error: Model Not Found{Colors.NC}")
            print(f"The model may not be available in region: {region}")
            print("Please check the model availability in the AWS Bedrock console.")
            print()
            print("Note: Marketplace models like Cohere Embed v4 may have region restrictions.")
            print("Try using --aws-bedrock-region us-west-2 or us-east-1")
        else:
            print(f"{Colors.RED}Error: {error_code}{Colors.NC}")
            print(f"Message: {error_message}")

        print()
        print("For more information, see:")
        print("  https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html")
        print("  https://docs.aws.amazon.com/bedrock/latest/userguide/embeddings.html")
        sys.exit(1)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print()
        print(f"{Colors.YELLOW}Aborted by user{Colors.NC}")
        sys.exit(130)
