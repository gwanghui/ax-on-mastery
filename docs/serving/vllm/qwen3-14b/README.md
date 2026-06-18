# Qwen3-14B-AWQ vLLM 서빙 가이드

Qwen3-14B-AWQ 모델을 vLLM 추론 프레임워크로 서빙하는 전체 절차를 정리한 문서입니다.

## 환경 요구사항

| 항목 | 최소 사양 | 테스트 환경 |
|---|---|---|
| GPU | NVIDIA Ampere 이상 (Compute Capability ≥ 8.0) | NVIDIA A10G (23 GiB) × 4 |
| GPU VRAM | 24 GiB × 1장 | 21 GiB 사용 (모델 9.37 GiB + KV캐시 + CUDA 그래프) |
| CUDA | ≥ 12.1 | CUDA 12.8 |
| Python | ≥ 3.10 | Python 3.12.12 |
| OS | Linux | Ubuntu (Linux 6.8.0-1029-aws) |

## 모델 정보

| 항목 | 내용 |
|---|---|
| 모델명 | `Qwen/Qwen3-14B-AWQ` |
| 기반 모델 | Qwen3-14B (Alibaba Cloud) |
| 파라미터 수 | 14.8B (FP16 기준) |
| 양자화 | AWQ 4bit (Activation-aware Weight Quantization) |
| 모델 크기 | ~8 GiB (FP16 대비 약 75% 절감) |
| 컨텍스트 길이 | 최대 40,960 토큰 (본 가이드에서는 8,192로 제한) |
| 특징 | `<think>` 태그 기반 사고 과정(reasoning) 지원 |

## 모델 선정 근거

### 왜 14B-AWQ인가?

A10G (23 GiB VRAM) 환경에서 여러 모델 크기를 검토한 결과:

| 모델 | VRAM 요구량 | A10G 1장 | 비고 |
|---|---|---|---|
| Qwen3-8B (FP16) | ~16 GiB | 가능 | 성능 대비 VRAM 효율 낮음 |
| **Qwen3-14B-AWQ** | **~9 GiB** | **가능 (여유 있음)** | **최적 선택** |
| Qwen3-32B-AWQ (TP=4) | ~18 GiB × 4 | OOM 발생 | KV캐시 + CUDA 그래프 메모리 초과 |
| Qwen3-14B (FP16) | ~30 GiB | 불가 | VRAM 초과 |

- **Qwen3-32B-AWQ**: TP=4로 시도했으나 모델 가중치(~4.6 GiB/GPU) 외에 KV캐시, CUDA 그래프, 활성화 메모리가 24 GiB를 초과하여 OOM 발생
- **Qwen3-14B-AWQ**: 단일 GPU에서 9.37 GiB만 사용하여 나머지를 KV캐시로 활용 가능. 8,192 토큰 컨텍스트에서 안정적으로 서빙

### AWQ 양자화란?

AWQ(Activation-aware Weight Quantization)는 활성화 크기가 큰 채널의 가중치를 보호하면서 나머지를 공격적으로 4bit 양자화하는 기법입니다. FP16 대비 VRAM을 약 75% 절감하면서도 정확도 손실이 최소화됩니다.

## 전체 절차

### 1단계: vLLM 설치

```bash
pip install vllm
```

설치 시 PyTorch, FlashAttention, CUDA 관련 의존성이 자동으로 함께 설치됩니다.

설치 확인:

```bash
python3 -c "import vllm; print(vllm.__version__)"
```

### 2단계: vLLM 서버 구동

```bash
vllm serve Qwen/Qwen3-14B-AWQ \
  --dtype float16 \
  --quantization awq \
  --max-model-len 8192 \
  --gpu-memory-utilization 0.90 \
  --port 8000 \
  --host 0.0.0.0
```

**주요 옵션 설명:**

| 옵션 | 값 | 설명 |
|---|---|---|
| `--dtype` | `float16` | 연산 데이터 타입 |
| `--quantization` | `awq` | AWQ 양자화 사용 |
| `--max-model-len` | `8192` | 최대 시퀀스 길이 (VRAM 절약을 위해 제한) |
| `--gpu-memory-utilization` | `0.90` | GPU 메모리의 90%까지 사용 (KV캐시 최대화) |
| `--port` | `8000` | API 서버 포트 |
| `--host` | `0.0.0.0` | 모든 인터페이스에서 접근 허용 |

첫 실행 시 Hugging Face에서 모델을 자동 다운로드합니다 (~8 GiB, 약 10초 소요).
이후 torch.compile 최적화 및 CUDA 그래프 캡처에 약 1~2분이 추가로 소요됩니다.

서버 준비가 완료되면 다음 로그가 출력됩니다:

```
INFO:     Application startup complete.
```

### 3단계: API 테스트

vLLM은 OpenAI 호환 API를 제공합니다.

#### Chat Completion 요청

```bash
curl -s http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen3-14B-AWQ",
    "messages": [
      {"role": "user", "content": "안녕하세요! 자기소개를 간단히 해주세요."}
    ],
    "max_tokens": 256,
    "temperature": 0.7
  }'
```

#### 모델 목록 확인

```bash
curl -s http://localhost:8000/v1/models | python3 -m json.tool
```

#### Python 클라이언트 (OpenAI SDK 호환)

```python
from openai import OpenAI

client = OpenAI(base_url="http://localhost:8000/v1", api_key="unused")

response = client.chat.completions.create(
    model="Qwen/Qwen3-14B-AWQ",
    messages=[{"role": "user", "content": "대한민국의 수도는?"}],
    max_tokens=256,
    temperature=0.7,
)

print(response.choices[0].message.content)
```

### 4단계: 서버 종료

종료 스크립트를 사용하거나 수동으로 종료할 수 있습니다.

#### 종료 스크립트 사용 (권장)

```bash
bash docs/serving/vllm/qwen3-14b/stop.sh
```

#### 수동 종료

```bash
# 1) Graceful 종료 — SIGTERM으로 정상 종료 요청
kill $(pgrep -f "vllm serve")

# 2) GPU 메모리 해제 대기 (최대 15초)
echo "GPU 메모리 해제 대기 중..."
for i in $(seq 1 15); do
  USED=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
  if (( USED < 100 )); then
    echo "GPU 메모리 해제 완료."
    break
  fi
  sleep 1
done

# 3) 메모리가 해제되지 않으면 강제 종료
USED=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
if (( USED >= 100 )); then
  echo "강제 종료 수행..."
  pkill -9 -f "vllm serve" 2>/dev/null
  # vLLM 워커 프로세스까지 정리
  for dev in /dev/nvidia[0-9]*; do
    fuser -k -9 "$dev" 2>/dev/null || true
  done
  sleep 3
fi

# 4) 최종 확인
nvidia-smi --query-gpu=index,memory.used,memory.total --format=csv,noheader
```

#### 종료 확인 포인트

| 확인 항목 | 정상 상태 |
|---|---|
| `pgrep -f "vllm serve"` | 출력 없음 (프로세스 없음) |
| `nvidia-smi` memory.used | 0 MiB (전체 GPU) |
| `curl localhost:8000/v1/models` | Connection refused |

## 백그라운드 실행

```bash
nohup vllm serve Qwen/Qwen3-14B-AWQ \
  --dtype float16 \
  --quantization awq \
  --max-model-len 8192 \
  --gpu-memory-utilization 0.90 \
  --port 8000 \
  --host 0.0.0.0 \
  > /tmp/vllm-server.log 2>&1 &

# 서버 준비 대기
tail -f /tmp/vllm-server.log | grep -m1 "Application startup complete"
```

## 실행 결과 (테스트 환경 기준)

```
모델 다운로드:  8.36초
모델 적재:     13.27초 (9.37 GiB)
torch.compile: 53.97초
CUDA 그래프:   ~30초
────────────────────────
총 서버 시작:  약 1분 45초
```

### GPU 메모리 사용량 (서빙 중)

```
GPU 0: 21,057 MiB / 23,028 MiB (사용 중 - 모델 + KV캐시)
GPU 1:      3 MiB / 23,028 MiB (미사용)
GPU 2:      3 MiB / 23,028 MiB (미사용)
GPU 3:      3 MiB / 23,028 MiB (미사용)
```

### API 응답 예시

```json
{
  "model": "Qwen/Qwen3-14B-AWQ",
  "choices": [
    {
      "message": {
        "role": "assistant",
        "content": "<think>\n사용자가 자기소개를 요청했습니다...\n</think>\n\n안녕하세요! 저는 알리바바 클라우드에서 개발한 초대형 언어 모델인 Qwen입니다."
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 23,
    "completion_tokens": 179,
    "total_tokens": 202
  }
}
```

## 트러블슈팅

### CUDA OOM 발생 시

`--max-model-len` 값을 줄이거나 `--gpu-memory-utilization`을 낮추세요:

```bash
vllm serve Qwen/Qwen3-14B-AWQ \
  --dtype float16 \
  --quantization awq \
  --max-model-len 4096 \
  --gpu-memory-utilization 0.85 \
  --enforce-eager \
  --port 8000
```

`--enforce-eager`는 CUDA 그래프를 비활성화하여 메모리를 추가로 절약합니다 (처리량 약간 감소).

### GPU 메모리가 해제되지 않을 때

```bash
# vLLM 관련 프로세스 강제 종료
pkill -9 -f "vllm serve"
kill -9 $(fuser /dev/nvidia0 2>/dev/null | xargs)

# 확인
nvidia-smi --query-gpu=memory.used --format=csv,noheader
```

### awq_marlin 가속 사용

로그에 `awq_marlin` 권장 메시지가 출력되면 `--quantization awq_marlin`으로 변경하여 추론 속도를 높일 수 있습니다:

```bash
vllm serve Qwen/Qwen3-14B-AWQ \
  --dtype float16 \
  --quantization awq_marlin \
  --max-model-len 8192 \
  --gpu-memory-utilization 0.90 \
  --port 8000
```
