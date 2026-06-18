#!/bin/bash
################################################################################
# OpenDART 에이전트 배포 스크립트
#
# 이 스크립트는 Amazon Bedrock AgentCore에 OpenDART 에이전트를 배포합니다.
#
# 사용법:
#   ./deploy.sh [옵션]
#
# 옵션:
#   --install-cli    AgentCore CLI를 먼저 설치합니다
#   --dev            로컬 개발 서버를 시작합니다
#   --test           배포 후 테스트를 실행합니다
#   --help           이 도움말을 표시합니다
#
# 예제:
#   ./deploy.sh                    # 배포만 수행
#   ./deploy.sh --install-cli      # CLI 설치 후 배포
#   ./deploy.sh --dev              # 로컬 개발 서버 시작
#   ./deploy.sh --test             # 배포 후 테스트
################################################################################

set -e  # 오류 발생 시 즉시 종료

# 색상 정의
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 함수: 정보 출력
info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

# 함수: 성공 출력
success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

# 함수: 경고 출력
warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

# 함수: 오류 출력
error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 함수: 헤더 출력
header() {
    echo ""
    echo "========================================================================"
    echo "  $1"
    echo "========================================================================"
    echo ""
}

# 함수: 도움말 표시
show_help() {
    cat << EOF
OpenDART 에이전트 배포 스크립트

사용법:
  ./deploy.sh [옵션]

옵션:
  --install-cli    AgentCore CLI를 먼저 설치합니다
  --dev            로컬 개발 서버를 시작합니다
  --test           배포 후 테스트를 실행합니다
  --help           이 도움말을 표시합니다

예제:
  ./deploy.sh                    # 배포만 수행
  ./deploy.sh --install-cli      # CLI 설치 후 배포
  ./deploy.sh --dev              # 로컬 개발 서버 시작
  ./deploy.sh --test             # 배포 후 테스트

EOF
}

# 함수: CLI 설치 확인
check_cli() {
    if ! command -v agentcore &> /dev/null; then
        warning "AgentCore CLI가 설치되어 있지 않습니다."
        return 1
    fi
    success "AgentCore CLI 확인 완료"
    return 0
}

# 함수: CLI 설치
install_cli() {
    header "AgentCore CLI 설치"
    info "bedrock-agentcore-starter-toolkit 설치 중..."
    pip install bedrock-agentcore-starter-toolkit
    success "AgentCore CLI 설치 완료"
}

# 함수: Python 버전 확인
check_python() {
    header "Python 버전 확인"
    PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
    info "Python 버전: $PYTHON_VERSION"

    # Python 3.10 이상 확인
    MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
    MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)

    if [ "$MAJOR" -lt 3 ] || ([ "$MAJOR" -eq 3 ] && [ "$MINOR" -lt 10 ]); then
        error "Python 3.10 이상이 필요합니다. 현재 버전: $PYTHON_VERSION"
        exit 1
    fi

    success "Python 버전 확인 완료"
}

# 함수: 의존성 설치
install_dependencies() {
    header "의존성 설치"
    info "requirements.txt에서 패키지 설치 중..."
    pip install -r requirements.txt
    success "의존성 설치 완료"
}

# 함수: AWS 자격 증명 확인
check_aws_credentials() {
    header "AWS 자격 증명 확인"
    if ! aws sts get-caller-identity &> /dev/null; then
        error "AWS 자격 증명을 찾을 수 없습니다."
        error "AWS CLI를 설정하거나 환경 변수를 설정해주세요."
        exit 1
    fi

    IDENTITY=$(aws sts get-caller-identity)
    ACCOUNT_ID=$(echo $IDENTITY | jq -r '.Account')
    USER_ARN=$(echo $IDENTITY | jq -r '.Arn')

    info "AWS 계정: $ACCOUNT_ID"
    info "사용자: $USER_ARN"
    success "AWS 자격 증명 확인 완료"
}

# 함수: 사전 요구사항 확인
check_prerequisites() {
    header "사전 요구사항 확인"

    # DynamoDB 테이블 확인
    info "DynamoDB 테이블 확인 중..."
    TABLE_NAME=${DYNAMODB_TABLE_NAME:-corporation}
    if aws dynamodb describe-table --table-name $TABLE_NAME --region ap-northeast-2 &> /dev/null; then
        success "DynamoDB 테이블 '$TABLE_NAME' 존재 확인"
    else
        warning "DynamoDB 테이블 '$TABLE_NAME'을 찾을 수 없습니다."
        warning "배포 후 에이전트가 정상 작동하지 않을 수 있습니다."
    fi

    # Secrets Manager 시크릿 확인
    info "Secrets Manager 시크릿 확인 중..."
    SECRET_NAME=${OPENDART_API_KEY_SECRET:-SharedApiKeysSecret9EA666ED-572OnP2nyPDs}
    if aws secretsmanager describe-secret --secret-id $SECRET_NAME --region ap-northeast-2 &> /dev/null; then
        success "Secrets Manager 시크릿 '$SECRET_NAME' 존재 확인"
    else
        warning "Secrets Manager 시크릿 '$SECRET_NAME'을 찾을 수 없습니다."
        warning "배포 후 에이전트가 정상 작동하지 않을 수 있습니다."
    fi

    # Bedrock 모델 액세스 확인
    info "Bedrock 모델 액세스 확인 중..."
    MODEL_ID=${BEDROCK_MODEL_ID:-us.anthropic.claude-sonnet-4-20250514-v1:0}
    # 실제 확인은 복잡하므로 경고만 표시
    warning "Bedrock 모델 '$MODEL_ID' 액세스를 수동으로 확인해주세요."
    warning "https://console.aws.amazon.com/bedrock/ 에서 Anthropic 모델 Usecase 동의를 완료하세요."
}

# 함수: 로컬 개발 서버 시작
start_dev_server() {
    header "로컬 개발 서버 시작"
    info "agentcore dev 실행 중..."
    info "종료하려면 Ctrl+C를 누르세요."
    echo ""
    agentcore dev
}

# 함수: 배포
deploy() {
    header "AgentCore에 배포"
    info "에이전트 배포 중..."
    agentcore deploy
    success "배포 완료!"
}

# 함수: 배포 후 테스트
test_deployed() {
    header "배포된 에이전트 테스트"
    info "테스트 실행 중..."

    TEST_PAYLOAD='{"prompt": "우리은행의 2024년 재무 정보를 알려줘", "user_groups": ["admin"]}'
    info "테스트 페이로드: $TEST_PAYLOAD"
    echo ""

    agentcore invoke "$TEST_PAYLOAD"

    success "테스트 완료"
}

# 메인 로직
main() {
    local INSTALL_CLI=false
    local DEV_MODE=false
    local TEST_MODE=false

    # 인자 파싱
    while [[ $# -gt 0 ]]; do
        case $1 in
            --install-cli)
                INSTALL_CLI=true
                shift
                ;;
            --dev)
                DEV_MODE=true
                shift
                ;;
            --test)
                TEST_MODE=true
                shift
                ;;
            --help)
                show_help
                exit 0
                ;;
            *)
                error "알 수 없는 옵션: $1"
                show_help
                exit 1
                ;;
        esac
    done

    # 배너 출력
    header "OpenDART 에이전트 AgentCore 배포"

    # Python 버전 확인
    check_python

    # CLI 설치 (필요 시)
    if [ "$INSTALL_CLI" = true ]; then
        install_cli
    else
        if ! check_cli; then
            error "AgentCore CLI를 먼저 설치해주세요: ./deploy.sh --install-cli"
            exit 1
        fi
    fi

    # 개발 모드
    if [ "$DEV_MODE" = true ]; then
        install_dependencies
        start_dev_server
        exit 0
    fi

    # 의존성 설치
    install_dependencies

    # AWS 자격 증명 확인
    check_aws_credentials

    # 사전 요구사항 확인
    check_prerequisites

    # 배포
    deploy

    # 테스트 (옵션)
    if [ "$TEST_MODE" = true ]; then
        test_deployed
    fi

    # 완료 메시지
    echo ""
    success "🎉 모든 작업이 완료되었습니다!"
    echo ""
    info "다음 명령으로 에이전트를 호출할 수 있습니다:"
    echo "  agentcore invoke '{\"prompt\": \"우리은행의 2024년 재무 정보를 알려줘\", \"user_groups\": [\"admin\"]}'"
    echo ""
}

# 스크립트 실행
main "$@"
