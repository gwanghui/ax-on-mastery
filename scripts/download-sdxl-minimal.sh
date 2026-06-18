#!/bin/bash

# Stable Diffusion XL Base 1.0 모델 다운로드 (PyTorch LoRA 파인튜닝용 최소 파일)
# 약 13GB만 다운로드 (전체 72GB → 13GB)

MODEL_DIR="${1:-/home/ubuntu/ax-on-mastery/.sagemaker-custom-models/stable-diffusion-xl-base-1.0}"
S3_BUCKET="${2:-ax-on-mastery-sagemaker-custom-model-us-west-2}"

echo "Downloading SDXL model (minimal for PyTorch LoRA fine-tuning)..."
echo "Target directory: $MODEL_DIR"
echo "This will download approximately 13GB (excluding ONNX, OpenVINO, Flax, FP16 variants)"
echo ""

# 기존 디렉토리 삭제 (선택적)
if [ -d "$MODEL_DIR" ]; then
  echo "Directory already exists. Delete it? (y/n)"
  read -r response
  if [[ "$response" =~ ^[Yy]$ ]]; then
    echo "Deleting existing directory..."
    rm -rf "$MODEL_DIR"
  fi
fi

# 필요한 파일만 다운로드 (Python 스크립트 사용)
python3 /home/ubuntu/ax-on-mastery/scripts/download-sdxl-minimal.py "$MODEL_DIR"

echo ""
echo "Download complete!"
echo "Directory size:"
du -sh "$MODEL_DIR"

echo ""
echo "Files structure:"
ls -lh "$MODEL_DIR"

# S3 업로드 (선택적)
echo ""
echo "Upload to S3? (y/n)"
read -r upload_response
if [[ "$upload_response" =~ ^[Yy]$ ]]; then
  echo "Uploading to S3: s3://$S3_BUCKET/stable-diffusion-xl-base-1.0/"
  aws s3 cp "$MODEL_DIR" "s3://$S3_BUCKET/stable-diffusion-xl-base-1.0/" --recursive
  echo "Upload complete!"
fi
