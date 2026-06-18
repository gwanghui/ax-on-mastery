# Stable Diffusion XL LoRA Fine-tuning 가이드

## 목차
1. [to_out.0 레이어란?](#to_out0-레이어란)
2. [UNet에서 VAE로의 이미지 생성 과정](#unet에서-vae로의-이미지-생성-과정)

---

## to_out.0 레이어란?

### 개요
`to_out.0`은 Stable Diffusion XL의 **UNet 모델에서 어텐션 출력 프로젝션 레이어(Attention Output Projection Layer)**입니다.

### LoRA 타겟 모듈

```python
unet_lora_config = LoraConfig(
    r=args.rank,
    lora_alpha=args.rank,
    init_lora_weights="gaussian",
    target_modules=["to_k", "to_q", "to_v", "to_out.0"],
)
```

### 타겟 모듈 설명

| 모듈 | 역할 |
|------|------|
| `to_q` | Query 프로젝션 레이어 |
| `to_k` | Key 프로젝션 레이어 |
| `to_v` | Value 프로젝션 레이어 |
| `to_out.0` | **어텐션 출력 프로젝션 레이어** |

### to_out.0의 역할

Self-Attention 메커니즘에서:
1. Query, Key, Value가 계산된 후
2. 어텐션 가중치가 적용된 결과를
3. 최종적으로 출력 차원으로 변환하는 선형 변환 레이어

### .0이 붙는 이유

PyTorch의 `Sequential` 컨테이너에서 첫 번째 레이어를 의미합니다.
- `to_out`이 `[Linear, Dropout]` 구조일 때
- `to_out.0`은 첫 번째 Linear 레이어를 가리킴

### LoRA 타겟으로 선택된 이유

- UNet의 어텐션 메커니즘이 이미지 생성에서 가장 중요한 역할
- 적은 파라미터로도 효과적인 도메인 특화 학습 가능
- 메모리 효율적인 파인튜닝 실현

---

## UNet에서 VAE로의 이미지 생성 과정

### 전체 파이프라인

```
텍스트 프롬프트
    ↓
[Text Encoder (CLIP)]
    ↓
텍스트 임베딩
    ↓
[UNet - 반복적 노이즈 제거]
    ↓
정제된 잠재 표현 (Latent Representation)
    ↓
[VAE Decoder] ← 핵심 변환 과정
    ↓
최종 이미지 (픽셀)
```

---

## 1단계: UNet 출력 - 잠재 공간 (Latent Space)

### UNet의 최종 출력

```python
# UNet이 50번의 디노이징 스텝을 거친 후
latent = unet(
    noisy_latent,      # 노이즈가 제거되어가는 잠재 표현
    timestep,          # 현재 스텝
    text_embeds        # 텍스트 조건
).sample

# 출력 형태: [batch_size, 4, height/8, width/8]
# 예: SDXL 1024x1024 이미지 → latent shape: [1, 4, 128, 128]
```

### 잠재 공간의 특징

- **압축된 표현**: 원본 이미지보다 64배(8×8) 작은 공간
- **4개 채널**: RGB가 아닌 추상적인 4차원 특징 벡터
- **의미론적 정보**: 색상, 질감, 구조 등이 압축되어 인코딩됨

---

## 2단계: VAE Decoder - 잠재 공간에서 픽셀 이미지로

### VAE Decoder 구조

```
잠재 표현 [1, 4, 128, 128]
    ↓
┌─────────────────────────────┐
│   VAE Decoder               │
│                             │
│  1. 초기 Conv 레이어         │
│     [4, 128, 128]           │
│          ↓                  │
│  2. ResNet 블록 1           │
│     [512, 128, 128]         │
│          ↓                  │
│  3. Upsampling 1 (×2)       │
│     [512, 256, 256]         │
│          ↓                  │
│  4. ResNet 블록 2           │
│     [256, 256, 256]         │
│          ↓                  │
│  5. Upsampling 2 (×2)       │
│     [256, 512, 512]         │
│          ↓                  │
│  6. ResNet 블록 3           │
│     [128, 512, 512]         │
│          ↓                  │
│  7. Upsampling 3 (×2)       │
│     [128, 1024, 1024]       │
│          ↓                  │
│  8. 최종 Conv (채널 감소)    │
│     [3, 1024, 1024]         │
└─────────────────────────────┘
    ↓
RGB 이미지 [3, 1024, 1024]
```

---

## 단계별 상세 과정

### Step 1: 스케일링

```python
# VAE는 특정 스케일 팩터로 학습되었으므로 역스케일링
latent = latent / vae.config.scaling_factor  # 보통 0.18215
```

### Step 2: 채널 확장

```python
# 초기 Convolution
# 4 channels → 512 channels
x = conv2d(latent)  # [1, 4, 128, 128] → [1, 512, 128, 128]
```

### Step 3: 첫 번째 ResNet 블록

```python
# 고차원 특징 추출
x = resnet_block_1(x)  # 깊은 특징 학습
# 출력: [1, 512, 128, 128]
```

### Step 4: 업샘플링 1 (128→256)

```python
# 공간 해상도 2배 증가
x = upsample(x)  # Nearest neighbor 또는 Bilinear
# [1, 512, 128, 128] → [1, 512, 256, 256]

# 이어서 ResNet 블록으로 디테일 추가
x = resnet_block_2(x)
# 채널 감소: [1, 512, 256, 256] → [1, 256, 256, 256]
```

### Step 5: 업샘플링 2 (256→512)

```python
x = upsample(x)
# [1, 256, 256, 256] → [1, 256, 512, 512]

x = resnet_block_3(x)
# [1, 256, 512, 512] → [1, 128, 512, 512]
```

### Step 6: 업샘플링 3 (512→1024)

```python
x = upsample(x)
# [1, 128, 512, 512] → [1, 128, 1024, 1024]

x = resnet_block_4(x)
# 고주파 디테일 복원
```

### Step 7: 최종 RGB 변환

```python
# 128 channels → 3 channels (RGB)
x = final_conv(x)
# [1, 128, 1024, 1024] → [1, 3, 1024, 1024]

# 정규화 ([-1, 1] → [0, 255])
image = (x + 1) * 127.5
image = image.clamp(0, 255).to(torch.uint8)
```

---

## 실제 코드 예시

### 추론 파이프라인

```python
# fine-tuning/stable-diffusion/code/inference/sdxl/inference.py

def model_fn(model_dir):
    """모델 로딩"""
    vae = AutoencoderKL.from_pretrained(
        model_path,
        subfolder="vae",
        torch_dtype=torch.float16
    )
    # ... UNet, Text Encoder 등도 로딩
    return pipe

def predict_fn(data, pipe):
    """이미지 생성"""
    # 1. UNet으로 latent 생성 (내부적으로 처리)
    latents = pipe(
        prompt=prompt,
        height=height,
        width=width,
        # ...
    )

    # 2. VAE Decoder로 이미지 변환 (파이프라인 내부)
    # pipe 내부에서 자동으로:
    # image = vae.decode(latents).sample

    return images
```

---

## VAE의 핵심 역할

### 왜 VAE를 사용하는가?

#### 1. 메모리 효율성

- 1024×1024×3 이미지 = 3,145,728 값
- 128×128×4 latent = 65,536 값
- **약 48배 메모리 절약**

#### 2. 계산 효율성

- UNet이 작은 latent space에서만 작동
- 디노이징 50번 ≈ 수 초만에 완료

#### 3. 의미론적 압축

- 픽셀 레벨의 노이즈는 제거
- 의미 있는 구조적 정보만 유지

---

## VAE Decoder의 학습

VAE는 Stable Diffusion 학습 전에 **별도로 사전 학습**됩니다:

```python
# VAE 사전 학습 과정

# 1. Encoder: 이미지 → Latent
image [3, 1024, 1024] → latent [4, 128, 128]

# 2. Decoder: Latent → 이미지 복원
latent [4, 128, 128] → reconstructed_image [3, 1024, 1024]

# 3. 손실 계산
loss = MSE(image, reconstructed_image) + KL_divergence(latent, gaussian)
```

학습이 완료된 VAE는 **고정된 상태**로 Stable Diffusion에 사용됩니다.

---

## 성능 비교

| 방식 | 해상도 | 메모리 | 속도 |
|------|--------|--------|------|
| 픽셀 공간 디퓨전 | 1024×1024 | ~24GB | 매우 느림 |
| **Latent 디퓨전 (SDXL)** | **128×128** | **~10GB** | **빠름** |

---

## 요약

```
UNet의 출력 (Latent Space)
[1, 4, 128, 128]
    ↓
VAE Decoder 통과
- 3번의 2배 업샘플링 (128→256→512→1024)
- ResNet 블록으로 디테일 복원
- 채널 변환 (4→512→256→128→3)
    ↓
최종 이미지 (Pixel Space)
[1, 3, 1024, 1024]
```

VAE Decoder는 압축된 잠재 표현을 단계적으로 업샘플링하고 디테일을 복원하여 최종적으로 고해상도 RGB 이미지를 생성합니다.

---

## 참고 자료

- Stable Diffusion XL 논문: [SDXL: Improving Latent Diffusion Models for High-Resolution Image Synthesis](https://arxiv.org/abs/2307.01952)
- VAE 논문: [Auto-Encoding Variational Bayes](https://arxiv.org/abs/1312.6114)
- LoRA 논문: [LoRA: Low-Rank Adaptation of Large Language Models](https://arxiv.org/abs/2106.09685)