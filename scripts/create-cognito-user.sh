#!/bin/bash

if [ "$#" -lt 2 ]; then
		echo "Usage: $0 <user_email> <user_password>"
		echo "Example: $0 user@example.com password123"
		exit 1
fi

USER_EMAIL=$1
USER_PASSWORD=$2

# AWS Cognito User Pool ID
COGNITO_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack --query "Stacks[0].Outputs[?OutputKey=='AuthenticationUserPoolId'].OutputValue" --output text) || exit

# Create a new user in the Cognito User Pool.
aws cognito-idp admin-create-user \
  --user-pool-id ${COGNITO_USER_POOL_ID} \
  --username ${USER_EMAIL} \
  --temporary-password MyTemp123! \
  --message-action SUPPRESS \
	--output text

# Set the user's password to the specified password.
aws cognito-idp admin-set-user-password \
  --user-pool-id ${COGNITO_USER_POOL_ID} \
  --username ${USER_EMAIL} \
  --password ${USER_PASSWORD} \
  --permanent \
	--output text

echo "User ${USER_EMAIL} created with permanent password ${USER_PASSWORD}."

# Add the user to the group "admin".
aws cognito-idp admin-add-user-to-group \
  --user-pool-id ${COGNITO_USER_POOL_ID} \
  --username ${USER_EMAIL} \
  --group-name admin

echo "User ${USER_EMAIL} added to group admin."