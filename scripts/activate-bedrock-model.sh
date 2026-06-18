#!/bin/bash

# Bedrock Marketplace Model Activation Script
# This script activates Bedrock models that require marketplace permissions.
# It must be run once per AWS account by a user with AWS Marketplace permissions.

set -e

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default configuration
DEFAULT_MODEL_ID="us.anthropic.claude-sonnet-4-5-20250929-v1:0"
DEFAULT_REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-ap-northeast-2}}"

# Usage function
usage() {
    echo "Usage: $0 [OPTIONS] [MODEL_ID] [REGION]"
    echo ""
    echo "Options:"
    echo "  -y, --yes    Skip confirmation prompt (for automation)"
    echo "  -h, --help   Show this help message"
    echo ""
    echo "Arguments:"
    echo "  MODEL_ID     Bedrock model ID (default: $DEFAULT_MODEL_ID)"
    echo "  REGION       AWS region (default: $DEFAULT_REGION)"
    echo ""
    echo "Examples:"
    echo "  $0                                  # Interactive mode with defaults"
    echo "  $0 --yes                            # Non-interactive mode with defaults"
    echo "  $0 MODEL_ID REGION                  # Custom model and region"
    echo "  $0 --yes MODEL_ID REGION            # Non-interactive with custom values"
    exit 0
}

# Parse command line arguments
SKIP_PROMPT=false
MODEL_ID=""
REGION=""

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            usage
            ;;
        -y|--yes)
            SKIP_PROMPT=true
            shift
            ;;
        *)
            if [ -z "$MODEL_ID" ]; then
                MODEL_ID="$1"
            elif [ -z "$REGION" ]; then
                REGION="$1"
            fi
            shift
            ;;
    esac
done

MODEL_ID="${MODEL_ID:-$DEFAULT_MODEL_ID}"
REGION="${REGION:-$DEFAULT_REGION}"

echo -e "${YELLOW}========================================${NC}"
echo -e "${YELLOW}Bedrock Model Activation${NC}"
echo -e "${YELLOW}========================================${NC}"
echo ""
echo "Model ID: $MODEL_ID"
echo "Region:   $REGION"
echo ""

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo -e "${RED}✗ AWS CLI is not installed${NC}"
    echo "Please install AWS CLI: https://aws.amazon.com/cli/"
    exit 1
fi

# Check AWS credentials
if ! aws sts get-caller-identity --region "$REGION" &> /dev/null; then
    echo -e "${RED}✗ AWS credentials are not configured${NC}"
    echo "Please configure AWS credentials using 'aws configure' or environment variables"
    exit 1
fi

# Display current AWS identity
CALLER_IDENTITY=$(aws sts get-caller-identity --region "$REGION" --output json)
ACCOUNT_ID=$(echo "$CALLER_IDENTITY" | grep -o '"Account": "[^"]*' | cut -d'"' -f4)
USER_ARN=$(echo "$CALLER_IDENTITY" | grep -o '"Arn": "[^"]*' | cut -d'"' -f4)

echo -e "${YELLOW}Current AWS Identity:${NC}"
echo "  Account: $ACCOUNT_ID"
echo "  ARN:     $USER_ARN"
echo ""

echo -e "${YELLOW}Important:${NC}"
echo "  - This script requires AWS Marketplace permissions"
echo "  - For Anthropic models, first-time users may need to submit use case details"
echo "  - This needs to be run only ONCE per AWS account"
echo ""

if [ "$SKIP_PROMPT" = false ]; then
    read -p "Press Enter to continue or Ctrl+C to abort..."
    echo ""
fi

# Create temporary files
RESPONSE_FILE=$(mktemp)
REQUEST_FILE=$(mktemp)
ERROR_LOG=$(mktemp)
trap "rm -f $RESPONSE_FILE $REQUEST_FILE $ERROR_LOG" EXIT

# Prepare request body
cat > "$REQUEST_FILE" << 'EOF'
{
  "anthropic_version": "bedrock-2023-05-31",
  "messages": [
    {
      "role": "user",
      "content": "Hello, this is a test message to activate the model."
    }
  ],
  "max_tokens": 10
}
EOF

echo -e "${YELLOW}Activating model...${NC}"
echo "Invoking: aws bedrock-runtime invoke-model"
echo ""

# Invoke the model
if aws bedrock-runtime invoke-model \
    --model-id "$MODEL_ID" \
    --region "$REGION" \
    --body "file://$REQUEST_FILE" \
    "$RESPONSE_FILE" 2>"$ERROR_LOG"; then

    echo ""
    echo -e "${GREEN}✓ Model activated successfully!${NC}"
    echo ""

    # Check if response file has content
    if [ -s "$RESPONSE_FILE" ]; then
        echo "Response:"
        cat "$RESPONSE_FILE" | python3 -m json.tool 2>/dev/null || cat "$RESPONSE_FILE"
    else
        echo "Response: (empty response file)"
    fi
    echo ""
    echo -e "${GREEN}The model is now available for all users in your AWS account.${NC}"
    echo -e "${GREEN}You can proceed with deploying your application.${NC}"

    rm -f "$ERROR_LOG"
    exit 0
else
    EXIT_CODE=$?
    echo ""
    echo -e "${RED}✗ Model activation failed${NC}"
    echo ""

    # Check for common error patterns
    if grep -q "AccessDeniedException" "$ERROR_LOG" 2>/dev/null; then
        echo -e "${RED}Error: Access Denied${NC}"
        echo "Your current AWS credentials do not have AWS Marketplace permissions."
        echo ""
        echo "Required permissions:"
        echo "  - bedrock:InvokeModel"
        echo "  - aws-marketplace:Subscribe (for marketplace models)"
        echo ""
        echo "Please contact your AWS account administrator to grant these permissions."
    elif grep -q "ValidationException" "$ERROR_LOG" 2>/dev/null; then
        echo -e "${RED}Error: Validation Error${NC}"
        echo "The model ID or request format may be incorrect."
        echo "Please verify the model ID: $MODEL_ID"
    elif grep -q "ResourceNotFoundException" "$ERROR_LOG" 2>/dev/null; then
        echo -e "${RED}Error: Model Not Found${NC}"
        echo "The model may not be available in region: $REGION"
        echo "Please check the model availability in the AWS Bedrock console."
    else
        echo -e "${RED}Error details:${NC}"
        cat "$ERROR_LOG"
    fi

    echo ""
    echo "For more information, see:"
    echo "  https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html"

    rm -f "$ERROR_LOG"
    exit $EXIT_CODE
fi
