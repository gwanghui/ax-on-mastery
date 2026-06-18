#!/bin/bash

# Stable Diffusion XL 모델에서 PyTorch LoRA 파인튜닝에 불필요한 파일 삭제
# 삭제 대상: ONNX, OpenVINO, Flax, FP16 variants, 통합 safetensors, VAE encoder/decoder, 문서/이미지

MODEL_DIR="${1:-/home/ubuntu/ax-on-mastery/.sagemaker-custom-models/stable-diffusion-xl-base-1.0}"

echo "Cleaning up SDXL model directory: $MODEL_DIR"
echo "This will delete approximately 59GB of unnecessary files for PyTorch LoRA fine-tuning."
echo ""

cd "$MODEL_DIR" || exit 1

echo "Step 1/3: Deleting ONNX, OpenVINO, Flax, FP16 variants, and documentation files..."
find . -type f \( \
  -name "*.onnx*" \
  -o -name "*openvino*" \
  -o -name "*flax*" \
  -o -name "*.fp16.*" \
  -o -name "sd_xl_base_1.0*.safetensors" \
  -o -name "sd_xl_offset_example-lora_1.0.safetensors" \
  -o -name "*.png" \
  -o -name "*.md" \
  -o -name "LICENSE*" \
\) -delete

echo "Step 2/3: Deleting VAE encoder/decoder directories (not needed for fine-tuning)..."
rm -rf vae_decoder vae_encoder vae_1_0

echo "Step 3/3: Deleting .cache directory..."
rm -rf .cache

echo ""
echo "Cleanup complete!"
echo "Calculating new directory size..."
du -sh "$MODEL_DIR"

echo ""
echo "Remaining files structure:"
ls -lh "$MODEL_DIR" | head -20
