#!/bin/bash

set -e

# Set user email and password from arguments.
USER_EMAIL=$1
USER_PASSWORD=$2

# If the user email or password is empty, then exit.
if [ -z "$USER_EMAIL" ] || [ -z "$USER_PASSWORD" ]; then
  echo "Usage: $0 <user-email> <password>"
  echo "Ex) $0 user@example.com 'MyP@ssw0rd!'"
  echo "Exiting..."
  exit 1
fi

# Get Amazon Cognito user pool ID with CloudFormation name "AxOnMasteryStack".
USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack --query "Stacks[0].Outputs[?starts_with(OutputKey, 'AuthenticationUserPoolId')].OutputValue | [0]" --output text) || exit
echo "User Pool ID: $USER_POOL_ID"

# Add a user to the Amazon Cognito user pool with email_verified=true.
aws cognito-idp admin-create-user \
  --user-pool-id "${USER_POOL_ID}" \
  --username "${USER_EMAIL}" \
  --user-attributes Name=email,Value="${USER_EMAIL}" Name=email_verified,Value=true \
  --message-action SUPPRESS

# Set the user's permanent password (skips FORCE_CHANGE_PASSWORD state).
aws cognito-idp admin-set-user-password \
  --user-pool-id "${USER_POOL_ID}" \
  --username "${USER_EMAIL}" \
  --password "${USER_PASSWORD}" \
  --permanent

# Add the user to the "admin" group.
aws cognito-idp admin-add-user-to-group \
  --user-pool-id "${USER_POOL_ID}" \
  --username "${USER_EMAIL}" \
  --group-name admin

echo "User '${USER_EMAIL}' created, confirmed, and added to 'admin' group successfully."
