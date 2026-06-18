#!/usr/bin/env bash
# Qwen3-14B-AWQ vLLM 서버 종료 — Graceful → 강제 종료 → GPU 메모리 해제 확인
set -euo pipefail

PORT=${1:-8000}
GRACEFUL_TIMEOUT=15  # Graceful 종료 대기 시간(초)

echo "============================================"
echo " Qwen3-14B-AWQ vLLM 서버 종료"
echo "============================================"

# ──────────────────────────────────────────────
# 1) 실행 중인 프로세스 확인
# ──────────────────────────────────────────────
echo ""
echo "[1/4] vLLM 프로세스 확인..."

PIDS=$(pgrep -f "vllm serve" 2>/dev/null || true)

if [ -z "${PIDS}" ]; then
  echo "  실행 중인 vLLM 프로세스가 없습니다."
  echo ""
  echo "  GPU 메모리 상태:"
  nvidia-smi --query-gpu=index,memory.used,memory.total --format=csv,noheader
  echo ""
  echo "종료할 대상이 없습니다."
  exit 0
fi

echo "  발견된 PID: ${PIDS}"

# ──────────────────────────────────────────────
# 2) Graceful 종료 (SIGTERM)
# ──────────────────────────────────────────────
echo ""
echo "[2/4] Graceful 종료 요청 (SIGTERM)..."

kill ${PIDS} 2>/dev/null || true

echo "  GPU 메모리 해제 대기 중... (최대 ${GRACEFUL_TIMEOUT}초)"

ELAPSED=0
while (( ELAPSED < GRACEFUL_TIMEOUT )); do
  sleep 1
  ELAPSED=$((ELAPSED + 1))

  # 프로세스가 모두 종료되었는지 확인
  if ! pgrep -f "vllm serve" &>/dev/null; then
    break
  fi

  printf "\r  경과: %2d초 / %d초" "${ELAPSED}" "${GRACEFUL_TIMEOUT}"
done
echo ""

# ──────────────────────────────────────────────
# 3) 강제 종료 (필요 시)
# ──────────────────────────────────────────────
echo ""
echo "[3/4] 잔여 프로세스 확인..."

REMAINING=$(pgrep -f "vllm serve" 2>/dev/null || true)

if [ -n "${REMAINING}" ]; then
  echo "  Graceful 종료 실패. 강제 종료합니다 (SIGKILL)..."
  pkill -9 -f "vllm serve" 2>/dev/null || true
  sleep 2
fi

# GPU를 점유 중인 vLLM 워커 프로세스 정리
USED=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
if (( USED >= 100 )); then
  echo "  GPU 메모리가 아직 해제되지 않았습니다. 워커 프로세스를 강제 종료합니다..."
  for dev in /dev/nvidia[0-9]*; do
    fuser -k -9 "$dev" 2>/dev/null || true
  done
  sleep 3
fi

# ──────────────────────────────────────────────
# 4) 최종 확인
# ──────────────────────────────────────────────
echo ""
echo "[4/4] 종료 상태 확인..."

echo ""
echo "  프로세스:"
if pgrep -f "vllm serve" &>/dev/null; then
  echo "    WARNING: vLLM 프로세스가 여전히 실행 중입니다."
  pgrep -af "vllm serve"
else
  echo "    vLLM 프로세스 없음 (정상)"
fi

echo ""
echo "  GPU 메모리:"
nvidia-smi --query-gpu=index,name,memory.used,memory.total --format=csv,noheader

echo ""
echo "  API 엔드포인트:"
if curl -sf http://localhost:${PORT}/v1/models >/dev/null 2>&1; then
  echo "    WARNING: 포트 ${PORT}에서 여전히 응답합니다."
else
  echo "    포트 ${PORT} 응답 없음 (정상)"
fi

echo ""
echo "============================================"
echo " 종료 완료"
echo "============================================"
