#!/bin/bash
#
# OpenDART Agent에 DynamoDB + Secrets Manager 권한 추가
#
# Agent가 AgentCore Runtime에서 실행될 때 사용하는 IAM Role에
# corporation DynamoDB 테이블 조회 + OpenDART API Key Secret 접근 권한을 부여합니다.
#
# Usage:
#   bash add_permissions.sh
#
# 필요한 환경:
#   - AWS CLI 설정 완료
#   - 프로젝트 루트의 .env 파일 (setenv.sh로 생성)
#   - opendart_agent/.env 파일 (OPENDART_API_KEY_SECRET, OPENDART_AGENT_NAME 포함)
#

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}================================================${NC}"
echo -e "${BLUE}OpenDART Agent - Add IAM Permissions${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
POLICY_NAME="OpenDARTAgentPolicy"

# ── 1. .env 파일 로드 ──
echo -e "${YELLOW}Step 1: 환경 변수 로드...${NC}"

LOCAL_ENV="$SCRIPT_DIR/.env"
if [ ! -f "$LOCAL_ENV" ]; then
    echo -e "${RED}❌ $SCRIPT_DIR/.env 파일이 없습니다.${NC}"
    echo "   cp .env.example .env 로 생성한 후 값을 입력하세요."
    exit 1
fi

# Agent name 읽기
AGENT_NAME=$(grep '^OPENDART_AGENT_NAME=' "$LOCAL_ENV" | cut -d'=' -f2- | tr -d '"' | tr -d "'")
if [ -z "$AGENT_NAME" ]; then
    AGENT_NAME="opendart_agent"
    echo -e "${YELLOW}  OPENDART_AGENT_NAME이 .env에 없습니다. 기본값 사용: ${AGENT_NAME}${NC}"
fi
echo -e "${GREEN}✓ Agent Name: ${AGENT_NAME}${NC}"

# Secret ARN 읽기 (opendart .env → 루트 .env fallback)
SECRET_ARN=$(grep '^OPENDART_API_KEY_SECRET=' "$LOCAL_ENV" | cut -d'=' -f2- | tr -d '"' | tr -d "'")
if [ -z "$SECRET_ARN" ]; then
    # 루트 .env에서 API_KEYS_SECRETS_ARN fallback
    SEARCH_DIR="$SCRIPT_DIR"
    for i in 1 2 3 4 5; do
        SEARCH_DIR="$(dirname "$SEARCH_DIR")"
        if [ -f "$SEARCH_DIR/.env" ]; then
            SECRET_ARN=$(grep '^API_KEYS_SECRETS_ARN=' "$SEARCH_DIR/.env" | cut -d'=' -f2- | tr -d '"' | tr -d "'")
            if [ -n "$SECRET_ARN" ]; then
                echo -e "${GREEN}✓ Secret ARN (루트 .env에서 자동 획득): ${SECRET_ARN}${NC}"
                break
            fi
        fi
    done
    if [ -z "$SECRET_ARN" ]; then
        echo -e "${RED}❌ OPENDART_API_KEY_SECRET 또는 API_KEYS_SECRETS_ARN을 찾을 수 없습니다.${NC}"
        echo "   opendart .env에 OPENDART_API_KEY_SECRET을 입력하거나, 루트에서 setenv.sh를 실행하세요."
        exit 1
    fi
else
    echo -e "${GREEN}✓ Secret ARN: ${SECRET_ARN}${NC}"
fi
SECRET_ARN_PATTERN="${SECRET_ARN}-*"

# ── 2. AWS Account ID 자동 획득 ──
echo ""
echo -e "${YELLOW}Step 2: AWS Account 정보 확인...${NC}"
ACCOUNT_ID=$(aws sts get-caller-identity --query 'Account' --output text 2>/dev/null)
if [ -z "$ACCOUNT_ID" ]; then
    echo -e "${RED}❌ AWS 자격 증명을 확인할 수 없습니다. aws configure를 실행하세요.${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Account ID: ${ACCOUNT_ID}${NC}"

# ── 3. AgentsTable에서 Agent ID 자동 조회 ──
echo ""
echo -e "${YELLOW}Step 3: Agent execution role 자동 조회...${NC}"

# AgentsTable 이름 자동 검색 (DynamoDB 테이블 중 AgentsTable 포함하는 것)
AGENTS_TABLE=$(aws dynamodb list-tables --region ap-northeast-2 --query 'TableNames[?contains(@,`AgentsTable`)]' --output text 2>/dev/null | head -1)
if [ -z "$AGENTS_TABLE" ]; then
    echo -e "${RED}❌ AgentsTable을 찾을 수 없습니다. AX-ON-MASTERY가 배포되어 있는지 확인하세요.${NC}"
    exit 1
fi
echo -e "${GREEN}✓ AgentsTable: ${AGENTS_TABLE}${NC}"

# agentName으로 agentId 조회
AGENT_ID=$(aws dynamodb scan \
    --table-name "$AGENTS_TABLE" \
    --region ap-northeast-2 \
    --filter-expression "agentName = :name" \
    --expression-attribute-values '{":name":{"S":"'"$AGENT_NAME"'"}}' \
    --projection-expression "agentId" \
    --query 'Items[0].agentId.S' \
    --output text 2>/dev/null)

if [ -z "$AGENT_ID" ] || [ "$AGENT_ID" = "None" ]; then
    echo -e "${RED}❌ Agent '${AGENT_NAME}'을 AgentsTable에서 찾을 수 없습니다.${NC}"
    echo ""
    echo "확인 사항:"
    echo "  1. Agent가 AX-ON-MASTERY에 배포되어 있는지 확인"
    echo "  2. .env의 OPENDART_AGENT_NAME이 배포된 Agent 이름과 일치하는지 확인"
    echo ""
    echo "현재 배포된 Agent 목록:"
    aws dynamodb scan \
        --table-name "$AGENTS_TABLE" \
        --region ap-northeast-2 \
        --projection-expression "agentName,agentId" \
        --query 'Items[].[agentName.S,agentId.S]' \
        --output table 2>/dev/null
    exit 1
fi
echo -e "${GREEN}✓ Agent ID: ${AGENT_ID}${NC}"

# Execution role name 구성
# AgentCore role 패턴: agent-{agentId}-execution (하이픈 사용)
ROLE_NAME="agent-${AGENT_ID}-execution"
echo -e "${GREEN}✓ Execution Role: ${ROLE_NAME}${NC}"

# ── 4. IAM Role 존재 확인 ──
echo ""
echo -e "${YELLOW}Step 4: IAM Role 확인...${NC}"
if aws iam get-role --role-name "$ROLE_NAME" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Role found: ${ROLE_NAME}${NC}"
else
    # agentId에 하이픈 대신 언더스코어가 사용된 경우 시도
    ROLE_NAME_ALT="agent-$(echo $AGENT_ID | tr '-' '_')-execution"
    if aws iam get-role --role-name "$ROLE_NAME_ALT" > /dev/null 2>&1; then
        ROLE_NAME="$ROLE_NAME_ALT"
        echo -e "${GREEN}✓ Role found: ${ROLE_NAME}${NC}"
    else
        echo -e "${RED}❌ Role not found: ${ROLE_NAME}${NC}"
        echo "Agent가 아직 배포 중이거나 배포에 실패했을 수 있습니다."
        echo ""
        echo "유사한 role 검색:"
        aws iam list-roles --query 'Roles[?contains(RoleName,`execution`)].RoleName' --output text 2>/dev/null | tr '\t' '\n' | grep -i "agent" | head -5
        exit 1
    fi
fi

# ── 5. DynamoDB 테이블 확인 ──
DYNAMODB_TABLE="corporation"
DYNAMODB_REGION="ap-northeast-2"
echo -e "${GREEN}✓ DynamoDB Table: ${DYNAMODB_TABLE} (${DYNAMODB_REGION})${NC}"

# ── 6. Policy 생성 및 적용 ──
echo ""
echo -e "${YELLOW}Step 5: Policy 생성 및 적용...${NC}"

POLICY_FILE="/tmp/opendart-agent-policy-$$.json"

cat > "$POLICY_FILE" << EOF
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "DynamoDBCorporationTableAccess",
            "Effect": "Allow",
            "Action": [
                "dynamodb:GetItem",
                "dynamodb:Query",
                "dynamodb:Scan"
            ],
            "Resource": [
                "arn:aws:dynamodb:${DYNAMODB_REGION}:${ACCOUNT_ID}:table/${DYNAMODB_TABLE}",
                "arn:aws:dynamodb:${DYNAMODB_REGION}:${ACCOUNT_ID}:table/${DYNAMODB_TABLE}/index/*"
            ]
        },
        {
            "Sid": "SecretsManagerOpenDARTAPIKey",
            "Effect": "Allow",
            "Action": [
                "secretsmanager:GetSecretValue"
            ],
            "Resource": [
                "${SECRET_ARN}",
                "${SECRET_ARN_PATTERN}"
            ]
        },
        {
            "Sid": "KMSDecryptForSecrets",
            "Effect": "Allow",
            "Action": [
                "kms:Decrypt",
                "kms:DescribeKey"
            ],
            "Resource": "arn:aws:kms:${DYNAMODB_REGION}:${ACCOUNT_ID}:key/*",
            "Condition": {
                "StringEquals": {
                    "kms:ViaService": [
                        "secretsmanager.${DYNAMODB_REGION}.amazonaws.com"
                    ]
                }
            }
        }
    ]
}
EOF

aws iam put-role-policy \
    --role-name "$ROLE_NAME" \
    --policy-name "$POLICY_NAME" \
    --policy-document "file://$POLICY_FILE"

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Policy 적용 완료${NC}"
else
    echo -e "${RED}❌ Policy 적용 실패${NC}"
    rm -f "$POLICY_FILE"
    exit 1
fi

rm -f "$POLICY_FILE"

# ── 7. 검증 ──
echo ""
echo -e "${YELLOW}Step 6: 검증...${NC}"
aws iam get-role-policy \
    --role-name "$ROLE_NAME" \
    --policy-name "$POLICY_NAME" \
    --query 'PolicyDocument.Statement[*].Sid' \
    --output text
echo ""

echo -e "${BLUE}================================================${NC}"
echo -e "${GREEN}✅ 권한 추가 완료!${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""
echo "Agent: ${AGENT_NAME} (${AGENT_ID})"
echo "Role:  ${ROLE_NAME}"
echo ""
echo "부여된 권한:"
echo "  ✓ DynamoDB corporation 테이블 조회 (${DYNAMODB_REGION})"
echo "  ✓ Secrets Manager OpenDART API Key 접근"
echo "  ✓ KMS 복호화 (Secrets Manager용)"
echo ""
echo "Playground에서 테스트:"
echo "  삼성전자의 2024년 재무제표를 조회해주세요"
echo ""
