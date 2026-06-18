#!/bin/bash

# 기본 도움말
docker run --rm ragx-example

# 파일 처리 (기본 설정)
docker run --rm \
  -v $(pwd)/sample-files:/app/sample-files \
  -v $(pwd)/output:/app/output \
  ragx-example /app/sample-files/won-corporate.pdf

# 모든 매개변수 지정
docker run --rm \
  -v $(pwd)/sample-files:/app/sample-files \
  -v $(pwd)/output:/app/output \
  ragx-example /app/sample-files/wooricard-quarterly-report-2024-11-14.pdf \
  --parse_method ocr \
  --start_page 0 \
  --end_page 10 \
  --device cuda

