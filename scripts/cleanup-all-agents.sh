#!/bin/bash

# Script to delete all AgentCore Runtimes
# This script directly queries AgentCore Runtime API to find and delete all agents

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# AgentCore is in us-west-2
AGENTCORE_REGION="us-west-2"

echo -e "${YELLOW}=== AgentCore Runtime Cleanup Script ===${NC}"
echo ""

# Check AWS CLI is available
if ! command -v aws &> /dev/null; then
    echo -e "${RED}Error: AWS CLI is not installed or not in PATH${NC}"
    exit 1
fi

# Check AWS credentials
echo "Checking AWS credentials..."
if ! aws sts get-caller-identity --region "$AGENTCORE_REGION" &> /dev/null; then
    echo -e "${RED}Error: AWS credentials are not configured or invalid${NC}"
    echo "Please configure AWS credentials using 'aws configure' or set environment variables."
    exit 1
fi
echo -e "${GREEN}AWS credentials OK${NC}"
echo ""

# List all AgentCore Runtimes
echo "Querying AgentCore Runtime API in $AGENTCORE_REGION..."
AGENTS_JSON=$(aws bedrock-agentcore-control list-agent-runtimes \
    --region "$AGENTCORE_REGION" \
    --output json 2>&1)

if [ $? -ne 0 ]; then
    echo -e "${RED}Error: Failed to list AgentCore Runtimes${NC}"
    echo "Error details: $AGENTS_JSON"
    echo ""
    echo "Possible causes:"
    echo "  1. Insufficient permissions to list agent runtimes"
    echo "  2. AgentCore service not available in region"
    exit 1
fi

# Parse agent count
AGENT_COUNT=$(echo "$AGENTS_JSON" | jq -r '.agentRuntimes | length')

if [ "$AGENT_COUNT" -eq 0 ]; then
    echo -e "${YELLOW}No AgentCore Runtimes found. Nothing to delete.${NC}"
    exit 0
fi

echo -e "${YELLOW}Found $AGENT_COUNT AgentCore Runtime(s) to delete:${NC}"
echo ""

# Display agents
echo "$AGENTS_JSON" | jq -r '.agentRuntimes[] | "  - Runtime ID: \(.agentRuntimeId), Name: \(.agentRuntimeName // "N/A"), Status: \(.status)"'
echo ""

# Confirmation prompt
read -p "$(echo -e ${RED}Are you sure you want to delete ALL AgentCore Runtimes? This action cannot be undone. [y/N]: ${NC})" -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo -e "${YELLOW}Aborted by user.${NC}"
    exit 0
fi

echo ""
echo -e "${YELLOW}Starting cleanup process...${NC}"
echo ""

# Track results
SUCCESS_COUNT=0
FAILED_COUNT=0
FAILED_AGENTS=()

# Process each agent
echo "$AGENTS_JSON" | jq -c '.agentRuntimes[]' | while read -r agent; do
    RUNTIME_ID=$(echo "$agent" | jq -r '.agentRuntimeId')
    RUNTIME_NAME=$(echo "$agent" | jq -r '.agentRuntimeName // "N/A"')
    
    echo -e "${YELLOW}Deleting AgentCore Runtime: $RUNTIME_NAME (ID: $RUNTIME_ID)${NC}"
    
    # Delete AgentCore Runtime
    DELETE_RESULT=$(aws bedrock-agentcore-control delete-agent-runtime \
        --agent-runtime-id "$RUNTIME_ID" \
        --region "$AGENTCORE_REGION" \
        2>&1)
    
    # Check if deletion was successful
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Successfully deleted AgentCore Runtime: $RUNTIME_NAME${NC}"
        SUCCESS_COUNT=$((SUCCESS_COUNT + 1))
    else
        echo -e "${RED}✗ Failed to delete AgentCore Runtime: $RUNTIME_NAME${NC}"
        echo "  Error: $DELETE_RESULT"
        FAILED_COUNT=$((FAILED_COUNT + 1))
        FAILED_AGENTS+=("$RUNTIME_NAME ($RUNTIME_ID)")
    fi
    
    echo ""
done

# Summary
echo -e "${YELLOW}=== Cleanup Summary ===${NC}"
echo -e "${GREEN}Successfully deleted: $SUCCESS_COUNT AgentCore Runtime(s)${NC}"

if [ $FAILED_COUNT -gt 0 ]; then
    echo -e "${RED}Failed to delete: $FAILED_COUNT AgentCore Runtime(s)${NC}"
    echo ""
    echo -e "${RED}Failed runtimes:${NC}"
    for failed_agent in "${FAILED_AGENTS[@]}"; do
        echo -e "  ${RED}- $failed_agent${NC}"
    done
    exit 1
else
    echo -e "${GREEN}All AgentCore Runtimes deleted successfully!${NC}"
fi
