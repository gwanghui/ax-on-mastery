#!/bin/bash

#1. 각 디렉토리를 찾아
#2. 그 안의 "search_pattern"를 포함하는 심볼릭 링크를 식별하고
#3. 각 링크를 "replacement_pattern"으로 대체하여 재생성합니다.

# 실행 예시
#$ ./configure-source-symlinks.sh lib "/src" "/src.ref"

if [ "$#" -lt 3 ]; then
    echo "Usage: $0 <working_directory> <search_pattern> <replacement_pattern>"
    echo "Example: $0 /path/to/directory src development"
    exit 1
fi

WORK_DIR=$1
SEARCH_PATTERN=$2
REPLACEMENT_PATTERN=$3

# 현재 디렉토리 저장하고 작업 디렉토리로 이동
pushd "$WORK_DIR" >/dev/null || exit 1

create_symlink() {
    local target_dir=$(dirname "$1")
    local link_name=$(basename "$1")
    local target_path="$2"

    pushd "$target_dir" >/dev/null || return 1

    if [ -L "$link_name" ]; then
        unlink "$link_name"
    elif [ -e "$link_name" ]; then
        echo "Error: $link_name exists but is not a symbolic link"
        popd >/dev/null
        return 1
    fi

    ln -s "$target_path" "$link_name"
    echo "Created symlink in $target_dir: $link_name -> $target_path"

    popd >/dev/null || return 1
}

echo "Searching for links containing '$SEARCH_PATTERN' and replacing with '$REPLACEMENT_PATTERN'"
echo "------------------------------------------------------------------------"

# 심볼릭 링크 직접 찾기
find . -type l | while read -r link_path; do
    # 링크의 대상 경로 읽기
    target_path=$(readlink "$link_path")

    # "../$SEARCH_PATTERN/"를 포함하는 링크만 처리
    # grep -F: 패턴을 리터럴 문자열로 처리
    if echo "$target_path" | grep -F -q "$SEARCH_PATTERN"; then
        # sed -F: 패턴을 리터럴 문자열로 처리
        new_target_path=$(echo "$target_path" | sed "s~$SEARCH_PATTERN~$REPLACEMENT_PATTERN~g")

        echo "Processing: $link_path"
        echo "  Old target: $target_path"
        echo "  New target: $new_target_path"

        create_symlink "$link_path" "$new_target_path"
        echo "------------------------------------------------------------------------"
    fi
done

# 원래 디렉토리로 복귀
popd >/dev/null

# Leading "/" 제거하여 상대 경로로 변환
RELATIVE_PATH="${REPLACEMENT_PATTERN#/}"

# src 존재 여부 및 타입에 따른 처리
if [ -L "src" ]; then
    # 심볼릭 링크인 경우
    unlink "src"
    ln -s "$RELATIVE_PATH" "src"
    echo "Recreated symlink: src -> $RELATIVE_PATH"
elif [ -d "src" ]; then
    # 디렉토리인 경우 (개발 환경)
    echo "src exists as directory - skipping symlink creation"
elif [ ! -e "src" ]; then
    # 존재하지 않는 경우
    ln -s "$RELATIVE_PATH" "src"
    echo "Created new symlink: src -> $RELATIVE_PATH"
fi

# 만약 Replacement Pattern이 "src.day4", "src.final" 이 아니라면 bin/ 폴더의 config-day1.json을 config.jaon으로 복사
# 이는 SageMaker 커스텀 모델을 사용하지 않는 경우에 해당
if [[ "$REPLACEMENT_PATTERN" != "src.day4" && "$REPLACEMENT_PATTERN" != "src.final" ]]; then
    cp -f bin/config-day1.json bin/config.json
    echo "Copied config-day1.json to config.json"
    echo "Custom SageMaker model is disabled."
else
    # 4, 5, 6일 경우 커스텀 모델 설정된 config.json을 복사
    cp -f bin/config-day4.json bin/config.json
    echo "Copied config-day4.json to config.json"
    echo "Custom SageMaker model is enabled."
fi
