#!/bin/bash

# 기본값 설정
AWS_REGION="ap-northeast-2"
OWNER="snet"
BUCKET_NAME=""
ENABLE_PUBLIC=false

# 매개변수 처리
while [[ $# -gt 0 ]]; do
    case $1 in
        --bucket-name)
            BUCKET_NAME="$2"
            shift 2
            ;;
        --aws-region)
            AWS_REGION="$2"
            shift 2
            ;;
        --owner)
            OWNER="$2"
            shift 2
            ;;
        --enable-public)
            ENABLE_PUBLIC=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--bucket-name NAME] [--aws-region REGION] [--owner OWNER] [--enable-public]"
            exit 1
            ;;
    esac
done

# BUCKET_NAME이 지정되지 않은 경우 기본 패턴으로 생성
if [ -z "$BUCKET_NAME" ]; then
    BUCKET_NAME="ax-on-mastery-sm-custom-model-${AWS_REGION}-${OWNER}"
fi

# 버킷 생성
echo "Creating S3 bucket: ${BUCKET_NAME} in region: ${AWS_REGION}"
if aws s3api create-bucket \
    --bucket ${BUCKET_NAME} \
    --region ${AWS_REGION} \
    --create-bucket-configuration LocationConstraint=${AWS_REGION} 2>&1; then
    echo "Bucket created successfully!"
else
    EXIT_CODE=$?
    echo "Error: Failed to create bucket. Exit code: ${EXIT_CODE}"
    echo "Possible reasons:"
    echo "  - Bucket name already exists (globally unique)"
    echo "  - Insufficient permissions"
    echo "  - Invalid bucket name or region"
    exit ${EXIT_CODE}
fi

# 퍼블릭 액세스 설정 (--enable-public 옵션이 설정된 경우에만 실행)
if [ "$ENABLE_PUBLIC" = true ]; then
    echo "Enabling public access for bucket..."

    # 퍼블릭 액세스 차단 설정 비활성화
    if aws s3api put-public-access-block \
        --bucket ${BUCKET_NAME} \
        --public-access-block-configuration "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false" 2>&1; then
        echo "Public access block configuration updated successfully!"
    else
        EXIT_CODE=$?
        echo "Error: Failed to update public access block configuration. Exit code: ${EXIT_CODE}"
        echo "The bucket was created but public access settings failed."
        exit ${EXIT_CODE}
    fi

    # 버킷 정책 설정
    POLICY='{
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "PublicReadAndList",
                "Effect": "Allow",
                "Principal": "*",
                "Action": [
                    "s3:GetObject",
                    "s3:ListBucket"
                ],
                "Resource": [
                    "arn:aws:s3:::'${BUCKET_NAME}'",
                    "arn:aws:s3:::'${BUCKET_NAME}'/*"
                ]
            }
        ]
    }'

    if aws s3api put-bucket-policy --bucket ${BUCKET_NAME} --policy "$POLICY" 2>&1; then
        echo "Bucket policy applied successfully!"
        echo "Public access enabled for bucket!"
    else
        EXIT_CODE=$?
        echo "Error: Failed to apply bucket policy. Exit code: ${EXIT_CODE}"
        echo "The bucket was created but bucket policy configuration failed."
        exit ${EXIT_CODE}
    fi
else
    echo "Bucket created with default private settings."
fi

echo "Bucket created and configured successfully!"
