#!/bin/bash

# Sentence Transformers 모델 다운로드 및 S3 업로드
huggingface-cli download "sentence-transformers/all-MiniLM-L6-v2" --local-dir ./all-MiniLM-L6-v2
aws s3 cp ./all-MiniLM-L6-v2 s3://ax-on-mastery-sm-custom-model-ap-northeast-2/all-MiniLM-L6-v2/ --recursive

# MS MARCO 모델 다운로드 및 S3 업로드
huggingface-cli download "cross-encoder/ms-marco-MiniLM-L12-v2" --local-dir ./ms-marco-MiniLM-L12-v2
aws s3 cp ./ms-marco-MiniLM-L12-v2 s3://ax-on-mastery-sm-custom-model-ap-northeast-2/ms-marco-MiniLM-L12-v2/ --recursive

# Dongjin-kr/ko-reranker 모델 다운로드 및 S3 업로드
huggingface-cli download "Dongjin-kr/ko-reranker" --local-dir ./ko-reranker
aws s3 cp ./ko-reranker s3://ax-on-mastery-sm-custom-model-ap-northeast-2/ko-reranker/ --recursive

# Stable Diffusion stable-diffusion-xl-base-1.0 모델 다운로드 (LoRA 파인튜닝용 - PyTorch 파일만)
# 필요한 파일만 명시적으로 다운로드: UNet, Text Encoders, VAE, Tokenizers, Scheduler, Config
# 약 13GB만 다운로드 (전체 72GB 대신)
# Python 스크립트 사용 (hf download의 --include 다중 패턴 제한 회피)
cd /home/ubuntu/ax-on-mastery/.sagemaker-custom-models
python3 /home/ubuntu/ax-on-mastery/scripts/download-sdxl-minimal.py

aws s3 cp ./stable-diffusion-xl-base-1.0 s3://ax-on-mastery-sm-custom-model-us-west-2-snet/stable-diffusion-xl-base-1.0/ --recursive