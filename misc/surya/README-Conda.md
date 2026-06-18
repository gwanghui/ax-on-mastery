# 커스텀 로딩을 위해 `Surya`를 통한 문서 구조 분석

## 배경
`Surya`는 문서의 레이아웃을 분석하고 구조화하는 도구입니다. 이를 통해 문서 내의 텍스트 블록, 이미지, 표 등을 식별하고 분류할 수 있습니다. `Surya`는 특히 PDF 문서에서 유용하며, OCR(광학 문자 인식) 기능도 포함하고 있어 이미지 기반 문서에서도 텍스트를 추출할 수 있습니다.

아래에서 `Surya`의 설치 및 사용 방법을 단계별로 설명합니다.

`Conda`를 사용하는 이유는 중요한 의존성인 `PyTorch`의 설치를 용이하게 하기 위함입니다. `PyTorch`는 다양한 버전과 빌드 옵션이 존재하므로, `Conda`를 통해 환경을 관리하는 것이 충돌을 방지하는 데 도움이 됩니다.

특히 `2.3.0` 버전부터 `PyTorch`는 `Intel` 기반의 `Mac` 지원을 중지하였으므로 이 경우를 위해 아래에 기술된 바와 같이 `Conda`를 통한 설치를 권장합니다.

---

## 1. `Suray` 설치

### 1.1. `Surya` 소스 클론

```bash
cd /projects
git clone https://github.com/shkim4u/surya.git
cd surya
```

### 1.2. 가상 환경 생성 및 활성화

#### 1.2.1. `venv`를 사용한 가상 환경 생성 및 활성화

```bash
python -m venv .venv
source .venv/bin/activate
which python
```

#### 1.2.2. (옵션) `Conda` 가상 환경 생성 및 활성화

> 📕 (참고)<br>
> * (`인텔 기반 MacOS에서 PyTorch 지원 종료 필독 사항`) https://pytroubles.com/en/posts/id21-install-pytorch-on-macos-resolve-no-matching-distribution-found-on-intel-pip-2-x-via-conda
> * https://pytorch.org/get-started/locally/

아래는 `Conda`가 시스템에 설치되어 있을 경우 `Conda` 가상 환경을 구성하는 예시입니다.

특히 `Intel CPU 기반 MacOS`에서 `PyTorch 버전 2.3` 이상을 설치하기 위해 필요한 구성이므로 `Linux`나 `Windows`에서는 일반 가상 환경 설정 이후에 `Poetry`로 의존성을 설치하는 것을 권장합니다 (이후 설명).

`Surya`

```bash
conda create -y -n surya-py311 python=3.12.12
conda activate surya-py311
```

### 1.3. `Surya` 의존성 설치

#### 1.3.1. `Poetry`를 사용한 일괄 설치, `Jupyter Lab` 설치 및 실행

```bash
# Poetry 설치
pip install poetry

# 의존성 설치
poetry install

# Jupyter Lab 설치 및 실행
pip install jupyterlab
jupyter lab
```

이후에는 화면에 표시되는 `Jupyter Lab` 환경에 브라우저로 접속하여 실습을 수행할 수 있습니다. 

#### 1.3.2. (옵션) 의존성 개별 설치 (`Conda` 가상 환경)

```bash
# PyTorch 및 torchvision 설치
conda install pytorch torchvision -c pytorch

# PyTorch 설치 확인
python -c "
import torch
x = torch.rand(5, 3)
print(x)
"

# Surya 의존성 설치
pip install surya-ocr
```

---

## 2. `Surya Interactive UI` 실행

```bash
surya_gui
```

---

## 3. `Surya` 사용

### 2.1. `Surya`를 통한 레이아웃 분석

```bash
python detect_layout.py samples/WON-Corporate-Deposit-Term-Product.pdf
```
