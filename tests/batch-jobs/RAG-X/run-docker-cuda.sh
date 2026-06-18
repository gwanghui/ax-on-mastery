#!/bin/bash

# 기본 도움말
docker run --rm ragx-example-cuda

# 파일 처리 (기본 설정)
docker run --rm --gpus all \
  -v $(pwd)/sample-files:/app/sample-files \
  -v $(pwd)/output:/app/output \
  -v $(pwd)/rag_storage:/app/rag_storage \
  ragx-example-cuda /app/sample-files/won-corporate.pdf

# 많은 페이지를 가진 큰 문서
docker run --rm --gpus all \
  -v $(pwd)/sample-files:/app/sample-files \
  -v $(pwd)/output:/app/output \
  -v $(pwd)/rag_storage:/app/rag_storage \
  ragx-example-cuda /app/sample-files/wooricard-quarterly-report-2024-11-14.pdf \
  --parse_method ocr \
  --device cuda


# 일부 페이지 지정
docker run --rm --gpus all \
  -v $(pwd)/sample-files:/app/sample-files \
  -v $(pwd)/output:/app/output \
  -v $(pwd)/rag_storage:/app/rag_storage \
  ragx-example-cuda /app/sample-files/wooricard-quarterly-report-2024-11-14.pdf \
  --parse_method ocr \
  --start_page 0 \
  --end_page 10 \
  --device cuda

