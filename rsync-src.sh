#!/bin/bash

#1. src 디렉토리의 내용을 첫번째 매개변수로 지정된 디렉토리의 이름으로 복사함

# 실행 예시
#$ ./rsync-src.sh lib "/src" "/src.ref"

if [ "$#" -lt 1 ]; then
    echo "Usage: $0 <target_src_dir>"
    echo "Example: $0 src.day2"
    exit 1
fi

rsync -av --exclude '**/node_modules' src/ "$1"
