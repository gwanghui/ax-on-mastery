#!/bin/bash

# IAM User 생성.
aws iam create-user --user-name admin --output text

# Permission Policy 설정.
aws iam attach-user-policy --user-name admin --policy-arn arn:aws:iam::aws:policy/AdministratorAccess --output text

# Verify.
aws iam get-user --user-name admin --output text
aws iam list-attached-user-policies --user-name admin --output text

# Create access key.
aws iam create-access-key --user-name admin --output text
