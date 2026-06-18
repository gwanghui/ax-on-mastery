# `AX on Mastery`가 사용하는 PDF 처리 라이브러리

`AX on Mastery`에서는 PDF 문서에서 텍스트를 추출하기 위해 **Unstructured**, **PDFPlumber**, 그리고 **RAGAnything**을 필요에 따라 활용합니다.
* `Unstructured`: 기본적인 PDF 텍스트 추출
* `PDFPlumber`: 커스텀 레이아웃 분석과 표 추출에 사용
* `RAGAnything`: 멀티모달 PDF 처리 및 고급 레이아웃 분석에 활용

---

## `Unstructured` 기반의 기본 PDF 파싱 전략에서 사용하는 주요 PDF 처리 라이브러리

기본 PDF 파싱 전략에 사용하는 Unstructured 라이브러리는 PDF 처리를 위해 내부적으로 **여러 PDF 라이브러리를 조합**하여 사용합니다:

### 1. **pdfminer.six** (기본)
- Unstructured의 기본 PDF 파싱 엔진
- 텍스트 추출 및 레이아웃 분석에 사용
- 정교한 텍스트 위치 정보 제공

### 2. **PyMuPDF (fitz)**
- 고성능 PDF 처리를 위한 옵션
- 이미지 추출 및 렌더링에 활용
- `hi_res` 전략 사용 시 활성화

### 3. **pdf2image + pytesseract**
- OCR이 필요한 스캔 PDF 처리
- PDF를 이미지로 변환 후 Tesseract OCR 적용
- `ocr_only` 또는 `hi_res` 전략에서 사용

### 4. **pikepdf**
- PDF 메타데이터 추출
- PDF 파일 구조 분석
- 암호화된 PDF 처리

## 전략별 사용 라이브러리

```python
from unstructured.partition.pdf import partition_pdf

# 1. fast 전략 (기본) - pdfminer.six 사용
elements = partition_pdf(
    filename="sample.pdf",
    strategy="fast"  # pdfminer.six 기반
)

# 2. hi_res 전략 - PyMuPDF + Detectron2/YOLOv5
elements = partition_pdf(
    filename="sample.pdf",
    strategy="hi_res",  # 레이아웃 분석 모델 사용
    infer_table_structure=True  # 표 구조 인식
)

# 3. ocr_only 전략 - pdf2image + Tesseract
elements = partition_pdf(
    filename="sample.pdf",
    strategy="ocr_only",  # OCR 전용
    languages=["kor", "eng"]
)
```

## 특징별 라이브러리 매핑

| 기능 | 사용 라이브러리 | 용도 |
|------|----------------|------|
| **텍스트 추출** | pdfminer.six | 기본 텍스트 파싱 |
| **레이아웃 분석** | PyMuPDF | 고해상도 처리 |
| **표 인식** | Detectron2/YOLOv5 | ML 기반 표 감지 |
| **OCR 처리** | Tesseract | 스캔 문서 처리 |
| **이미지 변환** | pdf2image | PDF → 이미지 |
| **메타데이터** | pikepdf | PDF 정보 추출 |

## 설치 예시

````bash
# 기본 설치 (pdfminer.six 포함)
pip install unstructured

# 고급 기능 포함 (PyMuPDF, OCR 등)
pip install "unstructured[pdf]"

# 모든 기능 포함
pip install "unstructured[all-docs]"
````

## 참고사항

Unstructured는 **하이브리드 접근 방식**을 사용하여:
- 먼저 pdfminer.six로 텍스트 추출 시도
- 텍스트 추출 실패 시 OCR로 폴백
- 표나 복잡한 레이아웃은 ML 모델 활용

이러한 다층 접근 방식 덕분에 다양한 PDF 형식을 처리할 수 있습니다.