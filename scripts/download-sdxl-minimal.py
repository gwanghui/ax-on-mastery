#!/usr/bin/env python3
"""
Stable Diffusion XL Base 1.0 모델 다운로드 (PyTorch LoRA 파인튜닝용 최소 파일)
약 13GB만 다운로드 (전체 72GB 대신)
"""

import os
import sys
from huggingface_hub import snapshot_download

def main():
    model_id = "stabilityai/stable-diffusion-xl-base-1.0"
    local_dir = os.path.join(
        os.path.expanduser("~"),
        "ax-on-mastery/.sagemaker-custom-models/stable-diffusion-xl-base-1.0"
    )

    # 사용자가 디렉토리를 지정한 경우
    if len(sys.argv) > 1:
        local_dir = sys.argv[1]

    print(f"Downloading SDXL model (minimal for PyTorch LoRA fine-tuning)...")
    print(f"Model: {model_id}")
    print(f"Target directory: {local_dir}")
    print(f"This will download approximately 13GB\n")

    # 필요한 파일만 다운로드 (allow_patterns)
    allow_patterns = [
        # UNet (가장 중요 - LoRA로 파인튜닝할 모델)
        "unet/diffusion_pytorch_model.safetensors",
        "unet/config.json",

        # Text Encoders (CLIP)
        "text_encoder/model.safetensors",
        "text_encoder/config.json",
        "text_encoder_2/model.safetensors",
        "text_encoder_2/config.json",

        # VAE (일반적으로 동결, 선택적)
        "vae/diffusion_pytorch_model.safetensors",
        "vae/config.json",

        # Tokenizers
        "tokenizer/*",
        "tokenizer_2/*",

        # Scheduler
        "scheduler/*",

        # Config files
        "model_index.json",
        ".gitattributes",
    ]

    # 제외할 패턴 (불필요한 파일들)
    ignore_patterns = [
        "*.onnx*",
        "*openvino*",
        "*flax*",
        "*.fp16.*",
        "sd_xl_base_1.0*.safetensors",
        "sd_xl_offset_example-lora_1.0.safetensors",
        "vae_decoder/*",
        "vae_encoder/*",
        "vae_1_0/*",
        "*.png",
        "*.md",
        "LICENSE*",
        ".cache/*",
    ]

    try:
        print("Starting download...")
        snapshot_download(
            repo_id=model_id,
            local_dir=local_dir,
            allow_patterns=allow_patterns,
            ignore_patterns=ignore_patterns,
            local_dir_use_symlinks=False,  # 실제 파일 복사
        )

        print("\n✅ Download complete!")

        # 디렉토리 크기 확인
        import subprocess
        result = subprocess.run(
            ["du", "-sh", local_dir],
            capture_output=True,
            text=True
        )
        print(f"\nDirectory size: {result.stdout.strip()}")

        # 파일 구조 확인
        print(f"\nFiles downloaded:")
        result = subprocess.run(
            ["find", local_dir, "-type", "f", "-name", "*.safetensors"],
            capture_output=True,
            text=True
        )
        for line in result.stdout.strip().split('\n'):
            if line:
                # 파일 크기도 표시
                size_result = subprocess.run(
                    ["du", "-h", line],
                    capture_output=True,
                    text=True
                )
                print(f"  {size_result.stdout.strip()}")

    except Exception as e:
        print(f"\n❌ Error during download: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
