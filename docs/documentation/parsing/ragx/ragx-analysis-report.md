# `build_chunks_from_json_stream` 함수 분석 보고서

## 1. 개요

`build_chunks_from_json_stream`은 문서 파서(MinerU 등)가 추출한 JSON 아이템 리스트를 받아, **섹션 단위로 그룹핑**한 뒤 적절한 크기의 텍스트 청크로 병합/분할하는 **제너레이터 함수**입니다.

- **파일 위치**: `src/lambda/python-sdk/python/genai_core/chunking/chunkers/ragx_chunker.py:683`
- **반환 방식**: `yield` 기반 제너레이터 (메모리 효율적)
- **동기 래퍼**: `build_chunks_from_json` (L866) — 내부적으로 `list(build_chunks_from_json_stream(...))`을 호출

---

## 2. 함수 시그니처

```python
def build_chunks_from_json_stream(
    items: List[Dict[str, Any]],       # 파서가 추출한 JSON 아이템 리스트
    doc_id: str,                        # 문서 ID
    chunk_size: int,                    # 청크 최대 크기 (문자 수)
    chunk_overlap: int,                 # 청크 간 오버랩 (문자 수)
    header_levels: set = None,          # 섹션 헤더로 인식할 레벨 (기본: {1, 2})
    image_summary_map: Dict[str, str] = None,       # 이미지 경로 -> AI 요약 매핑
    img_path_to_s3_url_map: Dict[str, str] = None   # /tmp 경로 -> S3 URL 매핑
):
```

### 주요 파라미터 역할

| 파라미터 | 설명 |
|---------|------|
| `items` | 문서에서 추출된 아이템 리스트. 각 아이템은 `type` (text/table/image), `text`, `text_level`, `page_idx` 등의 필드를 가짐 |
| `chunk_size` | 하나의 청크에 담길 수 있는 최대 문자 수. 이 값을 초과하면 새 청크로 분할 |
| `chunk_overlap` | 인접 청크 간 중복되는 문자 수. 검색 시 문맥 유지를 위함 |
| `header_levels` | 섹션 분할 기준이 되는 헤더 레벨. `{1, 2}`이면 H1, H2에서 섹션이 나뉨 |
| `image_summary_map` | 이미지 경로를 키로, AI가 생성한 이미지 설명을 값으로 가지는 딕셔너리 |
| `img_path_to_s3_url_map` | 로컬 `/tmp` 경로를 S3 URL로 변환하기 위한 매핑 |

---

## 3. 전체 처리 흐름도

```
┌─────────────────────────────────────────────────────────────────┐
│                    입력: items (JSON 아이템 리스트)                │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
              ┌────────────────────────┐
              │  각 아이템에 _idx 부여   │  (L716-717)
              │  (순서 추적용 인덱스)     │
              └────────────┬───────────┘
                           │
                           ▼
              ┌────────────────────────┐
              │  아이템 순회 시작        │  current_section = "ROOT"
              │  section_blocks = []   │
              └────────────┬───────────┘
                           │
                ┌──────────▼──────────┐
                │  아이템 타입 판별     │
                └──┬───┬───┬───┬──────┘
                   │   │   │   │
         ┌─────────┘   │   │   └──────────┐
         ▼             ▼   ▼              ▼
    ┌─────────┐  ┌────────┐ ┌────────┐  ┌──────┐
    │ Section │  │  Text  │ │ Table  │  │Image │
    │ Header  │  │        │ │        │  │      │
    └────┬────┘  └───┬────┘ └───┬────┘  └──┬───┘
         │           │          │           │
         ▼           ▼          ▼           ▼
  ┌────────────┐ ┌────────┐ ┌──────────┐ ┌──────────────┐
  │섹션 분할    │ │텍스트를 │ │HTML 테이블│ │마크다운 형식  │
  │판단 로직   │ │블록으로 │ │→ 텍스트  │ │으로 변환 +   │
  │           │ │추가    │ │변환 후   │ │AI 요약 추가  │
  │           │ │        │ │블록 추가 │ │후 블록 추가   │
  └──┬───┬────┘ └───┬────┘ └───┬──────┘ └──────┬───────┘
     │   │          │          │                │
     │   │          └────┬─────┘────────────────┘
     │   │               │
     │   │               ▼
     │   │    ┌─────────────────────┐
     │   │    │  section_blocks에   │
     │   │    │  블록 누적           │
     │   │    └─────────────────────┘
     │   │
     │   └──────── (스킵 판단: should_skip_section_split)
     │                    │
     │              ┌─────▼─────┐
     │              │ 스킵?     │
     │              │ YES → 헤더│를 일반 텍스트로 추가, 분할 안함
     │              │ NO  → ↓  │
     │              └─────┬─────┘
     │                    │
     ▼                    ▼
┌──────────────────────────────────┐
│  yield from yield_section_chunks │  이전 섹션의 블록들을
│  → pack_blocks_into_chunks_stream│  chunk_size에 맞춰 청크로 변환
│  section_blocks = [] (초기화)    │
└──────────────────────────────────┘
                           │
                           ▼
              ┌────────────────────────┐
              │  모든 아이템 처리 완료   │
              │  마지막 섹션 yield      │  (L863)
              └────────────────────────┘
```

---

## 4. 핵심 로직 상세 분석

### 4.1 섹션 헤더 감지 및 분할 판단 (L734-777)

아이템이 섹션 헤더(`is_section_header`)로 판별되면, 두 가지 경로로 분기합니다:

```python
if is_section_header(it, header_levels=header_levels):
    next_item = items[idx + 1] if idx + 1 < len(items) else None

    if should_skip_section_split(section_blocks, it, next_item, header_levels):
        # 분할 건너뜀: 헤더를 일반 텍스트로 추가
        section_blocks.append({...  "content_type": "text"  ...})
        continue

    # 정상 분할: 이전 섹션 청크 생성 후 새 섹션 시작
    yield from yield_section_chunks()
    section_blocks = []
    current_section = normalize_text(it.get("text", "")) or "ROOT"
```

**`should_skip_section_split`이 True를 반환하는 경우** (L407-465):
1. 현재 섹션에 실질적인 텍스트 콘텐츠가 없음 (헤더만 존재)
2. 다음 아이템이 현재보다 하위 레벨의 섹션 헤더 (예: H1 바로 다음 H2)

이를 통해 **너무 작은 청크 생성을 방지**하고, 상위-하위 헤더가 연속될 때 불필요한 분할을 피합니다.

### 4.2 아이템 타입별 블록 생성

#### Text (L779-790)
```python
if t == "text":
    txt = normalize_text(it.get("text", ""))
    if txt:
        section_blocks.append({
            "content": txt, "content_type": "text", ...
        })
```

#### Table (L792-815)
HTML 테이블 본문을 `html_table_to_text()`로 텍스트로 변환하고, 캡션이 있으면 `[CAPTION]...[/CAPTION]` 태그로 감쌈:
```python
body = it.get("table_body") or ""
table_txt = html_table_to_text(body) if body else ""
table_caption = join_caption(it.get("table_caption"))
combined = f"[CAPTION]{table_caption}[/CAPTION]\n[TABLE]\n{table_txt}\n[/TABLE]"
```

#### Image (L818-857)
이미지는 마크다운 형식으로 변환하며, AI 요약이 있으면 `[IMAGE_SUMMARY]` 태그를 추가:
```python
parts = []
if display_path:
    parts.append(f"![]({display_path})  ")
if img_caption:
    parts.append(img_caption)
if image_summary_map and img_path in image_summary_map:
    parts.append(f"\n[IMAGE_SUMMARY: {ai_summary}]\n")
```

S3 URL 매핑(`img_path_to_s3_url_map`)이 제공되면 로컬 `/tmp` 경로를 S3 URL로 대체합니다.

### 4.3 블록을 청크로 패킹 (`pack_blocks_into_chunks_stream`, L504-656)

`yield_section_chunks()` 내부에서 호출되는 핵심 함수입니다. 섹션 내 블록들을 `chunk_size`에 맞춰 병합/분할합니다:

```
블록들: [B1, B2, B3, B4, B5, ...]
         ├────────────┤  ← chunk_size 이내 → Chunk 1
              overlap ──┤────────────┤       → Chunk 2 (오버랩 포함)
```

**동작 원리**:
1. 버퍼(`buf`)에 블록의 content를 순차적으로 누적
2. `len(buf) + len(piece) > chunk_size`이면 현재 버퍼를 청크로 방출
3. 오버랩 처리: 방출 시 버퍼의 마지막 `chunk_overlap` 문자를 다음 청크의 시작으로 유지
4. 메타데이터 추적: `page_start`, `page_end`, `source_item_idxs`, `section_text` 등

```python
# 오버랩 처리 (create_chunk 내부)
if chunk_overlap > 0 and len(buf) > chunk_overlap:
    buf = buf[-chunk_overlap:]           # 마지막 N 문자 유지
    source_item_idxs = source_item_idxs[-3:]  # 최근 3개 인덱스 유지
```

### 4.4 출력 청크 구조

각 청크는 `Chunk` 데이터클래스로 반환됩니다:

```python
@dataclass
class Chunk:
    text: str                    # 청크 텍스트 본문
    metadata: Dict[str, Any]     # 메타데이터
```

메타데이터 필드:

| 필드 | 설명 |
|------|------|
| `doc_id` | 문서 ID |
| `section` | 소속 섹션 이름 |
| `page_start` / `page_end` | 청크가 포함하는 페이지 범위 |
| `source_item_idxs` | 원본 아이템 인덱스 리스트 |
| `content_type` | 콘텐츠 타입 (text, section_header) |
| `item_idx` | 청크 내 마지막 아이템 인덱스 |
| `section_text` | 섹션 헤더 텍스트 |
| `section_item_idx` | 섹션 헤더의 원본 인덱스 |

---

## 5. 의존성 분석

### 5.1 내부 헬퍼 함수 (같은 파일 내)

```
build_chunks_from_json_stream (L683)
├── is_section_header (L391)            # 아이템이 섹션 헤더인지 판별
├── should_skip_section_split (L407)    # 섹션 분할 건너뛸지 판단
├── normalize_text (L468)              # 텍스트 정규화 (공백, 특수문자 제거)
├── html_table_to_text (L490)          # HTML 테이블 → 텍스트 변환
├── join_caption (L476)                # 캡션 문자열 정규화
├── pack_blocks_into_chunks_stream (L504) # 블록 → 청크 패킹 (제너레이터)
│   ├── normalize_text (L468)
│   └── Chunk (L25)                    # 청크 데이터클래스
└── HEADER_LEVELS (L22)                # 상수: {1, 2}
```

### 5.2 동기 래퍼

```python
# ragx_chunker.py:866
def build_chunks_from_json(items, doc_id, chunk_size, chunk_overlap, ...):
    return list(build_chunks_from_json_stream(...))
```

### 5.3 외부 호출자 (Callers)

#### 1) `RagXChunkingStrategy` (프로덕션 코드)
- **파일**: `src/lambda/python-sdk/python/genai_core/chunking/chunking_strategies/ragx_chunking_strategy.py:340`
- `build_chunks_from_json`을 호출하여 파서 결과를 청킹
- 워크스페이스 설정에서 `chunk_size`, `chunk_overlap`, `header_levels`를 가져옴
- 이미지/테이블 요약 결과를 `image_summary_map`으로 전달

```python
chunks = build_chunks_from_json(
    augmented_content_list,
    content_based_doc_id,
    chunk_size=chunk_size,
    chunk_overlap=chunk_overlap,
    header_levels=header_levels,
    image_summary_map=image_summary_map,
    img_path_to_s3_url_map=img_path_to_s3_url_map
)
```

#### 2) 테스트/예제 코드
- **파일**: `tests/batch-jobs/RAG-X/ragx_parser_processor_example_main.py:612`
- 배치 잡 테스트에서 파서 결과를 직접 청킹하는 예제

#### 3) 교육용 노트북
- **파일**: `book/notebooks/day2_lab5678_ocr_vlm_parsing.ipynb`
- Day 2 실습에서 `build_chunks_from_json`을 직접 호출하여 청킹 결과를 확인

### 5.4 전체 호출 체인

```
[문서 업로드/수집]
       │
       ▼
[RagXParseResult]  ←── MinerU 파서 등이 생성
       │
       ▼
[RagXChunkingStrategy.chunk()]  (ragx_chunking_strategy.py)
       │
       ├── separate_content()          → 텍스트/멀티모달 분리
       ├── 이미지/테이블 AI 요약 (병렬)  → image_summary_map 생성
       │
       ├── build_chunks_from_json()    → 텍스트 기반 청크 생성
       │       └── build_chunks_from_json_stream()  ← 본 분석 대상
       │               ├── 섹션 단위 그룹핑
       │               └── pack_blocks_into_chunks_stream()
       │
       ├── build_chunks_from_multimodal_summaries()  → 멀티모달 청크 생성
       │
       └── chunks (텍스트 + 멀티모달) → 벡터 스토어에 저장
```

---

## 6. 설계 특징 요약

| 특징 | 설명 |
|------|------|
| **제너레이터 패턴** | `yield` 기반으로 대용량 문서에서도 메모리 효율적 처리 |
| **섹션 기반 그룹핑** | 헤더 레벨을 기준으로 논리적 섹션 단위로 청크를 구분 |
| **스마트 분할 스킵** | 내용 없는 섹션이나 연속 하위 헤더에서 불필요한 분할 방지 |
| **멀티모달 통합** | 이미지/테이블을 텍스트로 변환하여 동일 청크 파이프라인에서 처리 |
| **오버랩 지원** | 인접 청크 간 문맥 연속성을 위한 텍스트 오버랩 |
| **풍부한 메타데이터** | 페이지 범위, 섹션 정보, 원본 인덱스 등 검색 시 활용 가능한 메타데이터 포함 |
