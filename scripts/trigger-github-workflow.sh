#!/bin/bash

# 예시: ./scripts/trigger-github-workflow.sh "498486469311,570836888025,966627132498"

set -e

# Take the first argument as a comma-separated list of AWS account IDs
aws_accounts=$1

# If the first argument is not provided or is empty, then just executte the workflow without any input
if [ -z "$aws_accounts" ]; then
	gh workflow run deploy.yaml --ref main
	exit 0
fi

# Check if the first argument is a comma-separated list of AWS account IDs.
if [[ $aws_accounts != *","* ]]; then
	gh workflow run deploy.yaml --ref main -f aws_account="$aws_accounts"
	exit 0
fi 2>&1

# Check if jq is installed.
if ! command -v jq &> /dev/null; then
	echo "jq is not installed. Please install jq to continue."
	exit 1
fi

# Convert the comma-separated list to a JSON array.
aws_accounts_json=$(jq -n --arg accounts "$aws_accounts" '$accounts | split(",")')

# Trigger the GitHub workflow with the aws_account input.
gh workflow run deploy.yaml --ref main -f aws_account="$aws_accounts_json"