#!/bin/bash

# 1. direnv 설치 (시스템에 1회)
sudo apt install direnv

# 2. 쉘 설정 파일에 추가 (1회)
echo 'eval "$(direnv hook bash)"' >> ~/.bashrc
source ~/.bashrc

# 3. .envrc 파일 생성 (프로젝트당 1회)
echo 'export BIFROST_ENDPOINT="http://axonma-bifro-fbmtp1bei8re-1305134488.ap-northeast-2.elb.amazonaws.com"' > .envrc

# 4. 허용 (프로젝트당 1회)
direnv allow
