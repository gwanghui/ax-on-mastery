#!/bin/bash

set -e  # 에러 발생 시 스크립트 중단

# 색상 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}=== SageMaker Custom Models Sync Script ===${NC}\n"

# 매개변수 파싱
TARGET_BUCKET_PARAM=""
while [[ $# -gt 0 ]]; do
    case $1 in
        --target-bucket)
            TARGET_BUCKET_PARAM="$2"
            shift 2
            ;;
        *)
            echo -e "${RED}Unknown parameter: $1${NC}"
            echo "Usage: $0 [--target-bucket BUCKET_NAME]"
            exit 1
            ;;
    esac
done

# 1. PROJECT_NAME 설정
if [ -n "$PROJECT_NAME" ]; then
    PROJECT_NAME=$(echo "$PROJECT_NAME" | tr '[:upper:]' '[:lower:]')
    echo -e "${GREEN}✓${NC} Using PROJECT_NAME from environment: ${PROJECT_NAME}"
else
    PROJECT_NAME=$(basename "$PWD" | tr '[:upper:]' '[:lower:]')
    echo -e "${GREEN}✓${NC} Using current directory as PROJECT_NAME: ${PROJECT_NAME}"
fi

# 2. 현재 AWS 계정 ID 가져오기 및 S3 버킷 이름 생성
echo -e "\n${YELLOW}Getting current AWS account ID...${NC}"
CURRENT_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo -e "${GREEN}✓${NC} Current AWS Account ID: ${CURRENT_ACCOUNT_ID}"

REGION="ap-northeast-2"
REGION_SHORT="apne2"

# TARGET_BUCKET 설정: 매개변수로 주어지면 사용, 아니면 기본 생성
if [ -n "$TARGET_BUCKET_PARAM" ]; then
    TARGET_BUCKET="$TARGET_BUCKET_PARAM"
    echo -e "${GREEN}✓${NC} Using TARGET_BUCKET from parameter: ${TARGET_BUCKET}"
else
    TARGET_BUCKET="${PROJECT_NAME}-sm-models-${CURRENT_ACCOUNT_ID}-${REGION_SHORT}"
    echo -e "${GREEN}✓${NC} Using default TARGET_BUCKET: ${TARGET_BUCKET}"
fi

# 버킷 존재 확인 및 생성
echo -e "\n${YELLOW}Checking if S3 bucket exists...${NC}"
if aws s3 ls "s3://${TARGET_BUCKET}" 2>&1 | grep -q 'NoSuchBucket'; then
    echo -e "${YELLOW}Creating S3 bucket: ${TARGET_BUCKET}${NC}"
    aws s3api create-bucket \
        --bucket "${TARGET_BUCKET}" \
        --region "${REGION}" \
        --create-bucket-configuration LocationConstraint="${REGION}"
    echo -e "${GREEN}✓${NC} S3 bucket created successfully"
else
    echo -e "${GREEN}✓${NC} S3 bucket already exists"
fi

# 3. Assume Role을 사용하여 외부 계정의 임시 자격 증명 가져오기
# (2026-01-30) Snet 소유 계정으로 변경 (강사 계정 1)
echo -e "\n${YELLOW}Assuming role in source AWS account...${NC}"
SOURCE_ACCOUNT_ID="617917598706"
SOURCE_ROLE_NAME="AWSProServeGenAIArtifactDownloadRole"
EXTERNAL_ID="AWSProServeGenAIArtifact1234"
SOURCE_ROLE_ARN="arn:aws:iam::${SOURCE_ACCOUNT_ID}:role/${SOURCE_ROLE_NAME}"

ASSUMED_ROLE=$(aws sts assume-role \
    --role-arn "${SOURCE_ROLE_ARN}" \
    --role-session-name "sagemaker-model-sync-session" \
    --external-id "${EXTERNAL_ID}" \
    --duration-seconds 3600 \
    --output json)

# 임시 자격 증명 추출
export AWS_ACCESS_KEY_ID_SOURCE=$(echo "${ASSUMED_ROLE}" | jq -r '.Credentials.AccessKeyId')
export AWS_SECRET_ACCESS_KEY_SOURCE=$(echo "${ASSUMED_ROLE}" | jq -r '.Credentials.SecretAccessKey')
export AWS_SESSION_TOKEN_SOURCE=$(echo "${ASSUMED_ROLE}" | jq -r '.Credentials.SessionToken')

echo -e "${GREEN}✓${NC} Successfully assumed role: ${SOURCE_ROLE_ARN}"

# 4. 소스 S3 버킷에서 로컬로 다운로드
# SOURCE_BUCKET="huggingface-models-distro"
# (2026-01-30) Snet 소유 버킷으로 변경
SOURCE_BUCKET="ax-on-mastery-sm-custom-model-ap-northeast-2-snet"
LOCAL_DIR=".sagemaker-custom-models"

echo -e "\n${YELLOW}Downloading models from s3://${SOURCE_BUCKET}/ to ${LOCAL_DIR}/${NC}"

# 로컬 디렉토리 생성
mkdir -p "${LOCAL_DIR}"

# 소스 계정의 자격 증명을 사용하여 다운로드
AWS_ACCESS_KEY_ID="${AWS_ACCESS_KEY_ID_SOURCE}" \
AWS_SECRET_ACCESS_KEY="${AWS_SECRET_ACCESS_KEY_SOURCE}" \
AWS_SESSION_TOKEN="${AWS_SESSION_TOKEN_SOURCE}" \
aws s3 sync "s3://${SOURCE_BUCKET}/" "${LOCAL_DIR}/" --region ap-northeast-2

echo -e "${GREEN}✓${NC} Download completed"

# 임시 자격 증명 정리
unset AWS_ACCESS_KEY_ID_SOURCE
unset AWS_SECRET_ACCESS_KEY_SOURCE
unset AWS_SESSION_TOKEN_SOURCE

# 5. 로컬에서 현재 계정의 S3 버킷으로 업로드
echo -e "\n${YELLOW}Uploading models from ${LOCAL_DIR}/ to s3://${TARGET_BUCKET}/${NC}"

aws s3 sync "${LOCAL_DIR}/" "s3://${TARGET_BUCKET}/" --region "${REGION}"

echo -e "${GREEN}✓${NC} Upload completed"

# 완료 메시지
echo -e "\n${GREEN}=== Sync completed successfully! ===${NC}"
echo -e "Source: s3://${SOURCE_BUCKET}/ (Account: ${SOURCE_ACCOUNT_ID})"
echo -e "Target: s3://${TARGET_BUCKET}/ (Account: ${CURRENT_ACCOUNT_ID})"
echo -e "Local cache: ${LOCAL_DIR}/"
echo -e "\n${YELLOW}Note: Local cache directory '${LOCAL_DIR}/' has been preserved.${NC}"
echo -e "${YELLOW}You can safely delete it to free up disk space.${NC}"

# Delete local directory if needed
#rm -rf "${LOCAL_DIR}"
