#!/bin/bash

# Grafana 대시보드의 Data Source UID를 실제 환경에 맞게 치환하여 배포용 파일을 생성합니다.
#
# 호출 예시:
# ./scripts/prepare-grafana-dashboards.sh --amp-datasource-uid "abc123" --athena-datasource-uid "def456"

# 색상 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 소스 및 대상 디렉토리
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SOURCE_DIR="$PROJECT_ROOT/lib/observability/claude-code-telemetry/grafana/dashboards"
TARGET_DIR="$PROJECT_ROOT/lib/observability/claude-code-telemetry/grafana/dashboards-to-deploy"

# 매개변수 기본값
AMP_DATASOURCE_UID=""
ATHENA_DATASOURCE_UID=""

# 도움말 함수
show_help() {
    echo "사용법: $0 [옵션]"
    echo ""
    echo "Grafana 대시보드 JSON 파일의 Data Source UID를 실제 환경 값으로 치환합니다."
    echo ""
    echo "옵션:"
    echo "  --amp-datasource-uid UID       Amazon Managed Prometheus Data Source UID (필수)"
    echo "  --athena-datasource-uid UID    Amazon Athena Data Source UID (필수)"
    echo "  --help                         도움말 표시"
    echo ""
    echo "사용 예시:"
    echo "  $0 --amp-datasource-uid \"abc123def\" --athena-datasource-uid \"xyz789ghi\""
}

# 명령행 인수 파싱
while [[ $# -gt 0 ]]; do
    case $1 in
        --amp-datasource-uid)
            AMP_DATASOURCE_UID="$2"
            shift 2
            ;;
        --athena-datasource-uid)
            ATHENA_DATASOURCE_UID="$2"
            shift 2
            ;;
        --help)
            show_help
            exit 0
            ;;
        *)
            echo -e "${RED}❌ 오류: 알 수 없는 옵션입니다: $1${NC}"
            show_help
            exit 1
            ;;
    esac
done

# 필수 매개변수 확인
if [[ -z "$AMP_DATASOURCE_UID" || -z "$ATHENA_DATASOURCE_UID" ]]; then
    echo -e "${RED}❌ 오류: --amp-datasource-uid 와 --athena-datasource-uid 모두 필수입니다.${NC}"
    echo ""
    echo -e "  --amp-datasource-uid:    ${AMP_DATASOURCE_UID:-${RED}(미설정)${NC}}"
    echo -e "  --athena-datasource-uid: ${ATHENA_DATASOURCE_UID:-${RED}(미설정)${NC}}"
    echo ""
    show_help
    exit 1
fi

echo -e "${GREEN}✅ 매개변수 검증 완료${NC}"
echo -e "${BLUE}📕 다음 설정을 사용합니다:${NC}"
echo -e "  - AMP Data Source UID:    ${AMP_DATASOURCE_UID}"
echo -e "  - Athena Data Source UID: ${ATHENA_DATASOURCE_UID}"
echo -e "  - 소스 디렉토리:          ${SOURCE_DIR}"
echo -e "  - 대상 디렉토리:          ${TARGET_DIR}"
echo ""

# 소스 디렉토리 존재 확인
if [ ! -d "$SOURCE_DIR" ]; then
    echo -e "${RED}❌ 오류: 소스 디렉토리가 존재하지 않습니다: ${SOURCE_DIR}${NC}"
    exit 1
fi

# 대상 디렉토리 생성 (기존 파일 정리)
if [ -d "$TARGET_DIR" ]; then
    rm -rf "$TARGET_DIR"
fi
mkdir -p "$TARGET_DIR"

# JSON 파일 처리
FILE_COUNT=0
for src_file in "$SOURCE_DIR"/*.json; do
    [ -f "$src_file" ] || continue

    filename=$(basename "$src_file")
    target_file="$TARGET_DIR/$filename"

    # "uid": "amp" → "uid": "<AMP_DATASOURCE_UID>"
    # "uid": "athena" → "uid": "<ATHENA_DATASOURCE_UID>"
    sed \
        -e "s/\"uid\": \"amp\"/\"uid\": \"${AMP_DATASOURCE_UID}\"/g" \
        -e "s/\"uid\": \"athena\"/\"uid\": \"${ATHENA_DATASOURCE_UID}\"/g" \
        "$src_file" > "$target_file"

    echo -e "  ${GREEN}✔${NC} ${filename}"
    FILE_COUNT=$((FILE_COUNT + 1))
done

if [ "$FILE_COUNT" -eq 0 ]; then
    echo -e "${YELLOW}⚠️  ${SOURCE_DIR} 에서 JSON 파일을 찾을 수 없습니다${NC}"
    exit 0
fi

echo ""
echo -e "${GREEN}✅ 완료! ${FILE_COUNT}개의 대시보드 파일이 생성되었습니다:${NC}"
echo -e "   ${TARGET_DIR}"
