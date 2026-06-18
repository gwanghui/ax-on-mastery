#!/bin/bash

# 백엔드 설정을 로컬 프론트엔드 소스 경로로 다운로드
cd /home/ubuntu/ax-on-mastery
./scripts/download-frontend-config.sh

# 프론트엔드 소스 경로로 이동하고 빌드
cd src/frontend/react-app/
npm install && npm run build

# 프론트엔드를 실행하고 표시되는 로컬호스트 링크 접속
npm run dev
