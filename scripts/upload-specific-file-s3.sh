#!/bin/bash

# 첫번째 인수로 파일 경로를 받음
FILE_PATH="$1"

# 파일이 존재하는지 검사
if [ ! -f "$FILE_PATH" ]; then
  echo "지정한 파일이 존재하지 않습니다: $FILE_PATH"
  exit 1
fi

# 파일 경로를 S3 객체명으로 사용할 수 있도록 정규화
S3_OBJECT_NAME=$(basename "$FILE_PATH")

# AWS S3 버킷 이름을 가져오기
export UPLOAD_BUCKET_NAME=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack --region ap-northeast-2 --query 'Stacks[0].Outputs[?OutputKey==`DataImportUploadBucketName`].OutputValue' --output text) && echo "S3 버킷 이름: $UPLOAD_BUCKET_NAME"

aws s3 cp "$FILE_PATH" s3://$UPLOAD_BUCKET_NAME/$S3_OBJECT_NAME

# Signed URL 생성
SIGNED_URL=$(aws s3 presign s3://$UPLOAD_BUCKET_NAME/$S3_OBJECT_NAME --expires-in 172800)

# 다운로드 링크 출력
#echo "프로젝트 파일이 다음에 업로드되었으며 AWS 콘솔에 로그인한 후 S3 서비스로 이동하여 빠르게 다운로드 가능합니다: https://$UPLOAD_BUCKET_NAME.s3.amazonaws.com/ax-on-mastery.zip"
echo "프로젝트 파일이 원격 스토리지에 업로드되었으며 다음 경로에서 다운로드 가능합니다: $SIGNED_URL"
