# Qwen3 QLoRA Fine-tuning Q&A

로컬에서 Qwen3-4B 모델을 QLoRA로 파인튜닝하고 vLLM으로 서빙하는 과정에서 발생한 질의응답 모음입니다.

## 목차
- [1. 의존성 패키지 버전 호환성 문제](#1-의존성-패키지-버전-호환성-문제)
- [2. 분산 학습 환경 변수 오류](#2-분산-학습-환경-변수-오류)
- [3. 파일 경로 이중 중첩 문제](#3-파일-경로-이중-중첩-문제)
- [4. QLoRA 4bit 양자화 설정](#4-qlora-4bit-양자화-설정)
- [5. BitsAndBytes 버전 오류](#5-bitsandbytes-버전-오류)
- [6. BFloat16 + AMP Scaler 호환성 문제](#6-bfloat16--amp-scaler-호환성-문제)
- [7. Flash Attention 2 설치 문제](#7-flash-attention-2-설치-문제)
- [8. vLLM KV Cache 메모리 부족 오류](#8-vllm-kv-cache-메모리-부족-오류)
- [9. 의료 vs 금융 데이터 학습 시간 차이](#9-의료-vs-금융-데이터-학습-시간-차이)

---

## 1. 의존성 패키지 버전 호환성 문제

### 질문
`trl==0.18.0`을 사용할 때 아래 오류가 발생합니다:
```
ImportError: cannot import name 'TorchTensorParallelPlugin' from 'accelerate.utils'
```

### 원인
- `trl==0.18.0`이 `transformers==4.53.0` 및 `accelerate==1.3.0`과 호환되지 않음
- `trl 0.18.0`은 구버전 accelerate API를 사용하는데, 최신 버전에서는 제거됨

### 해결책
**파일:** `book/notebooks/fine-tuning/qwen3/training/src/requirements.txt`

```diff
- trl==0.18.0
+ trl>=0.18.1
```

**추가 권장 변경사항:**
```diff
- pynvml==13.0.1
+ nvidia-ml-py>=12.560.30  # pynvml 대신 권장 패키지
```

---

## 2. 분산 학습 환경 변수 오류

### 질문
로컬에서 단일 GPU로 학습 시 아래 오류가 발생합니다:
```
ValueError: environment variable RANK expected, but not set
```

SageMaker Training Job에서는 단일 GPU여도 오류가 없었는데 왜 차이가 날까요?

### 원인
- `train.py`가 무조건 `torch.distributed.init_process_group()` 호출
- SageMaker는 `Torchrun()` 설정으로 자동으로 환경 변수 설정
- 로컬 실행 시에는 환경 변수가 없어 오류 발생

### 해결책
**파일:** `book/notebooks/fine-tuning/qwen3/training/src/train.py`

```python
def init_distributed():
    """분산 학습 초기화 - 환경 변수가 없으면 단일 GPU 모드로 동작"""
    if "RANK" in os.environ and "WORLD_SIZE" in os.environ:
        # 분산 학습 모드
        torch.distributed.init_process_group(backend="nccl", timeout=datetime.timedelta(seconds=5400))
        local_rank = int(os.environ["LOCAL_RANK"])
        torch.cuda.set_device(local_rank)
        return local_rank
    else:
        # 단일 GPU 모드
        if torch.cuda.is_available():
            local_rank = 0
            torch.cuda.set_device(local_rank)
            return local_rank
        else:
            return -1

if __name__ == "__main__":
    local_rank = init_distributed()
    
    # 분산 학습 환경에서만 barrier 실행
    if torch.distributed.is_initialized():
        torch.distributed.barrier(device_ids=[local_rank])
```

---

## 3. 파일 경로 이중 중첩 문제

### 질문
학습 실행 시 아래 오류가 발생합니다:
```
FileNotFoundError: Unable to find '/home/ubuntu/.../fine-tuning/qwen3/./fine-tuning/qwen3/local_training_data/train/dataset.json'
```

경로가 이중으로 중첩되어 있습니다.

### 원인
- Notebook에서 상대 경로로 데이터 저장: `./fine-tuning/qwen3/local_training_data`
- 이후 셀에서 `cd ./fine-tuning/qwen3` 실행
- 상대 경로가 중첩되어 잘못된 경로 생성

### 해결책
**절대 경로 사용:**

```python
# 잘못된 방법 (상대 경로)
local_data_dir = "./fine-tuning/qwen3/local_training_data"

# 올바른 방법 (절대 경로)
notebook_dir = os.getcwd()
local_data_dir = os.path.join(notebook_dir, "fine-tuning/qwen3/local_training_data")
```

---

## 4. QLoRA 4bit 양자화 설정

### 질문
QLoRA를 쓴다는 부분이 어디에 설정되어 있나요?

### 답변
**파일:** `book/notebooks/fine-tuning/qwen3/training/src/train.py` (Lines 263-269)

```python
bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,                      # 4bit 양자화 활성화
    bnb_4bit_use_double_quant=True,         # 이중 양자화 (메모리 절약)
    bnb_4bit_quant_type="nf4",              # NormalFloat4 사용
    bnb_4bit_compute_dtype=torch_dtype,     # 계산 시 dtype (bf16/fp16)
    **bnb_config_params
)
```

**QLoRA의 핵심 구성:**
1. **4bit 양자화:** `load_in_4bit=True`
2. **NF4 타입:** `bnb_4bit_quant_type="nf4"` - 정규분포에 최적화
3. **이중 양자화:** `bnb_4bit_use_double_quant=True` - 양자화 상수도 양자화
4. **Mixed precision 계산:** `bnb_4bit_compute_dtype` - bf16/fp16으로 계산

---

## 5. BitsAndBytes 버전 오류

### 질문
```
ImportError: Using 'bitsandbytes' 4-bit quantization requires bitsandbytes>=0.46.1
```

### 원인
- `requirements.txt`에 `bitsandbytes==0.45.1` 지정
- 최신 `transformers==4.53.0`은 `bitsandbytes>=0.46.1` 요구

### 해결책
```diff
- bitsandbytes==0.45.1
+ bitsandbytes>=0.46.1
```

---

## 6. BFloat16 + AMP Scaler 호환성 문제

### 질문
아래 오류가 발생합니다:
```
NotImplementedError: "_amp_foreach_non_finite_check_and_unscale_cuda" not implemented for 'BFloat16'
```

현재 파인튜닝 기법이 4비트 양자화인가요? 왜 이 에러가 나죠?

### 원인
- YAML에 `fp16: true` 설정 → PyTorch AMP scaler 활성화
- QLoRA의 4bit 양자화는 BFloat16으로 계산 (`bnb_4bit_compute_dtype`)
- PyTorch AMP scaler는 BFloat16을 지원하지 않음

**기술적 배경:**
- QLoRA는 4bit로 저장하지만, 계산은 bf16/fp16로 수행
- `fp16: true`는 전체 학습에 AMP scaler 적용
- AMP scaler의 gradient scaling은 bf16 미지원

### 해결책
```yaml
# 잘못된 설정
fp16: true
bf16: false

# 올바른 설정
fp16: false
bf16: true  # QLoRA 4bit 양자화와 호환
```

---

## 7. Flash Attention 2 설치 문제

### 질문
```
ImportError: FlashAttention2 has been toggled on, but it cannot be used due to the following error: 
the package for FlashAttention2 doesn't seem to be installed
```

이유를 설명해 주세요.

### 원인
- `train.py`가 `bf16: true` 시 자동으로 Flash Attention 2 활성화
- `flash-attn` 패키지는 별도 설치 필요 (CUDA 개발 도구 + 컴파일 15-30분)
- 프로토타이핑 환경에서는 불필요한 복잡도

### Flash Attention 2란?
**성능 최적화 기법:**
- 표준 Attention: O(N²) 메모리 사용
- Flash Attention 2: O(N) 메모리 사용
- 속도: 2-4배 향상, 메모리: 5-20배 절약

**설치의 어려움:**
- CUDA 개발 툴킷 필요
- 소스 컴파일 (15-30분)
- 실패 가능성 높음

### 해결책
**파일:** `book/notebooks/fine-tuning/qwen3/training/src/train.py` (Line 228)

```python
if training_args.bf16:
    print("bf16 enabled (flash_attention_2 disabled for compatibility)")
    torch_dtype = torch.bfloat16
    model_configs = {
        # "attn_implementation": "flash_attention_2",  # 비활성화
        "torch_dtype": torch_dtype,
    }
```

**대안:**
- 프로토타이핑: Flash Attention 없이 진행
- 프로덕션: 별도 설치 후 활성화

---

## 8. vLLM KV Cache 메모리 부족 오류

### 질문
vLLM 기동 중 아래 에러가 발생합니다. LoRA 모델은 4bit 양자화를 수행했는데 이를 사용하지 않았기 때문일까요?

```
ValueError: To serve at least one request with the models's max seq len (262144), 
(36.0 GiB KV cache is needed, which is larger than the available KV cache memory (8.93 GiB). 
Based on the available memory, the estimated maximum model length is 64992.
```

### 원인 분석

**1. 4bit 양자화와는 무관:**
- 로컬 학습 시: QLoRA (4bit 양자화) 사용
- vLLM 서빙 시: **베이스 모델을 bf16으로 로드**
- LoRA 어댑터는 가중치만 저장, vLLM이 bf16 베이스에 적용
- 이는 정상적인 설계 (성능과 메모리 효율의 균형)

**2. 실제 원인 - max_model_len 미설정:**
- Qwen3 모델의 기본 최대 컨텍스트: **262,144 토큰** (256K)
- 필요 KV cache: 36.0 GiB
- A10 24GB에서 사용 가능: 8.93 GiB
- A10에서 지원 가능한 최대 길이: 64,992 토큰

### 해결책

```bash
# 잘못된 명령어 (max-model-len 미지정)
vllm serve Qwen/Qwen3-4B-Instruct-2507 \
    --enable-lora \
    --dtype bfloat16 \
    --port 8000

# 올바른 명령어
vllm serve Qwen/Qwen3-4B-Instruct-2507 \
    --enable-lora \
    --max-model-len 8192 \  # 명시적 지정 필수!
    --dtype bfloat16 \
    --port 8000
```

**GPU별 권장 max-model-len:**
- A10 24GB: `8192` (권장) ~ `16384`
- V100 32GB: `16384` ~ `32768`
- A100 40GB: `32768` ~ `65536`

### 메모리 계산

KV cache 메모리 사용량은 컨텍스트 길이에 비례:

```
KV cache 크기 = batch_size × seq_len × num_layers × hidden_dim × 2 (K,V) × dtype_size
```

**예시 (Qwen3-4B, bf16):**
- 256K 토큰: 36 GiB
- 64K 토큰: 9 GiB
- 16K 토큰: 2.25 GiB
- 8K 토큰: 1.125 GiB

---

## 9. 의료 vs 금융 데이터 학습 시간 차이

### 질문
`finance_training_data`로 학습하면 금방 끝나는데, `local_training_data`(의료)로는 몇 배 더 오래 걸립니다. 왜 차이가 날까요? 학습 데이터 수는 990개로 동일합니다.

### 분석 결과

**샘플당 평균 텍스트 길이:**
- 의료 데이터: **1,361 문자** (약 2,041 토큰)
- 금융 데이터: **93 문자** (약 139 토큰)
- **비율: 의료가 금융보다 14.7배 더 김**

**실제 샘플 비교:**

```python
# 의료 데이터 예시 (ChuGyouk/medical-o1-reasoning-SFT-Ko)
{
  "user": "68세 남성이 4주간의 요통을 주소로...",
  "assistant": "자, 여기서 무슨 일이 일어나고 있는지 생각해 봅시다. 68세 남성이 한 달 정도 꽤 성가신 요통을 겪고 있습니다... [1,745자의 상세한 추론 과정]"
}

# 금융 데이터 예시 (mssongit/KorfinQA)
{
  "user": "2017년 종료된 총 유동 자산은 총 선순위 및 후순위 부채의 몇 퍼센트였는가?",
  "assistant": "10억 단위로 2017년 12월 31일은 33.3달러이다;"  # 32자
}
```

### 학습 시간 계산

```
총 학습 시간 ∝ 토큰 수 × 샘플 수

의료: 2,041 토큰 × 900 샘플 = 1,836,900 토큰
금융:   139 토큰 × 900 샘플 =   125,100 토큰

비율: 약 14.7배
```

### 왜 이런 차이가 발생하나?

**1. 데이터셋 특성:**
- **의료 데이터:** "Complex Chain of Thought" 포함
  - 진단 과정을 단계별로 설명
  - 여러 가능성을 검토하는 긴 추론
  - 평균 1,361자의 상세한 응답

- **금융 데이터:** 숫자 계산 결과만 제공
  - 간단한 숫자 답변
  - 평균 93자의 짧은 응답

**2. 계산 복잡도:**
- Attention 메커니즘: O(N²) 복잡도
- 긴 시퀀스일수록 계산량 기하급수적 증가
- Gradient accumulation, checkpointing도 더 많은 시간 소요

**3. GPU 메모리 사용:**
- `max_seq_length=4096` 설정
- 의료 데이터는 긴 시퀀스를 최대한 활용
- 금융 데이터는 짧은 시퀀스로 빠른 처리

### 결론
샘플 수가 동일해도 **각 샘플의 텍스트 길이**가 학습 시간을 결정합니다. 의료 데이터는 평균 14.7배 더 긴 텍스트를 학습하므로, 학습 시간도 비례하여 증가합니다.

---

---

## 10. 한국어 금융 학습 데이터셋 추천

### 질문
현재 `mssongit/KorfinQA` 데이터셋으로 금융 파인튜닝을 진행 중인데, 더 좋은 품질의 다른 한국어 금융 학습 데이터셋은 없나요?

### HuggingFace에서 찾은 한국어 금융 데이터셋

#### 1. **KFTC-MLP/finance_korean_QA_w_rp_text** ⭐ 추천
- **URL:** https://huggingface.co/datasets/KFTC-MLP/finance_korean_QA_w_rp_text
- **소유자:** KFTC-MLP (한국금융결제원 ML 프로젝트)
- **샘플 수:** 10K-100K (약 91.8K)
- **크기:** 616 MB
- **형식:** Parquet, Q&A with reference passage
- **특징:**
  - ✅ 질문-답변-참고문서 구조 (RAG에 최적)
  - ✅ 공신력 있는 기관 제공
  - ✅ 대규모 샘플 (KorfinQA 100개 vs 91.8K)
  - ⚠️ Gated dataset (로그인 + 약관 동의 필요)
  
**사용법:**
```python
from datasets import load_dataset

# 먼저 HuggingFace에서 로그인 및 약관 동의 필요
dataset = load_dataset("KFTC-MLP/finance_korean_QA_w_rp_text")
```

**데이터 구조 (추정):**
```python
{
    "question": "금융 질문 (한국어)",
    "answer": "답변 텍스트",
    "reference_passage": "참고 문서/문맥"
}
```

#### 2. **nmixx-fin/synthetic_financial_report_korean**
- **URL:** https://huggingface.co/datasets/nmixx-fin/synthetic_financial_report_korean
- **샘플 수:** 20,846개
- **크기:** 11.1 MB
- **형식:** 금융 보고서/시황 텍스트 (Q&A 아님)
- **특징:**
  - ✅ 대규모 합성 데이터
  - ✅ 풍부한 금융 용어 (KOSPI, KOSDAQ, PMI 등)
  - ✅ 다양한 시장 커버 (한국, 미국, 중국, 유럽)
  - ✅ 24 stars (인기 데이터셋)
  - ❌ Instruction 형식 아님 (보고서 형식)
  
**데이터 구조:**
```python
{
    "text": "금융 시황 보고서 텍스트 (2-2.68K 문자)",
    "category": "시황",
    "source": "synthetic",
    "token_count": 175-1210
}
```

**Instruction 형식으로 변환 필요:**
```python
# 변환 예시
{
    "instruction": "다음 시황 보고서를 요약하세요:",
    "input": "[original text]",
    "output": "[generated summary]"
}
```

#### 3. **ugiugi/korean_financial_corpus**
- **URL:** https://huggingface.co/datasets/ugiugi/korean_financial_corpus
- **샘플 수:** 8,420개
- **형식:** 금융 텍스트 코퍼스
- **특징:**
  - ✅ 7 stars
  - ✅ 일반 금융 NLP 태스크용
  - ❌ Q&A 형식 아님

### 비교 및 추천

| 데이터셋 | 샘플 수 | 형식 | 품질 | 추천도 |
|---------|--------|------|------|--------|
| [KFTC-MLP/finance_korean_QA_w_rp_text](https://huggingface.co/datasets/KFTC-MLP/finance_korean_QA_w_rp_text) | 91.8K | Q&A+참고문서 | 공식기관 | ⭐⭐⭐⭐⭐ |
| [nmixx-fin/synthetic_financial_report_korean](https://huggingface.co/datasets/nmixx-fin/synthetic_financial_report_korean) | 20.8K | 보고서 텍스트 | 합성데이터 | ⭐⭐⭐⭐ |
| [mssongit/KorfinQA](https://huggingface.co/datasets/mssongit/KorfinQA) (현재 사용) | 100 | Q&A | 짧은답변 | ⭐⭐ |
| [ugiugi/korean_financial_corpus](https://huggingface.co/datasets/ugiugi/korean_financial_corpus) | 8.4K | 코퍼스 | 일반 | ⭐⭐⭐ |

### 최종 추천

**1순위: KFTC-MLP/finance_korean_QA_w_rp_text**
- 이유:
  - 🎯 **샘플 수 918배 증가** (100 → 91,800)
  - 🎯 **Q&A 형식** - 즉시 instruction tuning 가능
  - 🎯 **참고문서 포함** - 더 풍부한 컨텍스트
  - 🎯 **공신력** - 한국금융결제원 제공

**2순위: nmixx-fin/synthetic_financial_report_korean + 변환**
- 이유:
  - 📊 208배 샘플 증가
  - 📊 풍부한 금융 용어
  - ⚠️ Instruction 형식으로 변환 필요
  - ⚠️ 합성 데이터 (실제 데이터 아님)

### 현재 KorfinQA 문제점

**mssongit/KorfinQA 데이터셋의 한계:**
- ❌ **샘플 수 너무 적음**: 100개 (학습에 부족)
- ❌ **답변이 너무 짧음**: 평균 93자 (32-100자)
- ❌ **추론 과정 없음**: 숫자 결과만 제공
- ❌ **학습 시간 너무 짧음**: 의료 데이터 대비 1/14.7

**예시 비교:**
```python
# KorfinQA (현재)
{
    "question": "2017년 종료된 총 유동 자산은 총 선순위 및 후순위 부채의 몇 퍼센트였는가?",
    "answer": "10억 단위로 2017년 12월 31일은 33.3달러이다;"  # 32자
}

# KFTC-MLP (권장) - 추정 구조
{
    "question": "2023년 상반기 금융시장 동향과 주요 이슈는?",
    "answer": "[200-500자의 상세한 분석과 설명]",
    "reference_passage": "[관련 금융 보고서 발췌]"
}
```

### 실행 방법

**KFTC-MLP 데이터셋 사용:**
```python
from datasets import load_dataset

# 1. HuggingFace에서 로그인
# 2. https://huggingface.co/datasets/KFTC-MLP/finance_korean_QA_w_rp_text
#    방문하여 약관 동의

# 3. 데이터셋 로드
dataset = load_dataset("KFTC-MLP/finance_korean_QA_w_rp_text")

# 4. 메시지 형식으로 변환
def convert_to_messages(sample):
    sample["messages"] = [
        {"role": "system", "content": "당신은 금융 전문가입니다. 주어진 참고 자료를 바탕으로 정확하게 답변하세요."},
        {"role": "user", "content": sample["question"]},
        {"role": "assistant", "content": sample["answer"]},
    ]
    return sample

train_dataset = dataset["train"].map(convert_to_messages)
```

### 결론
현재 사용 중인 `mssongit/KorfinQA` (100 샘플)는 프로토타입용으로는 적합하지만, 실제 파인튜닝에는 **KFTC-MLP/finance_korean_QA_w_rp_text** (91.8K 샘플)를 사용하는 것을 강력히 권장합니다.

---

## 추가 질문이 있으시면 이 문서에 계속 추가됩니다.
