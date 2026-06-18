#!/bin/bash
# 소스 계정 Role을 Assume하여 S3에서 HuggingFace datasets 디렉토리를 로컬로 다운로드

set -e

# ── 사용법 출력 ───────────────────────────────────────────────────────────────
usage() {
    echo "사용법: $0 <dataset-name> [local-dir]"
    echo ""
    echo "  dataset-name  S3에 저장된 데이터셋 디렉토리 이름"
    echo "                (s3://…/datasets/<dataset-name>/)"
    echo "  local-dir     로컬 저장 경로 (기본값: <현재경로>/fine-tuning/qwen3/<dataset-name>)"
    echo ""
    echo "사용 예:"
    echo "  $0 medical-o1-reasoning-SFT-Ko"
    echo "  $0 medical-o1-reasoning-SFT-Ko /tmp/my-dataset"
    exit 1
}

if [ $# -lt 1 ]; then
    usage
fi

# ── 파라미터 ──────────────────────────────────────────────────────────────────
DATASET_NAME="$1"
LOCAL_DIR="${2:-$(pwd)/fine-tuning/qwen3/datasets/${DATASET_NAME}}"

SOURCE_ACCOUNT_ID="617917598706"
SOURCE_ROLE_NAME="AWSProServeGenAIArtifactDownloadRole"
EXTERNAL_ID="AWSProServeGenAIArtifact1234"
SOURCE_ROLE_ARN="arn:aws:iam::${SOURCE_ACCOUNT_ID}:role/${SOURCE_ROLE_NAME}"

S3_BASE="s3://ax-on-mastery-sm-custom-model-ap-northeast-2-snet/datasets"
DATASET_S3_URI="${S3_BASE}/${DATASET_NAME}"

mkdir -p "${LOCAL_DIR}"

echo "🔐 Role Assume 중: ${SOURCE_ROLE_ARN}"
ASSUMED_ROLE=$(aws sts assume-role \
    --role-arn "${SOURCE_ROLE_ARN}" \
    --role-session-name "notebook-dataset-download" \
    --external-id "${EXTERNAL_ID}" \
    --duration-seconds 3600 \
    --output json)

export AWS_ACCESS_KEY_ID=$(echo "${ASSUMED_ROLE}"     | python3 -c "import sys,json; print(json.load(sys.stdin)['Credentials']['AccessKeyId'])")
export AWS_SECRET_ACCESS_KEY=$(echo "${ASSUMED_ROLE}" | python3 -c "import sys,json; print(json.load(sys.stdin)['Credentials']['SecretAccessKey'])")
export AWS_SESSION_TOKEN=$(echo "${ASSUMED_ROLE}"     | python3 -c "import sys,json; print(json.load(sys.stdin)['Credentials']['SessionToken'])")
echo "✅ Role Assume 완료"

echo ""
echo "📥 다운로드 시작..."
echo "   데이터셋  : ${DATASET_NAME}"
echo "   S3 경로   : ${DATASET_S3_URI}"
echo "   로컬 경로  : ${LOCAL_DIR}"
echo ""

aws s3 cp --recursive "${DATASET_S3_URI}" "${LOCAL_DIR}" --region ap-northeast-2

unset AWS_ACCESS_KEY_ID
unset AWS_SECRET_ACCESS_KEY
unset AWS_SESSION_TOKEN

echo ""
echo "✅ 다운로드 완료"
ls -lh "${LOCAL_DIR}"
