#!/bin/bash

# 현재 상태 표시
df -h

echo '디스크 정리 시작...'

echo 'Python 캐시 정리 중...'
rm -rf ~/.cache/aws/* 2>/dev/null || true
rm -rf ~/.cache/pip/* 2>/dev/null || true
rm -rf ~/.cache/huggingface/* 2>/dev/null || true
rm -rf ~/.cache/uv/* 2>/dev/null || true

echo 'Python 설치 패키지 정리 중...'
pip freeze > .requirements.txt
pip uninstall -r .requirements.txt -y
rm -rf .requirements.txt

echo 'VS Code 로그 정리 중...'
# VS Code 로그 정리 (7일 이상 된 것)
find ~/.vscode-server/data/logs -type f -mtime +7 -delete 2>/dev/null || true

echo '임시 파일 정리 중...'
# 임시 파일 정리
sudo rm -rf /tmp/* 2>/dev/null || true

echo 'Docker 정리 중...'
# Docker 정리
docker rmi -f $(docker images -q) 2>/dev/null || true
docker system prune -f 2>/dev/null || true
docker system prune --volumes -f || true

echo '패키지 캐시 정리 중...'
# apt 패키지 캐시 정리
sudo apt-get clean 2>/dev/null || true
# yum 패키지 캐시 정리
sudo yum clean all 2>/dev/null || true

echo '디스크 정리 완료!'

# df -h /projects

df -h
