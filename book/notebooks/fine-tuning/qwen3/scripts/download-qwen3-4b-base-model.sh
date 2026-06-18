#!/bin/bash
# Qwen3-4B 베이스 모델을 소스 계정 Role을 Assume하여 S3에서 로컬로 다운로드

set -e

SOURCE_ACCOUNT_ID="617917598706"
SOURCE_ROLE_NAME="AWSProServeGenAIArtifactDownloadRole"
EXTERNAL_ID="AWSProServeGenAIArtifact1234"
SOURCE_ROLE_ARN="arn:aws:iam::${SOURCE_ACCOUNT_ID}:role/${SOURCE_ROLE_NAME}"

MODEL_S3_URI="s3://ax-on-mastery-sm-custom-model-ap-northeast-2-snet/qwen3-4b-instruct-2507/"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL_LOCAL_DIR="${1:-${SCRIPT_DIR}/../models/qwen3-4b-instruct-2507}"

mkdir -p "${MODEL_LOCAL_DIR}"

echo "🔐 Role Assume 중: ${SOURCE_ROLE_ARN}"
ASSUMED_ROLE=$(aws sts assume-role \
    --role-arn "${SOURCE_ROLE_ARN}" \
    --role-session-name "notebook-model-download" \
    --external-id "${EXTERNAL_ID}" \
    --duration-seconds 3600 \
    --output json)

export AWS_ACCESS_KEY_ID=$(echo "${ASSUMED_ROLE}"     | python3 -c "import sys,json; print(json.load(sys.stdin)['Credentials']['AccessKeyId'])")
export AWS_SECRET_ACCESS_KEY=$(echo "${ASSUMED_ROLE}" | python3 -c "import sys,json; print(json.load(sys.stdin)['Credentials']['SecretAccessKey'])")
export AWS_SESSION_TOKEN=$(echo "${ASSUMED_ROLE}"     | python3 -c "import sys,json; print(json.load(sys.stdin)['Credentials']['SessionToken'])")
echo "✅ Role Assume 완료"

echo ""
echo "📥 다운로드 시작..."
echo "   S3 경로   : ${MODEL_S3_URI}"
echo "   로컬 경로  : ${MODEL_LOCAL_DIR}"
echo ""

aws s3 cp --recursive "${MODEL_S3_URI}" "${MODEL_LOCAL_DIR}" --region ap-northeast-2

unset AWS_ACCESS_KEY_ID
unset AWS_SECRET_ACCESS_KEY
unset AWS_SESSION_TOKEN

echo ""
echo "✅ 다운로드 완료"
ls -lh "${MODEL_LOCAL_DIR}"
