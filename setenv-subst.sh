#!/bin/bash

set -e

# Set input file as the first argument, if not set then default to ".env.sample"
input_file=${1:-".env.subst"}

# Also set the output file as the second argument, if not set then default to ".env"
output_file=${2:-".env"}

# AWS CloudFormation 스택에서 값들을 읽어오기
STACK_NAME="AxOnMasteryStack"
REGION="ap-northeast-2"

# 환경 변수 설정
export TZ="Asia/Seoul"
export AWS_REGION="ap-northeast-2"
export AWS_DEFAULT_REGION="ap-northeast-2"

# CloudFormation 스택에서 값들을 읽어와서 환경 변수로 설정
export AUTHENTICATION_USER_POOL_ID=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`AuthenticationUserPoolId`].OutputValue' --output text)
export CONFIG_PARAMETER_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`SharedConfigParameterName`].OutputValue' --output text)
export WORKSPACES_TABLE_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`WorkspacesTableName`].OutputValue' --output text)
export DOCUMENTS_TABLE_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`DocumentsTableName`].OutputValue' --output text)
export SESSIONS_TABLE_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`SessionsTableName`].OutputValue' --output text)
export API_KEYS_SECRETS_ARN=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`ApiKeySecretsArn`].OutputValue' --output text)
export SAGEMAKER_RAG_MODELS_ENDPOINT=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`SageMakerRagModelsEndpoint`].OutputValue' --output text)
export UPLOAD_BUCKET_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`DataImportUploadBucketName`].OutputValue' --output text)
export PROCESSING_BUCKET_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`DataImportProcessingBucketName`].OutputValue' --output text)
export OPEN_SEARCH_COLLECTION_ENDPOINT=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`OpenSearchCollectionEndpoint`].OutputValue' --output text)
export USER_INTERFACE_DOMAIN_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --region $REGION --query 'Stacks[0].Outputs[?OutputKey==`UserInterfaceDomainName`].OutputValue' --output text)

# 상수 값 설정
export DOCUMENTS_BY_COMPOUND_KEY_INDEX_NAME="by_compound_key_idx"
export DOCUMENTS_BY_STATUS_INDEX="by_status_idx"
export LANGSMITH_TRACING="false"
export LANGSMITH_ENDPOINT="https://api.smith.langchain.com"
export LANGSMITH_PROJECT="ax-on-mastery"


# envsubst를 사용하여 .env 파일 생성
envsubst < "${input_file}" > "${output_file}"

echo "Environment variables have been set and ${output_file} file has been created."
