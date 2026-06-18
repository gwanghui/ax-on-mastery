#!/bin/bash

#find . -type d -exec ls -al {} \; | grep "^l"

# 링크가 있는 디렉토리가 표시되지 않아 불편
#find . -type d -exec ls -al {} \; | grep -F "../src/"

#!/bin/bash

find . -type d | while read -r dir; do
    links=$(ls -al "$dir" | grep -F "../src/")
    if [ ! -z "$links" ]; then
        echo -e "\n디렉토리: $dir"
        echo "------------------------"
        echo "$links"
    fi
done

# 또는 한 줄로...
find . -type d -exec sh -c 'links=$(ls -al "{}" | grep -F "../src/"); if [ ! -z "$links" ]; then echo -e "\n디렉토리: {}"; echo "------------------------"; echo "$links"; fi' \;




## 스크립트 이름: find_symlinks.sh
#
#echo "현재 디렉토리와 하위 디렉토리의 심볼릭 링크 찾기"
#echo "------------------------------------------------"
#
## find 명령어를 사용하여 심볼릭 링크 찾기
#find . -type l -ls | while read -r line; do
#    # 각 심볼릭 링크의 원본 파일 확인
#    link_path=$(echo "$line" | awk '{print $NF}')
#    target_path=$(readlink "$link_path")
#
#    echo "심볼릭 링크: $link_path"
#    echo "원본 경로: $target_path"
#
#    # 원본 파일의 존재 여부 확인
#    if [ -e "$target_path" ]; then
#        echo "상태: 유효한 링크"
#    else
#        echo "상태: 끊어진 링크"
#    fi
#    echo "------------------------------------------------"
#done
#
## 심볼릭 링크가 없는 경우
#if [ ! "$(find . -type l)" ]; then
#    echo "심볼릭 링크를 찾을 수 없습니다."
#fi
