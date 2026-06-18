# `Docling`를 통한 문서 파싱

## 배경

`Docling`은 `IBM Research`와 `Linux Foundation AI & Data`로부터 개발된 오픈소스 문서 변환 및 파싱 도구입니다. `다양한 문서 형식 (PDF, DOCX, PPTX, HTML, 이미지 등)`에서 `텍스트`뿐만 아니라 `레이아웃·표 구조·메타데이터`까지 정교하게 추출하여 AI 활용에 최적화된 데이터로 자동 변환합니다.

### 주요 특징
- 단순 `텍스트` 추출뿐 아니라 문서의 `표`, `그림`, `페이지 레이아웃`, `읽기 순서`를 보존해 다양한 형식 (JSON, Markdown, Text 등)으로 내보낼 수 있습니다.
- `OCR`, `TableFormer`, `DocLayNet` 기반 `AI 모델`을 결합해 `이미지`·`비정형 PDF`도 높은 정확도로 구조화합니다.
- `LlamaIndex`, `LangChain` 등 `검색 증강 생성(RAG) 프레임워크`와도 통합되어 다양한 AI 애플리케이션에서 활용됩니다.
- `파이썬 API`와 `CLI(커맨드라인 툴)` 모두 제공되며 설치 및 사용이 매우 간단합니다.

### Contributor (기여자) 정보
- Docling 프로젝트는 IBM Research의 Zurich 'AI for Knowledge' 팀과 전 세계 오픈소스 커뮤니티, 그리고 현재 리눅스 재단 산하 개발자들이 협업해 발전시키고 있습니다.
- 대표적인 인물로는 IBM Research Zurich, Red Hat, InstructLab, Open Foundation AI의 엔지니어 및 오픈소스 커뮤니티가 명시적으로 언급되고 있습니다.

Docling은 문서 분석, AI 이용, RAG 통합 등 최신 인공지능 기반 워크플로우의 핵심 인프라로 빠르게 자리잡고 있습니다.

아래에서 `Docling`의 설치 및 사용 방법을 간단하게 설명합니다.

---

## 1. `Docling` 설치

### 1.1. `Docling` 소스 클론

```bash
cd /projects
git clone https://github.com/shkim4u/docling.git
cd docling
```

### 1.2. 가상 환경 생성 및 활성화

#### 1.2.1. `venv`를 사용한 가상 환경 생성 및 활성화

```bash
python -m venv .venv
source .venv/bin/activate
which python
pip install --upgrade pip
```

### 1.3. `Docling` 의존성 설치

아래 명령을 실행하여 필요한 의존성을 설치합니다.

```bash
pip install docling
```

<img src="./images/docling_install.png" alt="Docling Install" />


> 📌 (참고)<br>
> * `PyTorch`, `HuggingFace`, `Transformers`, `EasyOCR`, `Tesseract`, `NVIDIA` 등 대형 라이브러리가 포함되어 있어 설치에 다소 시간이 걸릴 수 있습니다 (약 5~10분).<br>
> * 만약 설치 과정 중에 디스크 공간 부족 오류가 발생하면, 아래 명령을 실행하여 Docker 이미지가 사용하는 공간을 삭제하여 디스크 공간을 확보할 수 있습니다.<br>
> 	```bash
> 	/home/ubuntu/ax-on-mastery/scripts/docker-cleanup.sh
> 	```

---

## 2. `Docling`을 통한 문서 파싱

### 2.1. 텍스트 기반 PDF 문서 파싱

1. `Docling CLI`로 텍스트 기반 PDF 문서 파싱 실행

	`Docling`은 커맨드라인 툴(CLI)과 파이썬 API를 모두 제공하여 다양한 방식으로 문서 파싱을 지원합니다.

	아래와 같이 `VS Code`의 터미널에서 `Docling CLI`를 통해 동작을 확인해 봅니다.

	예제 파일은 `WON 기업 정기 예금 상품 안내서` PDF 파일을 사용합니다.

	```bash
	docling samples/WON-Corporate-Deposit-Term-Product.pdf --output samples --debug-visualize-layout --debug-visualize-tables
	```

	<img src="./images/docling_parse_sample-1.png" alt="Docling Cmd" />

	`--output` 옵션으로 지정한 `samples` 폴더에 문서 파싱 결과가 저장되며 `debug` 폴더에 시각화 결과가 저장됩니다.

2. `VS Code`애서 새로운 터미널을 열고 아래를 실행하여 `Jupyter Lab`을 설치하고 실행합니다.

	```bash
	cd /projects/docling
	source .venv/bin/activate
	pip install jupyterlab
	jupyter lab
	```

	<img src="./images/docling_jupyter.png" alt="Docling Jupyter" />

3. `Jupyter Lab`에서 `samples` 폴더로 이동하여 `WON-Corporate-Deposit-Term-Product.md` 파일 > 마우스 오른쪽 클릭 > `Open With` > `Markdown Preview`를 선택하여 파싱 결과를 확인합니다.

	* 원본 PDF 문서와 비교해 보면서 `텍스트`, `표`, `이미지`, `레이아웃` 등의 보존 상태와, 특히 읽기 순서 (Reading Order)가 잘 유지되는지 확인해 봅니다.

	<img src="./images/docling_md_preview.png" alt="Docling MD Preview" />

	<img src="./images/docling_md_result.png" alt="Docling MD Result" />

4. `debug/debug_<원본 문서 파일 이름>` 폴더로 이동하여 `레이아웃`과 `테이블` 분석 시각화 결과를 확인합니다.

	<img src="./images/docling_debug_layout.png" alt="Docling Debug Layout" />

	<img src="./images/docling_debug_tables.png" alt="Docling Debug Tables" />

### 2.2. 스캔된 (Scanned) PDF 문서 파싱

1. `Docling CLI`로 스캔된 PDF 문서 파싱 실행

	`Docling`은 `OCR` 기능을 내장하고 있어 이미지 기반, 또는 스캔된 PDF 문서도 높은 정확도로 파싱할 수 있습니다.

	아래와 같이 `VS Code`의 터미널에서 `Docling CLI`를 통해 동작을 확인해 봅니다.

	예제 파일은 스캔된 문서인 `우리카드 사업의 내용` PDF 파일을 사용합니다.

	```bash
	docling samples/day3_ocr_sample3.pdf --output samples --show-layout --force-ocr --ocr-lang ko --verbose --debug-visualize-ocr --debug-visualize-layout --debug-visualize-tables
	```

	<img src="./images/docling_ocr_sample-1.png" alt="Docling Cmd" />

	`--output` 옵션으로 지정한 `samples` 폴더에 문서 파싱 결과가 저장되며 `debug` 폴더에 시각화 결과가 저장됩니다.

2. `Jupyter Lab`에서 `samples` 폴더로 이동하여 `day3_ocr_sample3.md` 파일 > 마우스 오른쪽 클릭 > `Open With` > `Markdown Preview`를 선택하여 파싱 결과를 확인합니다.

	* 스캔된 PDF 문서에서 텍스트, 표, 이미지, 레이아웃 등이 잘 보존되는지, 읽기 순서 (Reading Order)가 잘 유지되는지 확인해 봅니다.

	* 🚨 참고: `Docling`은 기본 `OCR 엔진`으로 `EasyOCR`을 사용합니다. 파싱 결과가 만족스럽지 않을 경우, `Tesseract`와 같은 다른 OCR 엔진을 시도해 볼 수 있으며 네이티브 런타임 라이브러리를 설치해야 할 수도 있습니다. -> 현재 실습 환경과 호환되는 바이너리 라이브러리를 설치하는 과정은 복잡할 수 있으며 이는 생략하도록 합니다.

	<img src="./images/docling_ocr_preview.png" alt="Docling OCR Preview" />

	<img src="./images/docling_ocr_result.png" alt="Docling OCR Result" />

3. `debug/debug_<원본 문서 파일 이름>` 폴더로 이동하여 `OCR 결과 페이지`, `레이아웃`과 `테이블` 분석 시각화 결과를 확인합니다.

	<img src="./images/docling_debug_ocr_page.png" alt="Docling OCR Debug Page" />

	<img src="./images/docling_debug_ocr_layout.png" alt="Docling OCR Debug Layout" />

	<img src="./images/docling_debug_ocr_tables.png" alt="Docling OCR Debug Tables" />

---

## 4. (참고) `LangChain`과 `Docling` 통합

`Docling`은 `LangChain`과도 통합되어 문서 적재, 파싱 및 청킹 과정을 일관성있게 구현할 수 있습니다.

아래는 그 과정을 간략히 정리한 것이며, 보다 자세한 사항은 아래 링크를 참고하시기 바랍니다.

* `Docling RAG with LangChain` 공식 문서: https://docling-project.github.io/docling/examples/rag_langchain

### 4.1. 문서 적재

`DoclingLoader` (`langchain_docling` 패키지에서 제공)를 사용하여 문서를 적재합니다.

```python
from langchain_docling import DoclingLoader
from docling.chunking import HybridChunker

loader = DoclingLoader(
    file_path=FILE_PATH,
    export_type=EXPORT_TYPE,
    chunker=HybridChunker(tokenizer=EMBED_MODEL_ID),
)

docs = loader.load()
```

### 4.2. `Splitter` 설정

익스포트 형식에 따라 적절한 `Splitter`를 설정합니다.

```python
if EXPORT_TYPE == ExportType.DOC_CHUNKS:
    splits = docs
elif EXPORT_TYPE == ExportType.MARKDOWN:
    from langchain_text_splitters import MarkdownHeaderTextSplitter

    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "Header_1"),
            ("##", "Header_2"),
            ("###", "Header_3"),
        ],
    )
    splits = [split for doc in docs for split in splitter.split_text(doc.page_content)]
else:
    raise ValueError(f"Unexpected export type: {EXPORT_TYPE}")
```

### 4.3. 청크 사용

이제 `LangChain`의 `Document` 객체로 변환된 청크를 활용할 수 있으며, `page_content` 값을 임베딩하여 벡터 스토어에 저장할 수 있습니다.

```python
for d in splits[:3]:
    print(f"- {d.page_content=}")
print("...")
```

### 4.4. 임베딩 및 벡터 스토어 저장

📌 (참고) 아래 예시 코드는 `허깅페이스 임베딩 모델`을, 그리고 벡터 스토어로는 `Milvus`를 사용합니다.

```python
import json
from pathlib import Path
from tempfile import mkdtemp

from langchain_huggingface.embeddings import HuggingFaceEmbeddings
from langchain_milvus import Milvus

embedding = HuggingFaceEmbeddings(model_name=EMBED_MODEL_ID)


milvus_uri = str(Path(mkdtemp()) / "docling.db")  # or set as needed
vectorstore = Milvus.from_documents(
    documents=splits,
    embedding=embedding,
    collection_name="docling_demo",
    connection_args={"uri": milvus_uri},
    index_params={"index_type": "FLAT"},
    drop_old=True,
)
```

### 4.5. 벡터 스토어에서 유사 문서 검색

마지막으로 `RAG` 워크플로우에서 벡터 스토어를 활용하여 유사 문서를 검색할 수 있습니다.

```python
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_huggingface import HuggingFaceEndpoint

retriever = vectorstore.as_retriever(search_kwargs={"k": TOP_K})
llm = HuggingFaceEndpoint(
    repo_id=GEN_MODEL_ID,
    huggingfacehub_api_token=HF_TOKEN,
)


def clip_text(text, threshold=100):
    return f"{text[:threshold]}..." if len(text) > threshold else text

question_answer_chain = create_stuff_documents_chain(llm, PROMPT)
rag_chain = create_retrieval_chain(retriever, question_answer_chain)
resp_dict = rag_chain.invoke({"input": QUESTION})

clipped_answer = clip_text(resp_dict["answer"], threshold=200)
print(f"Question:\n{resp_dict['input']}\n\nAnswer:\n{clipped_answer}")
for i, doc in enumerate(resp_dict["context"]):
    print()
    print(f"Source {i + 1}:")
    print(f"  text: {json.dumps(clip_text(doc.page_content, threshold=350))}")
    for key in doc.metadata:
        if key != "pk":
            val = doc.metadata.get(key)
            clipped_val = clip_text(val) if isinstance(val, str) else val
            print(f"  {key}: {clipped_val}")
```

---

## 5. `자원 정리`

```bash
deactivate
cd /projects/
rm -rf docling
rm -rf ~/.cache/huggingface
rm -rf ~/.cache/pip
df -h
cd /home/ubuntu/ax-on-mastery
```