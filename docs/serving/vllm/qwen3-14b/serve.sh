#!/usr/bin/env bash
# Qwen3-14B-AWQ vLLM 서빙 — 설치, 모델 다운로드, 서버 구동, 헬스체크까지 한번에 수행
set -euo pipefail

# ──────────────────────────────────────────────
# 설정
# ──────────────────────────────────────────────
MODEL_ID="Qwen/Qwen3-14B-AWQ"
QUANTIZATION="awq"
DTYPE="float16"
MAX_MODEL_LEN=8192
GPU_MEM_UTIL=0.90
PORT=8000
HOST="0.0.0.0"
LOG_FILE="/tmp/vllm-server.log"
HEALTH_TIMEOUT=300  # 서버 준비 대기 최대 시간(초)

# ──────────────────────────────────────────────
# 사전 점검
# ──────────────────────────────────────────────
echo "============================================"
echo " Qwen3-14B-AWQ vLLM 서빙 스크립트"
echo "============================================"

echo ""
echo "[1/5] 환경 점검..."

if ! command -v nvidia-smi &>/dev/null; then
  echo "ERROR: nvidia-smi를 찾을 수 없습니다. NVIDIA 드라이버를 확인하세요."
  exit 1
fi

GPU_COUNT=$(nvidia-smi --query-gpu=name --format=csv,noheader | wc -l)
GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)
GPU_MEM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1)
CUDA_VER=$(nvidia-smi | grep -oP "CUDA Version: \K[0-9.]+" || echo "unknown")

echo "  GPU: ${GPU_NAME} × ${GPU_COUNT}"
echo "  VRAM: ${GPU_MEM} MiB / GPU"
echo "  CUDA: ${CUDA_VER}"
echo "  Python: $(python3 --version 2>&1 | awk '{print $2}')"

if (( GPU_MEM < 20000 )); then
  echo "WARNING: GPU VRAM이 20 GiB 미만입니다. OOM이 발생할 수 있습니다."
fi

# ──────────────────────────────────────────────
# 기존 vLLM 프로세스 정리
# ──────────────────────────────────────────────
echo ""
echo "[2/5] 기존 vLLM 프로세스 정리..."

if pgrep -f "vllm serve" &>/dev/null; then
  echo "  기존 vLLM 프로세스 발견. 종료합니다..."
  pkill -f "vllm serve" 2>/dev/null || true
  sleep 5

  # GPU 메모리가 해제되지 않으면 강제 종료
  USED=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
  if (( USED > 1000 )); then
    echo "  GPU 메모리가 해제되지 않아 강제 종료합니다..."
    for dev in /dev/nvidia[0-9]*; do
      fuser -k -9 "$dev" 2>/dev/null || true
    done
    sleep 3
  fi
  echo "  정리 완료."
else
  echo "  실행 중인 vLLM 프로세스 없음."
fi

# ──────────────────────────────────────────────
# vLLM 설치
# ──────────────────────────────────────────────
echo ""
echo "[3/5] vLLM 설치 확인..."

if python3 -c "import vllm; print(f'  vLLM {vllm.__version__} 설치됨')" 2>/dev/null; then
  echo "  기존 설치를 사용합니다."
else
  echo "  vLLM을 설치합니다... (수 분 소요)"
  pip install vllm --quiet
  python3 -c "import vllm; print(f'  vLLM {vllm.__version__} 설치 완료')"
fi

# ──────────────────────────────────────────────
# vLLM 서버 시작
# ──────────────────────────────────────────────
echo ""
echo "[4/5] vLLM 서버 시작..."
echo "  모델: ${MODEL_ID}"
echo "  양자화: ${QUANTIZATION}"
echo "  최대 컨텍스트: ${MAX_MODEL_LEN} 토큰"
echo "  GPU 메모리 사용률: ${GPU_MEM_UTIL}"
echo "  포트: ${PORT}"
echo "  로그: ${LOG_FILE}"

nohup vllm serve "${MODEL_ID}" \
  --dtype "${DTYPE}" \
  --quantization "${QUANTIZATION}" \
  --max-model-len "${MAX_MODEL_LEN}" \
  --gpu-memory-utilization "${GPU_MEM_UTIL}" \
  --port "${PORT}" \
  --host "${HOST}" \
  > "${LOG_FILE}" 2>&1 &

SERVER_PID=$!
echo "  서버 PID: ${SERVER_PID}"
echo ""
echo "  서버 준비 대기 중... (모델 다운로드 + torch.compile, 최대 ${HEALTH_TIMEOUT}초)"

ELAPSED=0
while (( ELAPSED < HEALTH_TIMEOUT )); do
  if ! kill -0 "${SERVER_PID}" 2>/dev/null; then
    echo ""
    echo "ERROR: vLLM 서버가 비정상 종료되었습니다. 로그를 확인하세요:"
    echo "  tail -50 ${LOG_FILE}"
    exit 1
  fi

  if curl -sf http://localhost:${PORT}/v1/models >/dev/null 2>&1; then
    break
  fi

  sleep 5
  ELAPSED=$((ELAPSED + 5))
  printf "\r  경과: %3d초 / %d초" "${ELAPSED}" "${HEALTH_TIMEOUT}"
done
echo ""

if (( ELAPSED >= HEALTH_TIMEOUT )); then
  echo "ERROR: ${HEALTH_TIMEOUT}초 내에 서버가 준비되지 않았습니다."
  echo "  로그 확인: tail -50 ${LOG_FILE}"
  exit 1
fi

echo "  서버 준비 완료! (${ELAPSED}초 소요)"

# ──────────────────────────────────────────────
# 헬스체크 및 테스트
# ──────────────────────────────────────────────
echo ""
echo "[5/5] API 테스트..."

echo ""
echo "--- 모델 목록 ---"
curl -s http://localhost:${PORT}/v1/models | python3 -m json.tool 2>/dev/null || echo "(파싱 실패)"

echo ""
echo "--- Chat Completion 테스트 ---"
RESPONSE=$(curl -s http://localhost:${PORT}/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d "{
    \"model\": \"${MODEL_ID}\",
    \"messages\": [{\"role\": \"user\", \"content\": \"대한민국의 수도는 어디인가요? 한 문장으로 답해주세요.\"}],
    \"max_tokens\": 128,
    \"temperature\": 0.7
  }")

echo "${RESPONSE}" | python3 -m json.tool 2>/dev/null || echo "${RESPONSE}"

CONTENT=$(echo "${RESPONSE}" | python3 -c "import sys,json; print(json.load(sys.stdin)['choices'][0]['message']['content'])" 2>/dev/null || echo "(응답 파싱 실패)")

echo ""
echo "--- GPU 메모리 사용량 ---"
nvidia-smi --query-gpu=index,name,memory.used,memory.total --format=csv,noheader

echo ""
echo "============================================"
echo " 서빙 완료"
echo "============================================"
echo ""
echo "  엔드포인트:  http://localhost:${PORT}/v1/chat/completions"
echo "  모델명:      ${MODEL_ID}"
echo "  서버 PID:    ${SERVER_PID}"
echo "  로그 파일:   ${LOG_FILE}"
echo ""
echo "  종료하려면:  kill ${SERVER_PID}"
echo ""
