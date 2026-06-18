#!/bin/bash
################################################################################
# OpenDART 에이전트 IAM 권한 추가 스크립트
#
# AgentCore가 자동 생성한 IAM 역할에 필요한 권한을 추가합니다:
# - Bedrock InvokeModel (Claude 모델)
# - DynamoDB Query (corporation 테이블)
# - Secrets Manager GetSecretValue (OpenDART API 키)
################################################################################

set -e

# 색상 정의
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# 변수
ROLE_ARN="arn:aws:iam::058384207838:role/AmazonBedrockAgentCoreSDKRuntime-us-west-2-61a66464ac"
ROLE_NAME="AmazonBedrockAgentCoreSDKRuntime-us-west-2-61a66464ac"
REGION="us-west-2"
ACCOUNT_ID="058384207838"

echo -e "${GREEN}=====================================================================${NC}"
echo -e "${GREEN}  OpenDART AgentCore IAM 권한 추가${NC}"
echo -e "${GREEN}=====================================================================${NC}"
echo ""
echo "IAM Role: $ROLE_NAME"
echo "Region: $REGION"
echo ""

# 1. Bedrock 권한
echo -e "${YELLOW}[1/3] Bedrock InvokeModel 권한 추가 중...${NC}"
cat > /tmp/bedrock-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": [
        "arn:aws:bedrock:us-west-2::foundation-model/us.anthropic.claude-sonnet-4-20250514-v1:0",
        "arn:aws:bedrock:us-west-2::foundation-model/anthropic.*"
      ]
    }
  ]
}
EOF

aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name BedrockInvokeModelPolicy \
  --policy-document file:///tmp/bedrock-policy.json \
  --region "$REGION"

echo -e "${GREEN}✓ Bedrock 권한 추가 완료${NC}"
echo ""

# 2. DynamoDB 권한
echo -e "${YELLOW}[2/3] DynamoDB Query 권한 추가 중...${NC}"
cat > /tmp/dynamodb-policy.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:Query",
        "dynamodb:GetItem"
      ],
      "Resource": [
        "arn:aws:dynamodb:ap-northeast-2:${ACCOUNT_ID}:table/corporation",
        "arn:aws:dynamodb:ap-northeast-2:${ACCOUNT_ID}:table/corporation/index/byCorpName"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "kms:*"
      ],
      "Resource": "*"
    }
  ]
}
EOF

aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name DynamoDBQueryPolicy \
  --policy-document file:///tmp/dynamodb-policy.json \
  --region "$REGION"

echo -e "${GREEN}✓ DynamoDB 권한 추가 완료${NC}"
echo ""

# 3. Secrets Manager 권한
echo -e "${YELLOW}[3/3] Secrets Manager GetSecretValue 권한 추가 중...${NC}"
cat > /tmp/secretsmanager-policy.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "secretsmanager:GetSecretValue",
      "Resource": "arn:aws:secretsmanager:ap-northeast-2:${ACCOUNT_ID}:secret:SharedApiKeysSecret9EA666ED-572OnP2nyPDs*"
    }
  ]
}
EOF

aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name SecretsManagerGetValuePolicy \
  --policy-document file:///tmp/secretsmanager-policy.json \
  --region "$REGION"

echo -e "${GREEN}✓ Secrets Manager 권한 추가 완료${NC}"
echo ""

# 정리
rm -f /tmp/bedrock-policy.json /tmp/dynamodb-policy.json /tmp/secretsmanager-policy.json

echo -e "${GREEN}=====================================================================${NC}"
echo -e "${GREEN}  모든 IAM 권한이 성공적으로 추가되었습니다!${NC}"
echo -e "${GREEN}=====================================================================${NC}"
echo ""
echo "추가된 정책:"
echo "  1. BedrockInvokeModelPolicy - Bedrock Claude 모델 호출"
echo "  2. DynamoDBQueryPolicy - DynamoDB corporation 테이블 조회"
echo "  3. SecretsManagerGetValuePolicy - OpenDART API 키 조회"
echo ""
echo "다음 명령으로 에이전트를 테스트하세요:"
echo "  agentcore invoke '{\"prompt\": \"우리은행의 2024년 재무 정보를 알려줘\", \"user_groups\": [\"admin\"]}'"
echo ""
