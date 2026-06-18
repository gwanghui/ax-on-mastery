#!/usr/bin/env bash
# direnv 설치 및 설정 스크립트 (Ubuntu)
set -euo pipefail

echo "=== direnv 설치 시작 ==="

# 최신 direnv 설치 (공식 설치 스크립트 사용)
# apt 패키지는 버전이 낮아 dotenv_if_exists 등 최신 stdlib 함수 미지원
install_direnv() {
    echo "direnv 최신 버전 설치 중..."
    export bin_path=/usr/local/bin
    curl -sfL https://direnv.net/install.sh | sudo -E bash
    echo "direnv $(direnv version) 설치 완료"
}

if command -v direnv &>/dev/null; then
    CURRENT_VERSION="$(direnv version)"
    REQUIRED_VERSION="2.32.0"
    # 버전 비교: 2.32.0 미만이면 업그레이드
    if printf '%s\n%s\n' "$REQUIRED_VERSION" "$CURRENT_VERSION" | sort -V | head -n1 | grep -qx "$REQUIRED_VERSION"; then
        echo "direnv $CURRENT_VERSION 이미 설치되어 있습니다 (>= $REQUIRED_VERSION)"
    else
        echo "direnv $CURRENT_VERSION 버전이 낮습니다. 업그레이드합니다..."
        install_direnv
    fi
else
    install_direnv
fi

# 현재 사용 중인 셸 감지
CURRENT_SHELL="$(basename "$SHELL")"
echo "감지된 셸: $CURRENT_SHELL"

# 셸 설정 파일에 direnv hook 추가
HOOK_COMMENT="# direnv hook"

add_hook() {
    local rc_file="$1"
    local hook_line="$2"

    if [ -f "$rc_file" ] && grep -qF "$hook_line" "$rc_file"; then
        echo "$rc_file 에 이미 direnv hook이 설정되어 있습니다."
    else
        echo "" >> "$rc_file"
        echo "$HOOK_COMMENT" >> "$rc_file"
        echo "$hook_line" >> "$rc_file"
        echo "$rc_file 에 direnv hook 추가 완료"
    fi
}

case "$CURRENT_SHELL" in
    bash)
        add_hook "$HOME/.bashrc" 'eval "$(direnv hook bash)"'
        ;;
    zsh)
        add_hook "$HOME/.zshrc" 'eval "$(direnv hook zsh)"'
        ;;
    fish)
        mkdir -p "$HOME/.config/fish/conf.d"
        add_hook "$HOME/.config/fish/conf.d/direnv.fish" 'direnv hook fish | source'
        ;;
    *)
        echo "경고: $CURRENT_SHELL 셸은 자동 설정을 지원하지 않습니다."
        echo "수동으로 direnv hook을 추가해 주세요: https://direnv.net/docs/hook.html"
        ;;
esac

# 프로젝트 루트에 .envrc 파일이 없으면 생성
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

if [ -f "$PROJECT_ROOT/.envrc" ]; then
    echo ".envrc 파일이 이미 존재합니다."
else
    echo "프로젝트 루트에 .envrc 파일 생성 중..."
    cat > "$PROJECT_ROOT/.envrc" <<'ENVRC'
# .env 파일이 있으면 자동 로드
dotenv_if_exists
ENVRC
    echo ".envrc 파일 생성 완료"
fi

# .envrc 허용
echo "direnv allow 실행 중..."
cd "$PROJECT_ROOT" && direnv allow

echo ""
echo "=== direnv 설정 완료 ==="
echo "새 터미널을 열거나 다음 명령을 실행하세요:"
case "$CURRENT_SHELL" in
    bash) echo '  source ~/.bashrc' ;;
    zsh)  echo '  source ~/.zshrc' ;;
    fish) echo '  source ~/.config/fish/conf.d/direnv.fish' ;;
esac
