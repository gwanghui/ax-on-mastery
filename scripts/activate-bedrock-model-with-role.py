#!/usr/bin/env python3

"""
Bedrock Marketplace Model Activation Script with Role Assumption
This script activates Bedrock models by assuming a specific IAM role.
This is useful for testing with the exact role used by batch jobs.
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
    print(f"{Colors.YELLOW}Bedrock Model Activation (with Role){Colors.NC}")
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


def assume_role(role_arn, session_name='bedrock-activation'):
    """
    Assume an IAM role and return temporary credentials

    Args:
        role_arn: The ARN of the role to assume
        session_name: Session name for the assumed role session

    Returns:
        dict: Temporary credentials
    """
    try:
        sts = boto3.client('sts')

        print(f"{Colors.BLUE}Assuming role: {role_arn}{Colors.NC}")
        print(f"Session name: {session_name}")
        print()

        response = sts.assume_role(
            RoleArn=role_arn,
            RoleSessionName=session_name,
            DurationSeconds=3600  # 1 hour
        )

        credentials = response['Credentials']

        print(f"{Colors.GREEN}✓ Successfully assumed role{Colors.NC}")
        print(f"Assumed role ARN: {response['AssumedRoleUser']['Arn']}")
        print()

        return {
            'aws_access_key_id': credentials['AccessKeyId'],
            'aws_secret_access_key': credentials['SecretAccessKey'],
            'aws_session_token': credentials['SessionToken']
        }

    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_message = e.response['Error']['Message']

        print(f"{Colors.RED}✗ Failed to assume role{Colors.NC}")
        print(f"Error: {error_code}")
        print(f"Message: {error_message}")
        print()

        if error_code == 'AccessDenied':
            print("Make sure your current credentials have permission to assume this role.")
            print("Required permission: sts:AssumeRole")

        sys.exit(1)
    except Exception as e:
        print(f"{Colors.RED}✗ Unexpected error assuming role: {e}{Colors.NC}")
        sys.exit(1)


def activate_model(model_id, region, credentials=None):
    """
    Activate the Bedrock model by invoking it once

    Args:
        model_id: The Bedrock model ID to activate
        region: AWS region
        credentials: Optional AWS credentials dict

    Returns:
        tuple: (success, response_or_error)
    """
    try:
        # Create Bedrock Runtime client with optional credentials
        if credentials:
            bedrock_runtime = boto3.client(
                service_name='bedrock-runtime',
                region_name=region,
                **credentials
            )
        else:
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


def get_stack_output(stack_name, output_key):
    """
    Get CloudFormation stack output value

    Args:
        stack_name: CloudFormation stack name
        output_key: Output key to retrieve

    Returns:
        str: Output value or None if not found
    """
    try:
        cfn = boto3.client('cloudformation')
        response = cfn.describe_stacks(StackName=stack_name)

        if not response['Stacks']:
            return None

        outputs = response['Stacks'][0].get('Outputs', [])
        for output in outputs:
            if output['OutputKey'] == output_key:
                return output['OutputValue']

        return None
    except Exception as e:
        print(f"{Colors.RED}Warning: Could not retrieve stack output: {e}{Colors.NC}")
        return None


def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description='Activate Bedrock Marketplace models by assuming an IAM role',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Using explicit role ARN
  %(prog)s --role-arn arn:aws:iam::123456789012:role/FileImportJobRole --yes

  # Using CloudFormation stack output
  %(prog)s --stack-name AxOnMasteryStack --output-key FileImportJobRole --yes

  # With custom model and region
  %(prog)s --role-arn ROLE_ARN --aws-bedrock-region us-east-1 MODEL_ID --yes
"""
    )

    parser.add_argument(
        'model_id',
        nargs='?',
        default='us.anthropic.claude-sonnet-4-5-20250929-v1:0',
        help='Bedrock model ID (default: us.anthropic.claude-sonnet-4-5-20250929-v1:0)'
    )
    parser.add_argument(
        '--role-arn',
        dest='role_arn',
        help='IAM Role ARN to assume (e.g., arn:aws:iam::ACCOUNT:role/FileImportJobRole)'
    )
    parser.add_argument(
        '--stack-name',
        dest='stack_name',
        default='AxOnMasteryStack',
        help='CloudFormation stack name to get role ARN from (default: AxOnMasteryStack)'
    )
    parser.add_argument(
        '--output-key',
        dest='output_key',
        default='FileImportJobRole',
        help='CloudFormation output key for role ARN (default: FileImportJobRole)'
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

    # Get role ARN
    role_arn = args.role_arn
    if not role_arn and args.stack_name:
        print(f"{Colors.BLUE}Retrieving role ARN from CloudFormation stack...{Colors.NC}")
        print(f"Stack name: {args.stack_name}")
        print(f"Output key: {args.output_key}")
        print()

        role_arn = get_stack_output(args.stack_name, args.output_key)

        if not role_arn:
            print(f"{Colors.RED}✗ Could not find output '{args.output_key}' in stack '{args.stack_name}'{Colors.NC}")
            print()
            print("Please either:")
            print("  1. Provide --role-arn explicitly, or")
            print("  2. Ensure the stack exists and has the specified output")
            sys.exit(1)

        print(f"{Colors.GREEN}✓ Found role ARN: {role_arn}{Colors.NC}")
        print()

    if not role_arn:
        print(f"{Colors.RED}✗ Role ARN is required{Colors.NC}")
        print()
        print("Please provide either:")
        print("  --role-arn ARN          Explicit role ARN")
        print("  --stack-name NAME       CloudFormation stack name")
        print()
        parser.print_help()
        sys.exit(1)

    print(f"Model ID: {args.model_id}")
    print(f"Region:   {region}")
    print(f"Role ARN: {role_arn}")
    print()

    # Create boto3 session
    session = boto3.Session()

    # Get and display current AWS identity
    identity = get_aws_identity(session)
    print(f"{Colors.YELLOW}Current AWS Identity:{Colors.NC}")
    print(f"  Account: {identity['account']}")
    print(f"  ARN:     {identity['arn']}")
    print()

    # Display important information
    print(f"{Colors.YELLOW}Important:{Colors.NC}")
    print("  - This script will assume the specified IAM role")
    print("  - The role must have bedrock:InvokeModel permission")
    print("  - For Marketplace models, first-time invocation may require additional permissions")
    print("  - This activation applies to the entire AWS account")
    print()

    # Confirmation prompt
    if not args.yes:
        response = input("Press Enter to continue or Ctrl+C to abort...")
        print()

    # Assume role
    credentials = assume_role(role_arn)

    # Activate model with assumed role credentials
    print(f"{Colors.YELLOW}Activating model with assumed role...{Colors.NC}")
    print(f"Invoking model: {args.model_id}")
    print()

    success, result = activate_model(args.model_id, region, credentials)

    if success:
        print(f"{Colors.GREEN}✓ Model activated successfully!{Colors.NC}")
        print()
        print("Response:")
        print(json.dumps(result, indent=2))
        print()
        print(f"{Colors.GREEN}The model is now available for all users and roles in your AWS account.{Colors.NC}")
        print(f"{Colors.GREEN}Batch jobs using {role_arn.split('/')[-1]} can now use this model.{Colors.NC}")
        sys.exit(0)
    else:
        print(f"{Colors.RED}✗ Model activation failed{Colors.NC}")
        print()

        error_code = result.get('code', 'Unknown')
        error_message = result.get('message', 'Unknown error')

        # Handle specific error codes
        if error_code == 'AccessDeniedException':
            print(f"{Colors.RED}Error: Access Denied{Colors.NC}")
            print(f"The role {role_arn} does not have sufficient permissions.")
            print()
            print("Required permissions:")
            print("  - bedrock:InvokeModel")
            print("  - aws-marketplace:Subscribe (for marketplace models)")
            print()
            print("Check the role's IAM policies and trust relationship.")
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
