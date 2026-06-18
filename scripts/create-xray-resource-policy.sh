#!/bin/bash

AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text) && echo "AWS_ACCOUNT_ID: $AWS_ACCOUNT_ID"
AWS_REGION=$(aws configure get region) && echo "AWS_REGION: $AWS_REGION"

aws xray put-resource-policy --policy-name XRayResourcePolicy \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Effect": "Allow",
        "Principal": {
          "Service": "sns.amazonaws.com"
        },
        "Action": [
          "xray:PutTraceSegments",
          "xray:GetSamplingRules",
          "xray:GetSamplingTargets"
        ],
        "Resource": "*",
        "Condition": {
          "StringEquals": {
            "aws:SourceAccount": "'$AWS_ACCOUNT_ID'"
          },
          "StringLike": {
            "aws:SourceArn": "arn:aws:sns:'$AWS_REGION':'$AWS_ACCOUNT_ID':*"
          }
        }
      }
    ]
  }'

# List the resource policies to verify the policy was created.
aws xray list-resource-policies

# Delete the resource policy if it already exists.
aws xray delete-resource-policy --policy-name XRayResourcePolicy || true
