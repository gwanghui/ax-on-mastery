# 커스텀 로딩을 위해 `Surya`를 통한 문서 구조 분석

## 배경
`Surya`는 문서의 레이아웃을 분석하고 구조화하는 도구입니다. 이를 통해 문서 내의 텍스트 블록, 이미지, 표 등을 식별하고 분류할 수 있습니다. `Surya`는 특히 PDF 문서에서 유용하며, OCR(광학 문자 인식) 기능도 포함하고 있어 이미지 기반 문서에서도 텍스트를 추출할 수 있습니다.

아래에서 `Surya`의 설치 및 사용 방법을 단계별로 설명합니다.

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
pip install --upgrade pip
```

### 1.3. `Surya` 의존성 설치

`Poetry`를 사용하여 필요한 의존성을 일괄 설치합니다.

```bash
# Poetry 설치
pip install poetry

# 의존성 설치
poetry install
```

> 📌 (참고)<br>
> 만약 설치 과정 중에 디스크 공간 부족 오류가 발생하면, 아래 명령을 실행하여 Docker 이미지가 사용하는 공간을 삭제하여 디스크 공간을 확보할 수 있습니다.
> ```bash
> /home/ubuntu/ax-on-mastery/scripts/docker-cleanup.sh
> ```

### 1.4. 📌 (참고) `Poetry`에 대하여...

`Poetry`는 Python의 현대적인 의존성 관리 및 패키징 도구입니다. 기존의 `pip`와 `requirements.txt` 조합을 대체하여 더 나은 개발 경험을 제공합니다.

#### 1.4.1. 주요 특징

1. **의존성 관리**
	- `pyproject.toml` 파일을 통한 프로젝트 메타데이터 및 의존성 정의
	- 자동 의존성 해결 (dependency resolution)
	- 개발용 의존성과 운영용 의존성 분리

2. **가상 환경 통합**
	- 가상 환경 자동 생성 및 관리
	- 프로젝트별 격리된 환경 제공

3. **패키지 빌드 및 배포**
	- 표준화된 방식으로 패키지 빌드
	- PyPI 업로드 간소화

#### 1.4.2. 주요 명령어

```bash
# 프로젝트 초기화
poetry init

# 의존성 설치
poetry install

# 패키지 추가
poetry add requests
poetry add --group dev pytest  # 개발용 의존성

# 가상환경에서 명령 실행
poetry run python script.py

# 가상환경 활성화
poetry shell

# 의존성 업데이트
poetry update
```

#### 1.4.3. `pip` 대비 장점

- **의존성 충돌 해결**: 자동으로 호환되는 버전 조합 찾기
- **락 파일**: `poetry.lock`으로 정확한 버전 고정
- **통합 도구**: 가상환경, 의존성, 빌드를 하나로 통합
- **표준화**: PEP 518 기반의 표준화된 설정

`Poetry`는 특히 복잡한 의존성을 가진 프로젝트나 패키지를 개발할 때 매우 유용합니다.

#### 1.4.4. `uv`와의 비교

1. Poetry vs uv 비교

	| 특징 | Poetry | uv |
	|------|--------|-----|
	| **개발사** | Python Poetry | Astral (Ruff 개발팀) |
	| **언어** | Python | Rust |
	| **성능** | 보통 | 매우 빠름 (10-100배) |
	| **설치 속도** | 상대적으로 느림 | 매우 빠름 |
	| **의존성 해결** | 느림 (복잡한 경우) | 매우 빠름 |
	| **가상환경 관리** | ✅ 통합 지원 | ✅ 통합 지원 |
	| **패키지 빌드** | ✅ 지원 | ✅ 지원 |
	| **설정 파일** | `pyproject.toml` | `pyproject.toml` |
	| **락 파일** | `poetry.lock` | `uv.lock` |
	| **성숙도** | 높음 (2018년부터) | 낮음 (2024년) |
	| **생태계 지원** | 광범위 | 빠르게 성장 중 |

2. 주요 차이점

	**(1) 성능**

	```bash
	# Poetry - 의존성 설치
	poetry install  # 30-60초

	# uv - 의존성 설치  
	uv sync        # 1-5초
	```

	**(2) 명령어 비교**

	| 작업 | Poetry | uv |
	|------|--------|-----|
	| 프로젝트 초기화 | `poetry init` | `uv init` |
	| 의존성 설치 | `poetry install` | `uv sync` |
	| 패키지 추가 | `poetry add requests` | `uv add requests` |
	| 개발 의존성 추가 | `poetry add --group dev pytest` | `uv add --dev pytest` |
	| 스크립트 실행 | `poetry run python script.py` | `uv run python script.py` |
	| 가상환경 활성화 | `poetry shell` | `source .venv/bin/activate` |

---

## 2. `Surya Interactive UI` 실행 및 기본 동작 확인

```bash
surya_gui
```

<img src="./images/surya_ui.png" alt="Surya UI" />

> 📌 만약 `8501` 포트에 대한 포트포워딩 설정이 되어 있지 않으면, `VS Code` > `PORTS` 탭에서 `8501` 포트를 수동으로 추가해 주면 됩니다.

### 2.1. `Surya Interactive UI` 주요 기능

1. 분석을 위한 PDF 파일 다운로드

	* `VS Code`에서 아래 파일을 로컬로 다운로드해 둡니다. (마우스 오른쪽 버튼 클릭 후 `Download...`)
		- 파일 이름: `book/notebooks/data/WON기업정기예금_PLM_P010002385_DA001_20250121135656000610.pdf`

2. `Surya Interactive UI`의 `Browse files` 버튼을 클릭하여 위에서 다운로드한 PDF 파일을 업로드 합니다.

	<img src="./images/surya_ui_file_uploaed.png" alt="Surya UI File Uploaded" />

#### 2.1.1. 레이아웃 분석

1. 우선 문서의 레이아웃을 분석해 보겠습니다.

	특히 해당 문서는 다단 구성과 표, 표안의 표 (Nested Table), 직인 이미지 등이 복잡하게 포함되어 있어, 단순 텍스트 추출로는 문서의 구조를 온전히 파악하기 어렵습니다.

	`Run Layout Analysis` 버튼을 클릭하면, `Surya`가 문서의 레이아웃을 분석하여 텍스트 블록, 표, 이미지 등을 식별합니다.

	객체가 식별되면 `<객체 유형>-<고유 번호>-<Confidence></Confidence>` 형태로 각 객체에 레이블이 붙습니다.

	<img src="./images/surya_ui_layout_analysis.png" alt="Surya UI Layout Analysis" />

2. 다음 페이지로 진행하면서 레이아웃 분석이 어떻게 이루어지는지 좀 더 확인해 봅니다.

	<img src="./images/surya_ui_layout_analysis_next_page.png" alt="Surya UI Layout Analysis Next Page" />

	<img src="./images/surya_ui_layout_analysis_next_page_2.png" alt="Surya UI Layout Analysis Next Page 2" />

#### 2.1.2. 텍스트 식별

이번에는 `Run Text Detection` 버튼을 클릭하여 문서 내의 텍스트를 식별해 보겠습니다.

<img src="./images/surya_ui_text_detection.png" alt="Surya UI Text Detection" />

<img src="./images/surya_ui_text_detection_detail.png" alt="Surya UI Text Detection Detail" />

#### 2.1.3. OCR (광학 문자 인식)

이번에는 `OCR` 기능을 사용해 보겠습니다.

1. OCR 기능 테스트를 위한 이미지 스캔 PDF 파일 다운로드
	* `VS Code`에서 아래 파일을 로컬로 다운로드합니다. (마우스 오른쪽 버튼 클릭 후 `Download...`)
		- 파일 이름: `book/notebooks/data/day3_ocr_sample3.pdf`

2. `Surya Interactive UI`의 `Browse files` 버튼을 클릭하여 위에서 다운로드한 PDF 파일을 업로드 합니다.

3. `Run OCR` 버튼을 클릭하여 OCR 기능을 실행합니다.

	* 하단의 `JSON`, `Text Lines (for debugging)` 탭을 클릭하면서 식별된 텍스트를 확인합니다.

	<img src="./images/surya_ui_ocr.png" alt="Surya UI OCR" />

#### 2.1.4. `Surya Interactive UI` 실행 종료

`Surya`를 실행한 `VS Code` 터미널에서 `Ctrl + C`를 눌러 `Surya Interactive UI` 실행을 종료합니다.

---

## 3. `Surya` 라이브러리 사용

`Surya` 라이브러리를 직접 활용한 Python 스크립트를 실행해 보도록 하겠습니다.

### 3.1. `Surya`를 통한 레이아웃 분석

1. `VS Code`애서 새로운 터미널을 열고 아래를 실행합니다.

	> 📌 아래 명령이 완료되기까지 약 1-2분 정도 소요됩니다.

	```bash
	cd /projects/surya
	source .venv/bin/activate && which python && python -m pip show pip
	python detect_layout.py samples/WON-Corporate-Deposit-Term-Product.pdf --images
	```
	<img src="./images/surya_layout_cmd.png" alt="Surya Layout Cmd" />

2. `Jupyter Lab`을 실행하면 `output` 폴더에 분석 결과가 저장된 것을 좀 더 쉽게 확인할 수 있습니다.

	```bash
	jupyter lab
	```

	<img src="./images/surya_layout_jupyter.png" alt="Surya Layout Jupyter" />

### 3.2. `Surya`를 통한 텍스트 라인 감지

유사한 방법으로 `Surya`를 통한 텍스트 추출도 가능합니다.

1. `VS Code`애서 기존에 열려있는 터미널을 사용하거나 새로운 터미널을 열고 아래를 실행합니다.

	> 📌 아래 명령이 완료되기까지 약 1-2분 정도 소요됩니다.

	```bash
	# 아래 명령은 이미 실행한 적이 있다면 생략 가능
	#cd /projects/surya
	#source .venv/bin/activate && which python && python -m pip show pip
	python detect_text.py samples/WON-Corporate-Deposit-Term-Product.pdf --images
	```
	<img src="./images/surya_text_cmd.png" alt="Surya Text Cmd" />

2. `Jupyter Lab` 화면에서 결과를 확인해 봅니다.

	<img src="./images/surya_text_jupyter.png" alt="Surya Text Jupyter" />

### 3.3. `Surya`를 통한 OCR 텍스트 추출

유사한 방법으로 `Surya`를 통한 OCR 텍스트 추출도 가능합니다.

1. `VS Code`애서 기존에 열려있는 터미널을 사용하거나 새로운 터미널을 열고 아래를 실행합니다.

	> 📌 아래 명령이 완료되기까지 약 3~4분 정도 소요됩니다.

	```bash
	# 아래 명령은 이미 실행한 적이 있다면 생략 가능
	#cd /projects/surya
	#source .venv/bin/activate && which python && python -m pip show pip
	python ocr_text.py samples/WON-Corporate-Deposit-Term-Product.pdf --images
	```
	<img src="./images/surya_ocr_cmd.png" alt="Surya OCR Cmd" />

2. `Jupyter Lab` 화면에서 결과를 확인해 봅니다.

	<img src="./images/surya_ocr_jupyter.png" alt="Surya OCR Jupyter" />

---

## 4. `Surya`를 이용하여 PDF 문서를 파싱하고 텍스트를 추출하는 과정 정리

`Surya`를 이용하여 PDF 문서를 파싱하고 텍스트를 추출하려면 `Surya의 OCR 기능`과 `Python API` 또는 `CLI`를 사용할 수 있습니다.

본 과정은 이미지 기반, 또는 스캔된 PDF 등 활용 환경에 따라 간략하게 단계가 나누어집니다.

### 4.1. 기본 파이프라인 개요
- `PDF 문서` 또는 `이미지 파일`을 준비합니다.
- `필요한 언어를 지정`합니다(예: "ko" 또는 "en"). `Surya`는 `90개 이상의 언어`를 지원합니다.
- `Surya`의 `OCR` 기능을 실행하여 텍스트, 레이아웃 정보 등을 추출합니다.
- 결과는 JSON 또는 텍스트 형태로 반환되며, 각 문자/라인별 좌표 정보·텍스트·레이아웃을 포함할 수 있습니다.

### 4.2. Python 예제 코드

```python
from PIL import Image
from surya.ocr import run_ocr
from surya.model.detection.model import load_model as load_det_model, load_processor as load_det_processor
from surya.model.recognition.model import load_model as load_rec_model
from surya.model.recognition.processor import load_processor as load_rec_processor

# PDF 페이지를 이미지로 변환(예시: pdf2image 등 별도 라이브러리 활용)
IMAGE_PATH = "page1.jpg"  # PDF를 이미지로 변환한 파일 경로
image = Image.open(IMAGE_PATH)

# OCR 모델 및 프로세서 로드
langs = ["ko"]  # 추출할 언어 지정
det_processor, det_model = load_det_processor(), load_det_model()
rec_model, rec_processor = load_rec_model(), load_rec_processor()

# OCR 수행
predictions = run_ocr([image], [langs], det_model, det_processor, rec_model, rec_processor)[0]

# 결과에서 텍스트만 추출
line_texts = [line.text for line in list(predictions)[0][1]]

print(line_texts)
```

- 위 예는 PDF를 image로 변환해서 OCR 분석하는 구조입니다.
- 여러 페이지의 PDF를 이미지로 변환한 뒤 pages 배열에 넣어 batch로 분석 가능합니다.

### 4.3. CLI 활용 예시

`Surya`는 커맨드라인에서도 활용 가능합니다:

```bash
surya_ocr input.pdf --langs ko --results_dir results/

```
- `input.pdf`: 분석할 PDF 파일
- `--langs ko`: 한국어 OCR
- `--results_dir`: 결과 저장 폴더 지정.
- 결과는 JSON 형식(텍스트, 박스 정보 등)을 포함합니다.

### 4.4. 레이아웃/읽기 순서 분석

- 아래와 같이 레이아웃, 표, 순서 등 고급 분석도 가능합니다.

```bash
surya_layout input.pdf --output_dir results/
```
- 결과에는 각 페이지별 텍스트/기초 레이아웃/순서 정보가 포함.

### 4.4. 주의사항 및 추가 옵션

- 대용량 PDF는 페이지 범위 지정(`--page_range`) 및 병렬 처리로 성능 최적화 가능.
- 결과 JSON 파싱 및 후처리는 Python에서 추가 처리 가능.

이 모든 절차는 명령어와 공식 샘플 코드를 참고하면 쉽게 구현할 수 있습니다.

---

## 5. `자원 정리`

```bash
deactivate
cd /projects/ 
rm -rf surya
rm -rf ~/.cache/huggingface
rm -rf ~/.cache/datalab
rm -rf ~/.cache/pypoetry
rm -rf ~/.cache/pip
df -h
cd /home/ubuntu/ax-on-mastery
```