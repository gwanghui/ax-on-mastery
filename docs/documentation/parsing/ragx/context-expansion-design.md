# RAG-X 섹션 기반 컨텍스트 확장 설계 문서

**작성일**: 2026-04-19
**상태**: 구현 완료
**브랜치**: `feature/expose-section-metadata-to-frontend` (→ 별도 브랜치로 분리 가능)

---

## 1. 개요

RAG-X 워크스페이스에서 검색된 청크가 속한 섹션의 전체 맥락을 제공하기 위해, `section_item_idx` 기반으로 동일 섹션의 청크들을 합쳐 **확장 청크**를 생성하는 기능.

프론트엔드 Config Dialog에 Toggle 옵션을 추가하고, 활성화 시 Retriever 레벨에서 검색 후 후처리로 동작한다.

## 2. 접근 방식

**Retriever 레벨 확장 (방식 A)** 을 채택.

- `WorkspaceRetriever._get_relevant_documents()` 내부에서 후처리
- 검색 로직(`query.py`)과 어댑터(`base.py`) 수정 최소화
- 기존 cross-encoder, RRF 등 후처리 로직에 영향 없음

## 3. 프론트엔드

### 3.1 변경 파일

| 파일 | 변경 내용 |
|------|-----------|
| `types.ts` | `ChatBotConfiguration`에 `expandContextIfSupported: boolean`, `expandContextMaxChars: number` 추가 |
| `config-dialog.tsx` | Toggle + 숫자 Input (Toggle 꺼지면 Input 비활성화) |
| `llm-config-dialog.tsx` | 멀티챗용 동일 Toggle + Input |
| `translation.json` (ko) | `expand-context-if-supported-label/expand-context-if-supported`, `expand-context-max-chars-label` |
| `translation.json` (en) | `expand-context-if-supported-label/expand-context-if-supported`, `expand-context-max-chars-label` |
| `chat-input-panel.tsx` | API 호출 시 `expandContextIfSupported`, `expandContextMaxChars` 전달 |
| `chat.tsx`, `multi-chat.tsx` | 초기값 설정 및 API 호출 파라미터 전달 |

### 3.2 기본값

- `expandContextIfSupported`: `false` (비활성)
- `expandContextMaxChars`: `8000` (확장 청크 최대 크기, Toggle 꺼지면 Input 비활성화)

## 4. 백엔드 옵션 전달

기존 `use_semantic_search` / `applyGuardrailsIfConfigured` 패턴과 동일.

| 레이어 | 파일 | 변경 내용 |
|--------|------|-----------|
| Entry point | `index.py` | `data`에서 `expandContextIfSupported`, `expandContextMaxChars` 추출, `model.run()` kwargs 전달 |
| Adapter | `base.py` | `run()` → `run_with_chain_v2()` → `create_retrieval_chain_with_options()` 3단계 kwargs 전달 |
| Retriever | `workspace_retriever.py` | `expand_context: bool = False`, `expand_context_max_chars: Optional[int] = None` 추가 |

- 프론트엔드: camelCase (`expandContextIfSupported`, `expandContextMaxChars`)
- 백엔드 내부: snake_case (`expand_context`, `expand_context_max_chars`)
- Retriever에서 workspace의 `parsing_strategy`를 조회하여 `ragx`가 아니면 옵션 무시
- `expand_context_max_chars`가 전달되지 않으면 `DEFAULT_EXPANDED_CHUNK_MAX_CHARS = 8000` 사용

## 5. 핵심 로직 — Retriever 내 컨텍스트 확장

### 5.1 전체 흐름

```
기존 검색 → 청크 리스트 반환
         ↓ (expand_context=True && parsing_strategy="ragx")
섹션 청크 목록 구축 (중복 제거)
         ↓
OpenSearch 추가 쿼리 (section_item_idx 기준)
         ↓
원본 중심 양방향 확장 → 확장 청크 생성
         ↓
기준값(10,000자) 초과 시 확장 중단
         ↓
최종 Document 리스트 반환
```

### 5.2 섹션 청크 목록 구축

검색된 각 Document에 대해:
- `item_idx == section_item_idx` → 이미 섹션 청크 → `section_item_idx`를 set에 추가
- `item_idx != section_item_idx` → 부모 섹션의 `section_item_idx`를 set에 추가
- `(section_item_idx, document_id)` 튜플로 관리하여 중복 제거

### 5.3 OpenSearch 추가 쿼리

각 고유 `section_item_idx` 값에 대해 동일 document 내 청크를 조회:

```python
{
  "query": {
    "bool": {
      "must": [
        {"term": {"metadata.section_item_idx": <값>}},
        {"term": {"document_id": <문서ID>}}
      ]
    }
  },
  "sort": [{"metadata.item_idx": {"order": "asc"}}],
  "size": 200
}
```

- `document_id` 필터로 동일 문서 내 청크만 조회
- `item_idx` 오름차순 정렬로 원본 문서 순서 유지
- 성능 최적화: 여러 `section_item_idx`를 `terms` 쿼리로 한번에 조회 가능

### 5.4 확장 청크 생성 — 원본 중심 양방향 확장

섹션 내 청크들이 `item_idx` 순으로 정렬되어 있을 때:

```
[C0] [C1] [C2] [C3*] [C4] [C5] [C6]
                 ↑ 원본 검색 청크
```

1. 원본 청크(`C3`)를 중심으로 시작
2. 좌우 교대로 한 청크씩 추가: `C2→C4→C1→C5→C0→C6`
3. 추가했을 때 합산 길이가 기준값(기본 **8,000자**, 프론트엔드에서 설정 가능)을 넘는 순간 해당 청크는 추가하지 않고 **중단**
4. 원본 청크는 항상 포함이 보장됨

**동일 섹션에서 여러 원본 청크가 검색된 경우** (예: `C2`, `C5`):

```
[C0] [C1] [C2*] [C3] [C4] [C5*] [C6]
            ↑ 먼저 C2~C5 포함 ↑
       ← 바깥으로 확장 →
```

- 가장 앞의 원본(`C2`)부터 가장 뒤의 원본(`C5`) 사이의 모든 청크를 먼저 포함
- 그 다음 양 끝에서 바깥으로 교대 확장
- 기준값 도달 시 중단

### 5.5 기준값

```python
DEFAULT_EXPANDED_CHUNK_MAX_CHARS = 8000
```

- `workspace_retriever.py` 상단에 기본값 상수로 정의
- 프론트엔드에서 `expandContextMaxChars`로 사용자가 설정 가능
- 프론트엔드 값이 전달되면 우선 사용, 없으면 DEFAULT 적용

### 5.6 함수 구조

`workspace_retriever.py`에 헬퍼 함수 추가:

```
_expand_context_by_section(documents, workspace_id, max_chars=DEFAULT_EXPANDED_CHUNK_MAX_CHARS)
  ├── _collect_section_ids(documents) → Dict[(section_item_idx, document_id), List[Document]]
  ├── _query_section_chunks(workspace_id, section_ids) → Dict[(section_item_idx, document_id), List[hit]]
  └── _build_expanded_chunk(section_hits, original_docs, max_chars) → Document
```

## 6. 최종 출력 및 기존 로직 통합

### 6.1 확장 청크의 Document 변환

| 필드 | 값 |
|------|-----|
| `page_content` | 합쳐진 텍스트 |
| `metadata.chunk_id` | 원본 검색 청크의 `chunk_id` (대표값) |
| `metadata.section_text` | 섹션 헤더 텍스트 |
| `metadata.page_start` | 확장 범위의 최소 `page_start` |
| `metadata.page_end` | 확장 범위의 최대 `page_end` |
| `metadata.score` | 원본 검색 청크의 score |
| `metadata.content_type` | `"text"` |
| `metadata.expanded` | `True` (확장 청크 표시) |
| 나머지 | 원본 검색 청크의 metadata 유지 |

### 6.2 기존 로직과의 관계

- **cross-encoder reranking**: 확장 전 원본 검색 결과에 대해 이미 수행 완료 → 영향 없음
- **RAG-X 포맷팅** (`format_docs_for_ragx_context`): 확장된 Document를 정상 처리 (동일 구조)
- **history_aware_retriever**: Retriever 반환 Document 리스트만 사용 → 투명 동작
- **멀티모달 청크**: 확장 대상은 `content_type="text"` 청크만. 멀티모달(`image`, `table`)은 원본 그대로 최종 리스트에 포함

### 6.3 최종 반환 리스트 구성

```
기존 검색 결과
  ├── text 청크들 → 섹션별 그룹핑 → 확장 청크로 교체
  └── multimodal 청크들 → 그대로 유지
최종 리스트 = 확장된 text 청크들 + 원본 multimodal 청크들
```

## 7. 변경 파일 요약

| # | 파일 | 레이어 | 변경 유형 |
|---|------|--------|-----------|
| 1 | `src/frontend/.../types.ts` | 프론트엔드 | 타입 추가 (`expandContextIfSupported`, `expandContextMaxChars`) |
| 2 | `src/frontend/.../config-dialog.tsx` | 프론트엔드 | Toggle + 숫자 Input UI 추가 |
| 3 | `src/frontend/.../llm-config-dialog.tsx` | 프론트엔드 | 멀티챗용 Toggle + Input 추가 |
| 4 | `src/frontend/.../locales/ko/translation.json` | 프론트엔드 | 번역 키 추가 |
| 5 | `src/frontend/.../locales/en/translation.json` | 프론트엔드 | 번역 키 추가 |
| 6 | `src/frontend/.../chat-input-panel.tsx` | 프론트엔드 | API 호출 파라미터 추가 |
| 7 | `src/frontend/.../chat.tsx` | 프론트엔드 | 초기값 설정 |
| 8 | `src/frontend/.../multi-chat.tsx` | 프론트엔드 | 초기값 + API 호출 파라미터 |
| 9 | `src/lambda/.../index.py` | 백엔드 진입점 | 파라미터 추출 및 전달 |
| 10 | `src/lambda/.../adapters/base/base.py` | 어댑터 | 3단계 kwargs 전달 |
| 11 | `src/lambda/.../workspace_retriever.py` | Retriever | 핵심 확장 로직 구현 |
