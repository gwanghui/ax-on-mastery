#!/bin/bash

# 포로젝트 루트로 이동
cd /home/ubuntu/ax-on-mastery

rm -rf ax-on-mastery.zip || true

# 현재 프로젝트 파일을 ZIP 파일로 압축
git ls-files | zip -@ ax-on-mastery.zip
ls -altr ax-on-mastery.zip

# 위 파일을 VS Code에서 마우스 오른쪽 버튼을 누르고 다운로드

# 혹은 다운로드 속도가 느릴 경우 아래와 같이 S3에 중간 업로드 한 후 브라우저를 통해 다운로드하면 빠르게 다운로드 할 수 있습니다.
# AWS S3 버킷 이름을 가져오기
export UPLOAD_BUCKET_NAME=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack --region ap-northeast-2 --query 'Stacks[0].Outputs[?OutputKey==`DataImportUploadBucketName`].OutputValue' --output text) && echo "S3 버킷 이름: $UPLOAD_BUCKET_NAME"

aws s3 cp ax-on-mastery.zip s3://$UPLOAD_BUCKET_NAME/ax-on-mastery.zip

# Signed URL 생성
SIGNED_URL=$(aws s3 presign s3://$UPLOAD_BUCKET_NAME/ax-on-mastery.zip --expires-in 172800)

# 다운로드 링크 출력
#echo "프로젝트 파일이 다음에 업로드되었으며 AWS 콘솔에 로그인한 후 S3 서비스로 이동하여 빠르게 다운로드 가능합니다: https://$UPLOAD_BUCKET_NAME.s3.amazonaws.com/ax-on-mastery.zip"
echo "프로젝트 파일이 원격 스토리지에 업로드되었으며 다음 경로에서 다운로드 가능합니다: $SIGNED_URL"

rm -rf ax-on-mastery.zip || true
