#!/usr/bin/env python3

"""
Bedrock Marketplace Model Activation Script
This script activates Bedrock models that require marketplace permissions.
It must be run once per AWS account by a user with AWS Marketplace permissions.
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
    NC = '\033[0m'  # No Color


def print_banner():
    """Print script banner"""
    print(f"{Colors.YELLOW}========================================{Colors.NC}")
    print(f"{Colors.YELLOW}Bedrock Model Activation{Colors.NC}")
    print(f"{Colors.YELLOW}========================================{Colors.NC}")
    print()


def get_aws_identity(session):
    """Get current AWS identity information"""
    try:
        sts = session.client('sts')
        identity = sts.get_caller_identity()
        return {
            'account': identity['Account'],
            'arn': identity['Arn']
        }
    except NoCredentialsError:
        print(f"{Colors.RED}✗ AWS credentials are not configured{Colors.NC}")
        print("Please configure AWS credentials using 'aws configure' or environment variables")
        sys.exit(1)
    except Exception as e:
        print(f"{Colors.RED}✗ Failed to get AWS identity: {e}{Colors.NC}")
        sys.exit(1)


def activate_model(model_id, region):
    """
    Activate the Bedrock model by invoking it once

    Args:
        model_id: The Bedrock model ID to activate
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

        # Prepare request body
        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "messages": [
                {
                    "role": "user",
                    "content": "Hello, this is a test message to activate the model."
                }
            ],
            "max_tokens": 10
        }

        # Invoke the model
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
        description='Activate Bedrock Marketplace models',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                        # Interactive mode with defaults
  %(prog)s --yes                                  # Non-interactive mode with defaults
  %(prog)s MODEL_ID REGION                        # Custom model and region
  %(prog)s --yes MODEL_ID REGION                  # Non-interactive with custom values
"""
    )

    parser.add_argument(
        'model_id',
        nargs='?',
        default='us.anthropic.claude-sonnet-4-5-20250929-v1:0',
        help='Bedrock model ID (default: us.anthropic.claude-sonnet-4-5-20250929-v1:0)'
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

    # Use the aws_bedrock_region parameter
    region = args.aws_bedrock_region

    # Print banner
    print_banner()

    print(f"Model ID: {args.model_id}")
    print(f"Region:   {region}")
    print()

    # Create boto3 session
    session = boto3.Session(region_name=region)

    # Get and display AWS identity
    identity = get_aws_identity(session)
    print(f"{Colors.YELLOW}Current AWS Identity:{Colors.NC}")
    print(f"  Account: {identity['account']}")
    print(f"  ARN:     {identity['arn']}")
    print()

    # Display important information
    print(f"{Colors.YELLOW}Important:{Colors.NC}")
    print("  - This script requires AWS Marketplace permissions")
    print("  - For Anthropic models, first-time users may need to submit use case details")
    print("  - This needs to be run only ONCE per AWS account")
    print()

    # Confirmation prompt
    if not args.yes:
        response = input("Press Enter to continue or Ctrl+C to abort...")
        print()

    # Activate model
    print(f"{Colors.YELLOW}Activating model...{Colors.NC}")
    print(f"Invoking model: {args.model_id}")
    print()

    success, result = activate_model(args.model_id, region)

    if success:
        print(f"{Colors.GREEN}✓ Model activated successfully!{Colors.NC}")
        print()
        print("Response:")
        print(json.dumps(result, indent=2))
        print()
        print(f"{Colors.GREEN}The model is now available for all users in your AWS account.{Colors.NC}")
        print(f"{Colors.GREEN}You can proceed with deploying your application.{Colors.NC}")
        sys.exit(0)
    else:
        print(f"{Colors.RED}✗ Model activation failed{Colors.NC}")
        print()

        error_code = result.get('code', 'Unknown')
        error_message = result.get('message', 'Unknown error')

        # Handle specific error codes
        if error_code == 'AccessDeniedException':
            print(f"{Colors.RED}Error: Access Denied{Colors.NC}")
            print("Your current AWS credentials do not have AWS Marketplace permissions.")
            print()
            print("Required permissions:")
            print("  - bedrock:InvokeModel")
            print("  - aws-marketplace:Subscribe (for marketplace models)")
            print()
            print("Please contact your AWS account administrator to grant these permissions.")
        elif error_code == 'ValidationException':
            print(f"{Colors.RED}Error: Validation Error{Colors.NC}")
            print("The model ID or request format may be incorrect.")
            print(f"Please verify the model ID: {args.model_id}")
        elif error_code == 'ResourceNotFoundException':
            print(f"{Colors.RED}Error: Model Not Found{Colors.NC}")
            print(f"The model may not be available in region: {region}")
            print("Please check the model availability in the AWS Bedrock console.")
        else:
            print(f"{Colors.RED}Error: {error_code}{Colors.NC}")
            print(f"Message: {error_message}")

        print()
        print("For more information, see:")
        print("  https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html")
        sys.exit(1)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print()
        print(f"{Colors.YELLOW}Aborted by user{Colors.NC}")
        sys.exit(130)
