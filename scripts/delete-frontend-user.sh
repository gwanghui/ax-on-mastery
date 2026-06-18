#!/bin/bash

set -e

# 삭제할 사용자 이메일을 인자로 받습니다.
USER_EMAIL=$1

# 이메일이 비어 있으면 사용법을 출력하고 종료합니다.
if [ -z "$USER_EMAIL" ]; then
  echo "Usage: $0 <user-email>"
  echo "Ex) $0 user@example.com"
  echo "Exiting..."
  exit 1
fi

# CloudFormation 스택 "AxOnMasteryStack"에서 Cognito User Pool ID를 조회합니다.
USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack --query "Stacks[0].Outputs[?starts_with(OutputKey, 'AuthenticationUserPoolId')].OutputValue | [0]" --output text) || exit
echo "User Pool ID: $USER_POOL_ID"

# 해당 사용자를 Cognito User Pool에서 삭제합니다.
aws cognito-idp admin-delete-user \
  --user-pool-id "${USER_POOL_ID}" \
  --username "${USER_EMAIL}"

echo "User '${USER_EMAIL}' deleted successfully."
