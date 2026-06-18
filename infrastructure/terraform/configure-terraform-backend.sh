#!/bin/bash

# 환경 변수 설정
# DEPLOYEE_AWS_ACCOUNT_ID
# - Cross-account 배포 시, 배포 대상 AWS 계정 ID를 설정합니다. 지금은 현재 계정 ID를 사용합니다.
# - See: https://aws.amazon.com/ko/blogs/infrastructure-and-automation/manage-multiaccount-multi-region-infrastructure-terraform-aws-cloud9/
export AWS_PAGER=''
export DEPLOYER_AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text) && echo "Deployer AWS Account ID: $DEPLOYER_AWS_ACCOUNT_ID"
export DEPLOYEE_AWS_ACCOUNT_ID=${DEPLOYER_AWS_ACCOUNT_ID} && echo "Deployee AWS Account ID: $DEPLOYEE_AWS_ACCOUNT_ID"
export AWS_REGION="ap-northeast-2" && echo "AWS Regions: $AWS_REGION"
export AWS_BEDROCK_REGION="us-west-2" && echo "AWS Bedrock Region: $AWS_BEDROCK_REGION"
export AXOG_TF_LOCK_TABLE="ax-on-mastery-terraform-lock" && echo "Terraform lock table: $AXOG_TF_LOCK_TABLE"

# S3 버킷 이름 설정
export TF_STATE_BUCKET_NAME="ax-on-mastery-terraform-state-${DEPLOYER_AWS_ACCOUNT_ID}" && echo "Terraform state bucket name: $TF_STATE_BUCKET_NAME"

# S3 버킷 생성 (Terraform 상태 저장소)
aws s3api create-bucket --bucket ${TF_STATE_BUCKET_NAME} --region ${AWS_REGION} --create-bucket-configuration LocationConstraint=${AWS_REGION}

# S3 버킷 버전 관리 활성화
aws s3api put-bucket-versioning --bucket ${TF_STATE_BUCKET_NAME} --versioning-configuration Status=Enabled

# S3 서버 측 암호화 활성화 (AES256 사용)
aws s3api put-bucket-encryption --bucket ${TF_STATE_BUCKET_NAME} --server-side-encryption-configuration '{
  "Rules": [{
    "ApplyServerSideEncryptionByDefault": {
      "SSEAlgorithm": "AES256"
    }
  }]
}'

# 루트 계정 접근 차단
aws s3api put-public-access-block --bucket ${TF_STATE_BUCKET_NAME} --public-access-block-configuration '{
  "BlockPublicAcls": true,
  "IgnorePublicAcls": true,
  "BlockPublicPolicy": true,
  "RestrictPublicBuckets": true
}'

# TLS(HTTPS) 강제 적용을 위해 정책 추가
aws s3api put-bucket-policy --bucket ${TF_STATE_BUCKET_NAME} --policy '{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "EnforceTLS",
    "Effect": "Deny",
    "Principal": "*",
    "Action": "s3:*",
    "Resource": [
      "arn:aws:s3:::'${TF_STATE_BUCKET_NAME}'",
      "arn:aws:s3:::'${TF_STATE_BUCKET_NAME}'/*"
    ],
    "Condition": {
      "Bool": {
        "aws:SecureTransport": "false"
      }
    }
  }]
}'

# DynamoDB 테이블 생성 (Terraform 상태 잠금)
aws dynamodb create-table --table-name ${AXOG_TF_LOCK_TABLE} --region ${AWS_REGION} --attribute-definitions AttributeName=LockID,AttributeType=S --key-schema AttributeName=LockID,KeyType=HASH --billing-mode PAY_PER_REQUEST

