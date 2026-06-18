#!/bin/bash

# post-configure-vscode-server.sh
# Script to configure VSCode server and activate Bedrock models

set -e  # Exit on any error

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default stack name
STACK_NAME="AxOnMasteryStack"

# Parse command-line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --stack-name)
            STACK_NAME="$2"
            shift 2
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            echo "Usage: $0 [--stack-name STACK_NAME]"
            exit 1
            ;;
    esac
done

echo "=================================================="
echo "VSCode Server Post-Configuration Script"
echo "=================================================="
echo "Stack Name: ${STACK_NAME}"
echo ""

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
echo "Script directory: ${SCRIPT_DIR}"
echo ""

# Initialize pyenv environment
echo "Initializing pyenv environment..."
export PYENV_ROOT="$HOME/.pyenv"
if [ -d "$PYENV_ROOT/bin" ]; then
    export PATH="$PYENV_ROOT/bin:$PATH"
    eval "$(pyenv init --path)"
    eval "$(pyenv init -)"
    eval "$(pyenv virtualenv-init -)"

    # Change to script directory to pick up .python-version
    cd "${SCRIPT_DIR}"

    # Activate the .venv virtualenv if it exists
    if pyenv virtualenvs --bare | grep -q "\.venv"; then
        pyenv activate .venv 2>/dev/null || true
    fi

    echo -e "${GREEN}✓ pyenv initialized${NC}"
    echo "Python version: $(python --version 2>&1 || echo 'not found')"
    echo "Python path: $(which python 2>&1 || echo 'not found')"
    echo "Pip path: $(which pip 2>&1 || echo 'not found')"
else
    echo -e "${YELLOW}⚠ pyenv not found at $PYENV_ROOT, using system Python${NC}"
fi
echo ""

# Step 1: Install boto3
echo "Step 1: Installing boto3==1.42.25..."
if pip install -qU boto3==1.42.25; then
    echo -e "${GREEN}✓ boto3 installation successful${NC}"
else
    echo -e "${RED}✗ Failed to install boto3${NC}"
    exit 1
fi
echo ""

# Step 2: Verify first Python script exists
PYTHON_SCRIPT_1="${SCRIPT_DIR}/scripts/activate-bedrock-model-with-role.py"
if [ ! -f "${PYTHON_SCRIPT_1}" ]; then
    echo -e "${RED}✗ Error: Python script not found at ${PYTHON_SCRIPT_1}${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Found Python script: ${PYTHON_SCRIPT_1}${NC}"
echo ""

# Step 3: Verify second Python script exists
PYTHON_SCRIPT_2="${SCRIPT_DIR}/scripts/activate-bedrock-embedding-model.py"
if [ ! -f "${PYTHON_SCRIPT_2}" ]; then
    echo -e "${RED}✗ Error: Python script not found at ${PYTHON_SCRIPT_2}${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Found Python script: ${PYTHON_SCRIPT_2}${NC}"
echo ""

# Initialize exit code tracking
FINAL_EXIT_CODE=0

# Step 4: Execute first Bedrock model activation script
echo "Step 3: Activating Bedrock models (Claude Sonnet)..."
echo "Running: python ${PYTHON_SCRIPT_1} --stack-name ${STACK_NAME} --yes"
echo ""

if python "${PYTHON_SCRIPT_1}" --stack-name "${STACK_NAME}" --yes; then
    echo ""
    echo -e "${GREEN}✓ First model activation completed${NC}"
    echo ""
else
    EXIT_CODE=$?
    FINAL_EXIT_CODE=${EXIT_CODE}
    echo ""
    echo -e "${RED}✗ FAILURE: First model activation failed${NC}"
    echo -e "${RED}Exit code: ${EXIT_CODE}${NC}"
    echo -e "${YELLOW}⚠ If you did not choose to deploy the stack, you can ignore this error.${NC}"    
    echo -e "${YELLOW}⚠ Continuing with next step...${NC}"
    echo ""
fi

# Step 5: Execute second Bedrock model activation script
echo "Step 4: Activating Bedrock embedding models (Cohere Embed v4)..."
echo "Running: python ${PYTHON_SCRIPT_2} --yes"
echo ""

if python "${PYTHON_SCRIPT_2}" --yes; then
    echo ""
    echo -e "${GREEN}✓ Second model activation completed${NC}"
    echo ""
else
    EXIT_CODE=$?
    FINAL_EXIT_CODE=${EXIT_CODE}
    echo ""
    echo -e "${RED}✗ FAILURE: Embedding model activation failed${NC}"
    echo -e "${RED}Exit code: ${EXIT_CODE}${NC}"
    echo ""
fi

# Final summary
echo "=================================================="
if [ ${FINAL_EXIT_CODE} -eq 0 ]; then
    echo -e "${GREEN}✓ SUCCESS: All Bedrock model activations completed${NC}"
else
    echo -e "${RED}✗ FAILURE: One or more model activations failed${NC}"
    echo -e "${RED}Final exit code: ${FINAL_EXIT_CODE}${NC}"
fi
echo "=================================================="

exit ${FINAL_EXIT_CODE}