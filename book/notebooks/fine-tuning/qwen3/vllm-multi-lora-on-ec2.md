# vLLM Multi-LoRA Serving on EC2 (g5.4xlarge)

SageMaker Inference Component 없이, EC2 g5.4xlarge (1x A10G 24GB) 인스턴스에서 vLLM을 사용하여 Qwen3-4B base 모델 + 다수의 LoRA 어댑터를 동시에 서빙하는 가이드입니다.

---

## 아키텍처 비교

| 항목 | SageMaker IC 방식 (02.02 노트북) | EC2 + vLLM 방식 (본 가이드) |
|------|----------------------------------|----------------------------|
| Base 모델 호스팅 | SageMaker Inference Component | vLLM OpenAI-compatible 서버 |
| 어댑터 등록 | IC에 ArtifactUrl 지정 | vLLM `--lora-modules` 옵션 또는 동적 API |
| 추론 API | SageMaker InvokeEndpoint | OpenAI Chat Completions API |
| GPU | ml.g5.4xlarge (A10G 24GB) | EC2 g5.4xlarge (A10G 24GB) |

---

## 1. EC2 인스턴스 준비

### 1.1 인스턴스 사양

- **인스턴스 타입:** g5.4xlarge (1x NVIDIA A10G 24GB, 16 vCPU, 64GB RAM)
- **AMI:** Deep Learning AMI (Ubuntu 22.04) 또는 Deep Learning Base OSS Nvidia Driver AMI
- **스토리지:** 100GB 이상 (모델 + 어댑터 저장)
- **보안 그룹:** 포트 8000 (vLLM 서버) 인바운드 허용

### 1.2 환경 설정

```bash
# Conda 환경 생성 (선택)
conda create -n vllm python=3.11 -y
conda activate vllm

# vLLM 설치
pip install vllm>=0.8.0

# HuggingFace CLI (모델 다운로드용)
pip install huggingface_hub[cli]
huggingface-cli login  # (private 모델 사용 시)
```

---

## 2. Base 모델 준비

Base 모델(Qwen3-4B-Instruct-2507)을 EC2 로컬에 준비합니다. 두 가지 방법이 있습니다.

> **참고:** 워크숍 노트북 `task_01_foundation_model_playground/01.01_search_and_deploy_huggingface_llm.ipynb`에서 모델을 S3에 업로드해 둔 상태라면 **방법 B**를 사용합니다.

### 2.1 방법 A: HuggingFace Hub에서 직접 다운로드

```bash
# vLLM은 --model에 HF repo ID를 지정하면 자동으로 다운로드합니다.
# 별도 작업 불필요 — 3절의 vllm serve 명령에서 직접 사용.
# 수동으로 미리 다운로드하려면:
huggingface-cli download Qwen/Qwen3-4B-Instruct-2507 --local-dir ~/models/Qwen3-4B-Instruct-2507
```

### 2.2 방법 B: S3에 저장된 모델 가져오기

워크숍 01.01 노트북은 아래 과정으로 모델을 S3에 업로드합니다:

```python
# 01.01 노트북의 과정 (참고용)
from huggingface_hub import snapshot_download
snapshot_download(repo_id="Qwen/Qwen3-4B-Instruct-2507", local_dir="../models/Qwen_Qwen3-4B-Instruct-2507")
subprocess.run(['aws', 's3', 'sync', model_local_location, model_s3_destination,
               '--exclude', '.cache/*', '--exclude', '.gitattributes'])
```

EC2에서 이 S3 경로의 모델을 다운로드합니다:

```bash
mkdir -p ~/models/Qwen3-4B-Instruct-2507

# S3 경로는 워크숍에서 사용한 값으로 대체
aws s3 sync s3://<bucket>/<prefix>/models/Qwen_Qwen3-4B-Instruct-2507 \
    ~/models/Qwen3-4B-Instruct-2507
```

이후 vLLM 실행 시 HF repo ID 대신 로컬 경로를 지정합니다:

```bash
vllm serve ~/models/Qwen3-4B-Instruct-2507 \
    --dtype bf16 \
    ...
```

### 2.3 모델 파일 구조 확인

```
~/models/Qwen3-4B-Instruct-2507/
├── config.json
├── tokenizer.json
├── tokenizer_config.json
├── model-00001-of-00002.safetensors
├── model-00002-of-00002.safetensors
├── model.safetensors.index.json
└── ...
```

---

## 3. LoRA 어댑터 준비

SageMaker에서 `merge_weights: false`로 학습한 어댑터를 EC2로 가져옵니다.

### 3.1 S3에서 어댑터 다운로드

```bash
# 의료 어댑터
mkdir -p ~/adapters/medical
aws s3 cp s3://<bucket>/<prefix>/train-Qwen3-4B-.../output/model.tar.gz /tmp/medical.tar.gz
tar -xzf /tmp/medical.tar.gz -C ~/adapters/medical

# 금융 어댑터
mkdir -p ~/adapters/finqa
aws s3 cp s3://<bucket>/<prefix>/train-Qwen3-4B-.../output/model.tar.gz /tmp/finqa.tar.gz
tar -xzf /tmp/finqa.tar.gz -C ~/adapters/finqa
```

### 3.2 어댑터 디렉토리 구조 확인

각 어댑터 디렉토리에 다음 파일이 있어야 합니다:

```
~/adapters/medical/
├── adapter_config.json
├── adapter_model.safetensors (또는 adapter_model.bin)
└── ...
```

---

## 4. vLLM 서버 실행 (Multi-LoRA)

### 4.1 정적 어댑터 등록으로 서버 시작

```bash
vllm serve Qwen/Qwen3-4B-Instruct-2507 \
    --dtype bf16 \
    --max-model-len 8192 \
    --enable-lora \
    --max-loras 4 \
    --max-cpu-loras 8 \
    --max-lora-rank 64 \
    --lora-modules \
        medical-adapter=~/adapters/medical \
        finqa-adapter=~/adapters/finqa \
    --port 8000 \
    --host 0.0.0.0
```

### 4.2 주요 옵션 설명

| 옵션 | 값 | 설명 |
|------|-----|------|
| `--dtype` | bf16 | A10G에서 bf16 추론 (fp16도 가능) |
| `--max-model-len` | 8192 | 최대 시퀀스 길이 |
| `--enable-lora` | - | LoRA 멀티 어댑터 기능 활성화 |
| `--max-loras` | 4 | GPU에 동시 로드되는 최대 어댑터 수 |
| `--max-cpu-loras` | 8 | CPU 메모리에 캐시되는 최대 어댑터 수 |
| `--max-lora-rank` | 64 | 지원하는 최대 LoRA rank |
| `--lora-modules` | name=path | 어댑터 이름과 경로 매핑 |

### 4.3 서버 정상 기동 확인

```bash
# 헬스 체크
curl http://localhost:8000/health

# 로드된 모델 목록 확인
curl http://localhost:8000/v1/models
```

응답 예시:

```json
{
  "data": [
    {"id": "Qwen/Qwen3-4B-Instruct-2507", "object": "model"},
    {"id": "medical-adapter", "object": "model"},
    {"id": "finqa-adapter", "object": "model"}
  ]
}
```

---

## 5. 추론 수행

### 5.1 Base 모델 추론

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen3-4B-Instruct-2507",
    "messages": [
      {"role": "system", "content": "You are a medical expert with advanced knowledge in clinical reasoning, diagnostics, and treatment planning."},
      {"role": "user", "content": "14세 여아가 복통, 구토, 빈호흡으로 응급실에 왔습니다. 혈당 450mg/dL, 소변 케톤 양성, pH 7.2입니다. 진단과 초기 치료 계획은?"}
    ],
    "temperature": 0.2,
    "top_p": 0.9,
    "repetition_penalty": 1.2,
    "max_tokens": 1024
  }'
```

### 5.2 Medical LoRA 어댑터 추론

`model` 필드에 어댑터 이름을 지정합니다:

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "medical-adapter",
    "messages": [
      {"role": "system", "content": "You are a medical expert with advanced knowledge in clinical reasoning, diagnostics, and treatment planning."},
      {"role": "user", "content": "14세 여아가 복통, 구토, 빈호흡으로 응급실에 왔습니다. 혈당 450mg/dL, 소변 케톤 양성, pH 7.2입니다. 진단과 초기 치료 계획은?"}
    ],
    "temperature": 0.2,
    "top_p": 0.9,
    "repetition_penalty": 1.2,
    "max_tokens": 1024
  }'
```

### 5.3 FinQA LoRA 어댑터 추론

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "finqa-adapter",
    "messages": [
      {"role": "system", "content": "You are a financial analyst. Analyze the provided data and answer the question with precise calculations."},
      {"role": "user", "content": "2023년 매출이 500억원, 2024년 매출이 620억원일 때 YoY 성장률은?"}
    ],
    "temperature": 0.1,
    "max_tokens": 512
  }'
```

### 5.4 Python 클라이언트 예시

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="not-needed"  # vLLM은 기본적으로 API 키 불필요
)

# 어댑터 간 비교
for model_name in ["Qwen/Qwen3-4B-Instruct-2507", "medical-adapter", "finqa-adapter"]:
    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "You are a medical expert."},
            {"role": "user", "content": "악성 외이도염의 원인균과 치료법은?"}
        ],
        temperature=0.2,
        max_tokens=1024,
        extra_body={"repetition_penalty": 1.2}
    )
    print(f"\n{'='*60}")
    print(f"Model: {model_name}")
    print(f"{'='*60}")
    print(response.choices[0].message.content)
```

---

## 6. 동적 어댑터 관리 (런타임 등록/해제)

vLLM은 서버 실행 중에도 어댑터를 동적으로 추가/제거할 수 있습니다.

### 6.1 어댑터 동적 등록

```bash
curl -X POST http://localhost:8000/v1/load_lora_adapter \
  -H "Content-Type: application/json" \
  -d '{
    "lora_name": "new-adapter",
    "lora_path": "/home/ubuntu/adapters/new-adapter"
  }'
```

### 6.2 어댑터 동적 해제

```bash
curl -X POST http://localhost:8000/v1/unload_lora_adapter \
  -H "Content-Type: application/json" \
  -d '{
    "lora_name": "new-adapter"
  }'
```

---

## 7. Systemd 서비스 등록 (프로덕션)

장기 운영 시 systemd 서비스로 등록합니다:

```bash
sudo tee /etc/systemd/system/vllm.service << 'EOF'
[Unit]
Description=vLLM Multi-LoRA Server
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu
Environment="PATH=/home/ubuntu/miniconda3/envs/vllm/bin:/usr/local/bin:/usr/bin"
ExecStart=/home/ubuntu/miniconda3/envs/vllm/bin/vllm serve Qwen/Qwen3-4B-Instruct-2507 \
    --dtype bf16 \
    --max-model-len 8192 \
    --enable-lora \
    --max-loras 4 \
    --max-cpu-loras 8 \
    --max-lora-rank 64 \
    --lora-modules medical-adapter=/home/ubuntu/adapters/medical finqa-adapter=/home/ubuntu/adapters/finqa \
    --port 8000 \
    --host 0.0.0.0
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now vllm
sudo systemctl status vllm
```

---

## 8. SageMaker IC 방식과의 매핑 요약

| SageMaker IC (02.02 노트북) | EC2 + vLLM (본 가이드) |
|-----------------------------|------------------------|
| `Model.create()` + 환경변수 `OPTION_ENABLE_LORA=true` | `vllm serve --enable-lora` |
| `create_inference_component(ModelName=...)` (base IC) | Base 모델이 자동으로 메인 모델로 로드 |
| `create_inference_component(BaseInferenceComponentName=..., ArtifactUrl=...)` (adapter IC) | `--lora-modules name=path` 또는 `/v1/load_lora_adapter` API |
| `endpoint.invoke(InferenceComponentName=adapter_ic_name)` | `POST /v1/chat/completions` 에서 `"model": "adapter-name"` 지정 |
| `delete_inference_component()` | `/v1/unload_lora_adapter` API |

---

## 9. 트러블슈팅

| 증상 | 원인 | 해결 |
|------|------|------|
| `CUDA out of memory` | max-model-len이 너무 크거나 동시 요청 과다 | `--max-model-len` 줄이기, `--gpu-memory-utilization 0.85` 설정 |
| 어댑터 로드 실패 | `adapter_config.json` 누락 또는 rank 불일치 | 어댑터 디렉토리에 config 파일 확인, `--max-lora-rank` 값 확인 |
| 반복 생성 | 과적합된 어댑터 | `repetition_penalty: 1.2` 추가, 학습 데이터/lr 재조정 |
| 느린 첫 번째 요청 | 모델 로드 중 | 서버 시작 후 `/health` 가 200 반환될 때까지 대기 |
