#!/bin/bash

# VSCode Server 도메인 이름과 비밀번호를 가져오는 스크립트
# 사용법: ./get-vscode-server-domain-name.sh [--stack-name STACK_NAME] [--domain-name-key DOMAIN_NAME_KEY] [--password-ssm PASSWORD_SSM]

# 기본값 설정
STACK_NAME="VSCodeServerStack"
DOMAIN_NAME_KEY="VSCodeServerCloudFrontDomainName"
PASSWORD_SSM="/code-server/password"

# 파라미터 파싱
while [[ $# -gt 0 ]]; do
  case $1 in
    --stack-name)
      STACK_NAME="$2"
      shift 2
      ;;
    --domain-name-key)
      DOMAIN_NAME_KEY="$2"
      shift 2
      ;;
    --password-ssm)
      PASSWORD_SSM="$2"
      shift 2
      ;;
    -h|--help)
      echo "사용법: $0 [--stack-name STACK_NAME] [--domain-name-key DOMAIN_NAME_KEY] [--password-ssm PASSWORD_SSM]"
      echo ""
      echo "옵션:"
      echo "  --stack-name       CloudFormation 스택 이름 (기본값: VSCodeServerStack)"
      echo "  --domain-name-key  출력 키 이름 (기본값: VSCodeServerCloudFrontDomainName)"
      echo "  --password-ssm     SSM Parameter Store 경로 (기본값: /code-server/password)"
      echo "  -h, --help         도움말 표시"
      exit 0
      ;;
    *)
      echo "알 수 없는 파라미터: $1"
      echo "도움말을 보려면 $0 --help를 실행하세요."
      exit 1
      ;;
  esac
done

# CloudFormation 스택에서 도메인 이름 조회
DOMAIN_NAME=$(aws cloudformation describe-stacks \
  --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='${DOMAIN_NAME_KEY}'].OutputValue" \
  --output text)

# SSM Parameter Store에서 비밀번호 조회
PASSWORD=$(aws ssm get-parameter \
  --name "${PASSWORD_SSM}" \
  --with-decryption \
  --query "Parameter.Value" \
  --output text)

# 결과 출력
echo "VSCode Server 정보:"
echo "===================="
echo "도메인 이름: ${DOMAIN_NAME}"
echo "비밀번호: ${PASSWORD}"
