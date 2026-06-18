#!/bin/bash

# describe-opensearch-collection.sh
#
# Describes the OpenSearch Serverless collection deployed by the CloudFormation stack.
# Retrieves collection details, security policies, access policies, VPC endpoints, and tags.
#
# Usage:
#   ./scripts/describe-opensearch-collection.sh [STACK_NAME]
#
# Arguments:
#   STACK_NAME  CloudFormation stack name (default: AxOnMasteryStack)
#
# Examples:
#   ./scripts/describe-opensearch-collection.sh
#   ./scripts/describe-opensearch-collection.sh MyCustomStack

set -euo pipefail

AWS_REGION="${AWS_REGION:-ap-northeast-2}"
STACK_NAME="${1:-AxOnMasteryStack}"

SEPARATOR="================================================================================"
SUB_SEPARATOR="--------------------------------------------------------------------------------"

print_section() {
    echo ""
    echo "$SEPARATOR"
    echo "  $1"
    echo "$SEPARATOR"
    echo ""
}

# --- Check AWS credentials ---
if ! aws sts get-caller-identity &>/dev/null; then
    echo "ERROR: AWS credentials are not configured or have expired."
    echo ""
    echo "Please configure your credentials using one of the following methods:"
    echo "  1. aws configure"
    echo "  2. export AWS_ACCESS_KEY_ID=... && export AWS_SECRET_ACCESS_KEY=..."
    echo "  3. export AWS_PROFILE=your-profile"
    echo "  4. Use an IAM role (EC2 instance profile, ECS task role, etc.)"
    exit 1
fi

CALLER_IDENTITY=$(aws sts get-caller-identity --output json)

print_section "AWS Caller Identity"
echo "Identity: $(echo "$CALLER_IDENTITY" | jq -r '.Arn')"
echo "Account:  $(echo "$CALLER_IDENTITY" | jq -r '.Account')"
echo "Region:   $AWS_REGION"
echo "Stack:    $STACK_NAME"

# --- Get the collection endpoint from CloudFormation outputs ---
print_section "CloudFormation Stack Output"

COLLECTION_ENDPOINT=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$AWS_REGION" \
    --query 'Stacks[0].Outputs[?OutputKey==`OpenSearchCollectionEndpoint`].OutputValue' \
    --output text 2>/dev/null || true)

if [ -z "$COLLECTION_ENDPOINT" ] || [ "$COLLECTION_ENDPOINT" = "None" ]; then
    echo "ERROR: Could not find OpenSearchCollectionEndpoint output in stack '$STACK_NAME'."
    echo "The stack may not have OpenSearch Serverless enabled, or it may not exist."
    exit 1
fi

echo "Collection Endpoint: $COLLECTION_ENDPOINT"

# Extract collection ID from the endpoint URL (format: https://<id>.<region>.aoss.amazonaws.com)
COLLECTION_ID=$(echo "$COLLECTION_ENDPOINT" | sed -E 's|^https://([^.]+)\..*|\1|')

if [ -z "$COLLECTION_ID" ]; then
    echo "ERROR: Could not extract collection ID from endpoint: $COLLECTION_ENDPOINT"
    exit 1
fi

echo "Collection ID:       $COLLECTION_ID"

# --- 1. Collection Details ---
print_section "1. Collection Details (batch-get-collection)"

COLLECTION_DETAIL=$(aws opensearchserverless batch-get-collection \
    --ids "$COLLECTION_ID" \
    --region "$AWS_REGION" \
    --output json 2>/dev/null || true)

if [ -z "$COLLECTION_DETAIL" ]; then
    echo "ERROR: Failed to call opensearchserverless batch-get-collection."
    echo "Ensure you have the 'aoss:BatchGetCollection' permission."
    exit 1
fi

ERROR_COUNT=$(echo "$COLLECTION_DETAIL" | jq '.collectionErrorDetails | length')
if [ "$ERROR_COUNT" -gt 0 ]; then
    echo "ERROR: Failed to retrieve collection details:"
    echo "$COLLECTION_DETAIL" | jq '.collectionErrorDetails'
    exit 1
fi

COLLECTION_NAME=$(echo "$COLLECTION_DETAIL" | jq -r '.collectionDetails[0].name // "N/A"')
COLLECTION_ARN=$(echo "$COLLECTION_DETAIL" | jq -r '.collectionDetails[0].arn // "N/A"')

echo "$COLLECTION_DETAIL" | jq '.collectionDetails[0]'

# --- 2. Network Security Policy ---
print_section "2. Network Security Policy (list-security-policies --type network)"

NETWORK_POLICIES=$(aws opensearchserverless list-security-policies \
    --type network \
    --region "$AWS_REGION" \
    --output json 2>/dev/null || true)

if [ -n "$NETWORK_POLICIES" ]; then
    POLICY_NAMES=$(echo "$NETWORK_POLICIES" | jq -r '.securityPolicySummaries[].name')
    FOUND_NETWORK=false

    for POLICY_NAME in $POLICY_NAMES; do
        POLICY_DETAIL=$(aws opensearchserverless get-security-policy \
            --name "$POLICY_NAME" \
            --type network \
            --region "$AWS_REGION" \
            --output json 2>/dev/null || true)

        if [ -n "$POLICY_DETAIL" ]; then
            POLICY_JSON=$(echo "$POLICY_DETAIL" | jq -r '.securityPolicyDetail.policy // empty')
            if echo "$POLICY_JSON" | jq -e ".[] | select(.Rules[]?.Resource[]? | contains(\"$COLLECTION_NAME\"))" &>/dev/null; then
                FOUND_NETWORK=true
                echo "Policy Name: $POLICY_NAME"
                echo "$SUB_SEPARATOR"
                echo "$POLICY_DETAIL" | jq '.securityPolicyDetail'
            fi
        fi
    done

    if [ "$FOUND_NETWORK" = false ]; then
        echo "(No network security policies found for collection '$COLLECTION_NAME')"
    fi
else
    echo "WARNING: Could not list network security policies."
    echo "Ensure you have the 'aoss:ListSecurityPolicies' permission."
fi

# --- 3. Encryption Security Policy ---
print_section "3. Encryption Security Policy (list-security-policies --type encryption)"

ENCRYPTION_POLICIES=$(aws opensearchserverless list-security-policies \
    --type encryption \
    --region "$AWS_REGION" \
    --output json 2>/dev/null || true)

if [ -n "$ENCRYPTION_POLICIES" ]; then
    POLICY_NAMES=$(echo "$ENCRYPTION_POLICIES" | jq -r '.securityPolicySummaries[].name')
    FOUND_ENCRYPTION=false

    for POLICY_NAME in $POLICY_NAMES; do
        POLICY_DETAIL=$(aws opensearchserverless get-security-policy \
            --name "$POLICY_NAME" \
            --type encryption \
            --region "$AWS_REGION" \
            --output json 2>/dev/null || true)

        if [ -n "$POLICY_DETAIL" ]; then
            POLICY_JSON=$(echo "$POLICY_DETAIL" | jq -r '.securityPolicyDetail.policy // empty')
            if echo "$POLICY_JSON" | jq -e ".Rules[]?.Resource[]? | select(contains(\"$COLLECTION_NAME\"))" &>/dev/null; then
                FOUND_ENCRYPTION=true
                echo "Policy Name: $POLICY_NAME"
                echo "$SUB_SEPARATOR"
                echo "$POLICY_DETAIL" | jq '.securityPolicyDetail'
            fi
        fi
    done

    if [ "$FOUND_ENCRYPTION" = false ]; then
        echo "(No encryption security policies found for collection '$COLLECTION_NAME')"
    fi
else
    echo "WARNING: Could not list encryption security policies."
    echo "Ensure you have the 'aoss:ListSecurityPolicies' permission."
fi

# --- 4. Data Access Policies ---
print_section "4. Data Access Policies (list-access-policies)"

ACCESS_POLICIES=$(aws opensearchserverless list-access-policies \
    --type data \
    --region "$AWS_REGION" \
    --output json 2>/dev/null || true)

if [ -n "$ACCESS_POLICIES" ]; then
    POLICY_NAMES=$(echo "$ACCESS_POLICIES" | jq -r '.accessPolicySummaries[].name')
    FOUND_ACCESS=false
    POLICY_INDEX=0

    for POLICY_NAME in $POLICY_NAMES; do
        POLICY_DETAIL=$(aws opensearchserverless get-access-policy \
            --name "$POLICY_NAME" \
            --type data \
            --region "$AWS_REGION" \
            --output json 2>/dev/null || true)

        if [ -n "$POLICY_DETAIL" ]; then
            POLICY_JSON=$(echo "$POLICY_DETAIL" | jq -r '.accessPolicyDetail.policy // empty')
            if echo "$POLICY_JSON" | jq -e ".[] | select(.Rules[]?.Resource[]? | contains(\"$COLLECTION_NAME\"))" &>/dev/null; then
                FOUND_ACCESS=true
                POLICY_INDEX=$((POLICY_INDEX + 1))
                echo "  [$POLICY_INDEX] $POLICY_NAME"
            fi
        fi
    done

    if [ "$FOUND_ACCESS" = false ]; then
        echo "(No data access policies found for collection '$COLLECTION_NAME')"
    fi
else
    echo "WARNING: Could not list access policies."
    echo "Ensure you have the 'aoss:ListAccessPolicies' permission."
fi

# --- 5. VPC Endpoints ---
print_section "5. VPC Endpoints (list-vpc-endpoints)"

VPC_ENDPOINTS=$(aws opensearchserverless list-vpc-endpoints \
    --region "$AWS_REGION" \
    --output json 2>/dev/null || true)

if [ -n "$VPC_ENDPOINTS" ]; then
    VPCE_IDS=$(echo "$VPC_ENDPOINTS" | jq -r '.vpcEndpointSummaries[].id')
    FOUND_VPCE=false

    for VPCE_ID in $VPCE_IDS; do
        VPCE_DETAIL=$(aws opensearchserverless batch-get-vpc-endpoint \
            --ids "$VPCE_ID" \
            --region "$AWS_REGION" \
            --output json 2>/dev/null || true)

        if [ -n "$VPCE_DETAIL" ]; then
            VPCE_NAME=$(echo "$VPCE_DETAIL" | jq -r '.vpcEndpointDetails[0].name // ""')
            # VPC endpoints in this project are named with the same prefix pattern
            if echo "$VPCE_NAME" | grep -qi "genaichatbot"; then
                FOUND_VPCE=true
                echo "$VPCE_DETAIL" | jq '.vpcEndpointDetails[0]'
            fi
        fi
    done

    if [ "$FOUND_VPCE" = false ]; then
        echo "(No VPC endpoints found matching this collection)"
    fi
else
    echo "WARNING: Could not list VPC endpoints."
    echo "Ensure you have the 'aoss:ListVpcEndpoints' permission."
fi

# --- 6. Tags ---
print_section "6. Tags (list-tags-for-resource)"

if [ "$COLLECTION_ARN" != "N/A" ]; then
    TAGS=$(aws opensearchserverless list-tags-for-resource \
        --resource-arn "$COLLECTION_ARN" \
        --region "$AWS_REGION" \
        --output json 2>/dev/null || true)

    if [ -n "$TAGS" ]; then
        TAG_COUNT=$(echo "$TAGS" | jq '.tags | length')
        if [ "$TAG_COUNT" -gt 0 ]; then
            echo "$TAGS" | jq '.tags'
        else
            echo "(No tags found on this collection)"
        fi
    else
        echo "WARNING: Could not list tags."
        echo "Ensure you have the 'aoss:ListTagsForResource' permission."
    fi
else
    echo "WARNING: Collection ARN not available. Skipping tag retrieval."
fi

# --- Summary ---
print_section "Summary"

STATUS=$(echo "$COLLECTION_DETAIL" | jq -r '.collectionDetails[0].status // "N/A"')
TYPE=$(echo "$COLLECTION_DETAIL" | jq -r '.collectionDetails[0].type // "N/A"')
DASHBOARD_ENDPOINT=$(echo "$COLLECTION_DETAIL" | jq -r '.collectionDetails[0].dashboardEndpoint // "N/A"')
CREATED=$(echo "$COLLECTION_DETAIL" | jq -r '.collectionDetails[0].createdDate // "N/A"')

echo "Name:               $COLLECTION_NAME"
echo "Status:             $STATUS"
echo "Type:               $TYPE"
echo "ARN:                $COLLECTION_ARN"
echo "Collection ID:      $COLLECTION_ID"
echo "Endpoint:           $COLLECTION_ENDPOINT"
echo "Dashboard Endpoint: $DASHBOARD_ENDPOINT"
echo "Created:            $CREATED"
echo ""
echo "Console URL: https://${AWS_REGION}.console.aws.amazon.com/aos/home?region=${AWS_REGION}#opensearch/collections/${COLLECTION_NAME}"
