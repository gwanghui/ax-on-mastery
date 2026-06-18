#!/bin/bash

################################################################################
# caesar-chatbot.sh
#
# langchain-caesar / pycaesar 기반 대화형 챗봇 CLI 래퍼
#
# pycaesar + langchain-caesar 패키지를 사용하여 AX on Mastery 백엔드(AppSync
# GraphQL)와 통신합니다. appsync-chatbot.sh와 동일한 기능을 Python으로 구현합니다.
#
# pycaesar가 CloudFormation 조회, Cognito 인증, WebSocket 구독을 내부적으로
# 처리하므로 Shell에서는 의존성 확인 후 Python 스크립트를 실행합니다.
#
# 사용법:
#   ./scripts/caesar-chatbot.sh [SESSION_ID] [OPTIONS]
#
# 옵션:
#   --user-interface-url URL          프론트엔드 도메인 URL (aws-exports.json 자동 조회)
#   --prefix PREFIX                   CloudFormation 스택 접두사 (기본값: "")
#   --stack-name NAME                 CloudFormation 스택 이름 (기본값: AxOnMasteryStack)
#   --region REGION                   AWS 리전 (기본값: ap-northeast-2)
#   --aws-profile PROFILE             AWS 프로필 이름
#   --text TEXT                       첫 번째 메시지 텍스트
#   --model-name NAME                 모델 이름 (기본값: Claude Sonnet 4.5)
#   --provider PROVIDER               모델 제공자 (기본값: bedrock)
#   --workspace-id ID                 RAG 워크스페이스 ID (선택사항)
#   --max-tokens NUM                  최대 토큰 수 (기본값: 4096)
#   --temperature NUM                 Temperature (기본값: 0.7)
#   --top-p NUM                       Top-P (기본값: 0.9)
#   --timeout NUM                     응답 타임아웃 초 (기본값: 120)
#   --no-streaming                    스트리밍 비활성화
#   --retrieve-only                   시맨틱 검색만 수행 (--workspace-id 필수)
#   --username USER                   Cognito 사용자명
#   --password PASS                   Cognito 비밀번호
#   --graphql-endpoint URL            AppSync GraphQL 엔드포인트 (직접 지정)
#   --user-pool-id ID                 Cognito User Pool ID (직접 지정)
#   --client-id ID                    Cognito App Client ID (직접 지정)
#   --help                            도움말 표시
#
# 연결 설정 우선순위:
#   1. --user-interface-url / USER_INTERFACE_DOMAIN_NAME → aws-exports.json 자동 조회
#   2. --graphql-endpoint + --user-pool-id + --client-id → 직접 지정
#   3. CloudFormation 스택 조회 (기본)
#
# 환경 변수:
#   USER_INTERFACE_DOMAIN_NAME        프론트엔드 도메인 URL (aws-exports.json 자동 조회)
#   AWS_REGION                        AWS 리전 (기본값: ap-northeast-2)
#   STACK_NAME                        CloudFormation 스택 이름 (기본값: AxOnMasteryStack)
#   COGNITO_USERNAME                  Cognito 사용자명 (설정 시 입력 프롬프트 스킵)
#   COGNITO_PASSWORD                  Cognito 비밀번호 (설정 시 입력 프롬프트 스킵)
#
# 필수 도구:
#   python3, pip (pycaesar, langchain-caesar 패키지)
#
# 예시:
#   # 대화형 채팅
#   ./scripts/caesar-chatbot.sh
#
#   # 세션 ID와 초기 메시지
#   ./scripts/caesar-chatbot.sh my-session --text "안녕하세요"
#
#   # RAG 워크스페이스 지정
#   ./scripts/caesar-chatbot.sh --workspace-id ws-abc123
#
#   # 시맨틱 검색만 수행
#   ./scripts/caesar-chatbot.sh --workspace-id ws-abc123 --retrieve-only --text "AWS 보안"
#
#   # AWS 프로필 지정
#   ./scripts/caesar-chatbot.sh --aws-profile genai-general
################################################################################

set -e

# 색상 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# --help 옵션 처리 (Python에 전달하기 전에 여기서도 처리)
for arg in "$@"; do
    if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
        exec python3 "$SCRIPT_DIR/caesar-chatbot.py" --help
    fi
done

# Python3 확인
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: python3이 필요합니다. Python 3.10+ 을 설치해 주세요.${NC}"
    exit 1
fi

# pycaesar / langchain-caesar 패키지 확인
check_package() {
    local package="$1"
    local install_path="$2"
    if ! python3 -c "import $package" 2>/dev/null; then
        echo -e "${YELLOW}$package 패키지가 설치되지 않았습니다.${NC}"
        if [ -n "$install_path" ] && [ -d "$install_path" ]; then
            echo -e "${YELLOW}$install_path 에서 설치합니다...${NC}"
            pip install -e "$install_path" -q
            echo -e "${GREEN}$package 설치 완료${NC}"
        else
            echo -e "${RED}Error: $package 패키지를 찾을 수 없습니다.${NC}"
            echo -e "${RED}다음 명령으로 설치해 주세요:${NC}"
            echo -e "  cd $PROJECT_ROOT/packages/pycaesar && pip install -e ."
            echo -e "  cd $PROJECT_ROOT/packages/langchain-caesar && pip install -e '.[dev]'"
            exit 1
        fi
    fi
}

check_package "pycaesar" "$PROJECT_ROOT/packages/pycaesar"
check_package "langchain_caesar" "$PROJECT_ROOT/packages/langchain-caesar"

# Python 스크립트 실행 (모든 인수 전달)
exec python3 "$SCRIPT_DIR/caesar-chatbot.py" "$@"
