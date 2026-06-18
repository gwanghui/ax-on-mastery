#!/bin/bash

echo "=== VS Code Server 상태 모니터링 ==="
echo "현재 시간: $(date)"
echo

# 디스크 사용량 확인
echo "📊 디스크 사용량:"
#df -h /projects | grep -E "(Filesystem|/projects)"
df -h / /projects
echo

# 메모리 사용량 확인
echo -e "💾 시스템 메모리 상태:"
free -h
echo

# VS Code Server 프로세스 확인
echo "🔍 VS Code Server 프로세스:"
if pgrep -f "server-main.js" > /dev/null 2>&1; then
    # ps aux | grep server-main.js | grep -v grep
    PIDS=$(pgrep -f "server-main.js")
    ps -p "$PIDS" -o pid,ppid,pcpu,pmem,vsz,rss,comm,args
else
    echo "VS Code Server 프로세스가 실행되지 않음"
fi

echo -e "\n"

# 최근 로그 확인
#echo "📝 최근 VS Code Server 로그 (마지막 5줄):"
#find ~/.vscode-server/data/logs -name "remoteagent.log" -exec tail -5 {} \; 2>/dev/null || echo "로그 파일을 찾을 수 없음"
#echo

echo "📝 최근 VS Code Server 로그 (마지막 8줄):"
LATEST_LOG=$(find ~/.vscode-server/data/logs -name "remoteagent.log" -type f -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -1 | cut -d' ' -f2-)
if [ -n "$LATEST_LOG" ]; then
    echo "로그 파일: $LATEST_LOG"
    tail -8 "$LATEST_LOG"
else
    echo "로그 파일을 찾을 수 없음"
fi
echo

# 경고 메시지
DISK_USAGE=$(df /projects | tail -1 | awk '{print $5}' | sed 's/%//')
if [ "$DISK_USAGE" -gt 85 ]; then
    echo "⚠️  경고: 디스크 사용량이 ${DISK_USAGE}%입니다. 정리가 필요합니다."
fi

# Node.js 메모리 설정 확인
# NODE_OPTIONS=$(printenv NODE_OPTIONS)
# if [[ "$NODE_OPTIONS" != *"--max-old-space-size=2048"* ]]; then
#     echo "⚠️  경고: NODE_OPTIONS에 '--max-old-space-size=2048' 설정이 없습니다."
# fi

# 현재 Node.js 힙 메모리 제한 확인
echo "🧠 현재 Node.js 힙 메모리 제한:"
node -p "v8.getHeapStatistics().heap_size_limit / (1024 * 1024) + ' MB'"


echo "=== 모니터링 완료 ==="
