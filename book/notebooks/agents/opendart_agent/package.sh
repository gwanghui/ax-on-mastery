#!/bin/bash
#
# Build deployment package for OpenDART Agent (Source-Only)
#
# This script creates a source-only ZIP file for deployment to CAESAR.
# CAESAR's CodeBuild will install dependencies with correct Linux ARM64 binaries.
#
# Usage:
#   cd test-agents/OpenDART
#   ./build_package.sh
#

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}================================================${NC}"
echo -e "${BLUE}OpenDART Agent - Source Package Builder${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""
echo -e "${YELLOW}NOTE: This creates a source-only package.${NC}"
echo -e "${YELLOW}CAESAR's CodeBuild will install dependencies${NC}"
echo -e "${YELLOW}with correct Linux ARM64 binaries.${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUTPUT_ZIP="opendart_agent_${TIMESTAMP}.zip"

echo -e "${YELLOW}Step 1: Validating required files...${NC}"
echo ""

# Check required files
REQUIRED_FILES=(
    "agent.py"
    "opendart_workflow.py"
    "tools.py"
    "requirements.txt"
)

for file in "${REQUIRED_FILES[@]}"; do
    if [ ! -f "$file" ]; then
        echo -e "${RED}❌ Error: Required file not found: $file${NC}"
        exit 1
    fi
    echo -e "${GREEN}✓ Found: $file${NC}"
done

echo ""
echo -e "${YELLOW}Step 2: Creating temporary directory...${NC}"
echo ""

# Create temporary directory
TEMP_DIR=$(mktemp -d)
echo -e "${GREEN}✓ Created: $TEMP_DIR${NC}"

echo ""
echo -e "${YELLOW}Step 3: Copying source files...${NC}"
echo ""

# Copy source files only (no dependencies)
cp agent.py "$TEMP_DIR/"
cp opendart_workflow.py "$TEMP_DIR/"
cp tools.py "$TEMP_DIR/"
cp requirements.txt "$TEMP_DIR/"

# .env 파일 확인 — 없으면 .env.example에서 자동 생성
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo -e "${YELLOW}⚠ .env 파일이 없어 .env.example에서 자동 생성했습니다.${NC}"
    else
        echo -e "${RED}❌ .env 파일과 .env.example 모두 없습니다.${NC}"
        exit 1
    fi
fi

# .env를 패키지에 포함
cp .env "$TEMP_DIR/"

# OPENDART_API_KEY_SECRET이 비어있거나 placeholder면 루트 .env에서 자동 주입
CURRENT_SECRET=$(grep '^OPENDART_API_KEY_SECRET=' .env | cut -d'=' -f2- | tr -d '"' | tr -d "'")
if [ -z "$CURRENT_SECRET" ] || [[ "$CURRENT_SECRET" == *"여기에"* ]] || [[ "$CURRENT_SECRET" == *"입력"* ]]; then
    # 루트 .env에서 API_KEYS_SECRETS_ARN 찾기
    ROOT_ENV=""
    SEARCH_DIR="$SCRIPT_DIR"
    for i in 1 2 3 4 5; do
        SEARCH_DIR="$(dirname "$SEARCH_DIR")"
        if [ -f "$SEARCH_DIR/.env" ]; then
            ROOT_ENV="$SEARCH_DIR/.env"
            break
        fi
    done

    if [ -n "$ROOT_ENV" ]; then
        ROOT_SECRET=$(grep '^API_KEYS_SECRETS_ARN=' "$ROOT_ENV" | cut -d'=' -f2- | tr -d '"' | tr -d "'")
        if [ -n "$ROOT_SECRET" ]; then
            sed -i.bak "s|^OPENDART_API_KEY_SECRET=.*|OPENDART_API_KEY_SECRET=${ROOT_SECRET}|" "$TEMP_DIR/.env"
            sed -i.bak "s|^OPENDART_API_KEY_SECRET=.*|OPENDART_API_KEY_SECRET=${ROOT_SECRET}|" .env
            rm -f "$TEMP_DIR/.env.bak" .env.bak
            echo -e "${GREEN}✓ .env (OPENDART_API_KEY_SECRET 자동 주입: 루트 .env → API_KEYS_SECRETS_ARN)${NC}"
        else
            echo -e "${YELLOW}⚠ 루트 .env에 API_KEYS_SECRETS_ARN이 없습니다. setenv.sh를 먼저 실행하세요.${NC}"
        fi
    else
        echo -e "${YELLOW}⚠ 루트 .env를 찾을 수 없습니다. OPENDART_API_KEY_SECRET을 수동으로 입력하세요.${NC}"
    fi
else
    echo -e "${GREEN}✓ .env (OPENDART_API_KEY_SECRET 설정됨)${NC}"
fi

echo -e "${GREEN}✓ agent.py${NC}"
echo -e "${GREEN}✓ opendart_workflow.py${NC}"
echo -e "${GREEN}✓ tools.py${NC}"
echo -e "${GREEN}✓ requirements.txt${NC}"

echo ""
echo -e "${YELLOW}Step 4: Creating ZIP package...${NC}"
echo ""

# Create ZIP file
cd "$TEMP_DIR"
zip -r "$SCRIPT_DIR/$OUTPUT_ZIP" . > /dev/null 2>&1

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ ZIP package created successfully${NC}"
else
    echo -e "${RED}❌ Failed to create ZIP package${NC}"
    exit 1
fi

# Cleanup
cd "$SCRIPT_DIR"
rm -rf "$TEMP_DIR"

# Get package size
PACKAGE_SIZE=$(du -h "${OUTPUT_ZIP}" | cut -f1)

echo ""
echo -e "${YELLOW}Step 5: Verifying package contents...${NC}"
echo ""

# Verify all required files are included
for file in "${REQUIRED_FILES[@]}"; do
    if unzip -l "${OUTPUT_ZIP}" | grep -q "$file"; then
        echo -e "${GREEN}✓ $file included${NC}"
    else
        echo -e "${RED}❌ Error: $file not found in package${NC}"
        exit 1
    fi
done

echo ""
echo -e "${BLUE}================================================${NC}"
echo -e "${GREEN}✅ Source package ready!${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""
echo "📦 Package: ${OUTPUT_ZIP}"
echo "📊 Size: ${PACKAGE_SIZE}"
echo ""
echo -e "${YELLOW}Package contents:${NC}"
echo ""
unzip -l "${OUTPUT_ZIP}"
echo ""
echo -e "${BLUE}================================================${NC}"
echo -e "${YELLOW}DEPLOYMENT INSTRUCTIONS:${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""

# .env에서 Agent Name 읽기
AGENT_NAME=""
if [ -f ".env" ]; then
    AGENT_NAME=$(grep '^OPENDART_AGENT_NAME=' .env | cut -d'=' -f2- | tr -d '"' | tr -d "'")
fi
if [ -z "$AGENT_NAME" ]; then
    AGENT_NAME="opendart_agent"
fi

echo -e "${GREEN}📌 Agent Name: ${AGENT_NAME}${NC}"
echo ""
echo "   AX-ON-MASTERY에 배포할 때 이 이름을 사용하세요."
echo "   (변경하려면 .env의 OPENDART_AGENT_NAME을 수정)"
echo ""
echo "1. AX-ON-MASTERY > Admin > Agents > Deploy New Agent"
echo "2. ZIP 파일 업로드: ${OUTPUT_ZIP}"
echo "3. Agent Name: ${AGENT_NAME}"
echo "4. Deploy 클릭"
echo ""
echo "5. 배포 완료 후 IAM 권한 추가:"
echo "   bash add_permissions.sh"
echo ""
echo -e "${BLUE}================================================${NC}"
echo -e "${YELLOW}AGENT DESCRIPTION (배포 시 복사하세요):${NC}"
echo -e "${BLUE}================================================${NC}"
echo ""
echo "Retrieve corporate financial data from OpenDART (Korean financial disclosure system). Provides financial statements, quarterly reports, annual reports, and business performance data for Korean companies. Accesses official regulatory filings and disclosures. Use for queries about company financials, earnings, revenue, assets, and regulatory disclosures for Korean corporations."
echo ""
echo -e "${BLUE}================================================${NC}"
