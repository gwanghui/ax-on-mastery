# RAG-X Chunker - Metadata Management

## 메타데이터 의미 정리

| 필드 | 의미 | 추적 방식 | 구현 위치 |
|------|------|----------|-----------|
| `item_idx` | 청크의 **마지막 블록** 인덱스 | 매 블록마다 업데이트 (piece 추가 후) | `ragx_chunker.py:633` |
| `section_text` | 섹션 헤더 텍스트 (문서 구조 컨텍스트) | None일 때만 설정, 이후 유지 | `ragx_chunker.py:611-612` |
| `section_item_idx` | 섹션 헤더의 item_idx (섹션 시작 위치) | None일 때만 설정, 이후 유지 (flush 후 재설정) | `ragx_chunker.py:613-614, 637-638` |
| `page_start` | 청크의 첫 페이지 번호 | None일 때만 설정 (flush 후 현재 블록으로 재설정) | `ragx_chunker.py:603-604, 626-627` |
| `page_end` | 청크의 마지막 페이지 번호 | 매 블록마다 업데이트 | `ragx_chunker.py:605-606` |
| `source_item_idxs` | 청크에 포함된 모든 블록의 인덱스 배열 | 매 블록마다 추가 | `ragx_chunker.py:607` |
| `content_type` | 블록 컨텐츠 타입 (text, table, image 등) | 매 블록마다 업데이트 | `ragx_chunker.py:617` |

## 핵심 설계 원칙

### 1. 위치 추적 (Position Tracking)
- **`item_idx`**, **`page_end`**: 매 블록마다 업데이트
- 목적: 청크의 **끝 위치**를 정확히 추적

### 2. 컨텍스트 유지 (Context Preservation)
- **`section_text`**, **`section_item_idx`**: 처음 설정 후 유지
- 목적: 청크의 **의미적 소속**(어느 섹션에 속하는지) 유지

### 3. 범위 추적 (Range Tracking)
- **`page_start`**, **`page_end`**: 청크가 포함하는 **페이지 범위** 추적
- `page_start`: 청크의 첫 번째 블록 페이지
- `page_end`: 청크의 마지막 블록 페이지

### 4. Flush 후 복원 (Post-Flush Recovery)
- Flush 발생 시 메타데이터가 reset될 수 있음
- Page 정보와 section 정보는 다음 블록 처리 시 적절히 복원/재설정

## 주요 동작 시나리오

### 시나리오 1: 일반 케이스 (여러 블록 → 하나의 청크)

**입력**:
```json
[
  {"text": "Block A", "item_idx": 10, "page_idx": 1, "section_item_idx": 5},
  {"text": "Block B", "item_idx": 11, "page_idx": 1, "section_item_idx": 5},
  {"text": "Block C", "item_idx": 12, "page_idx": 2, "section_item_idx": 5}
]
```

**결과** (하나의 청크):
```python
{
  "text": "Block A\nBlock B\nBlock C",
  "metadata": {
    "item_idx": 12,              # 마지막 블록 (Block C)
    "section_item_idx": 5,       # 첫 설정값 유지
    "page_start": 1,             # 첫 블록의 페이지
    "page_end": 2,               # 마지막 블록의 페이지
    "source_item_idxs": [10, 11, 12]
  }
}
```

### 시나리오 2: Flush 케이스 (짧은 헤더 + 큰 컨텐츠)

**입력**:
```json
[
  {"text": "REFERENCES ", "text_level": 1, "item_idx": 100, "section_item_idx": 100, "page_idx": 7},
  {"text": "[Large 3000-char content]", "item_idx": 101, "section_item_idx": 100, "page_idx": 7}
]
```

**처리 과정** (chunk_size=2000, chunk_overlap=300):

1. **Block 1 처리**:
   - Buffer: "REFERENCES " (15자)
   - Metadata: item_idx=100, section_item_idx=100, page=7

2. **Block 2 처리 시작**:
   - Check: len(buf) + len(piece) > 2000? → YES
   - **First Flush**: Chunk 1 생성
   - Reset: 모든 메타데이터 → None
   - **Page 복원**: start_page=7, end_page=7 (라인 626-627)

3. **Block 2 추가**:
   - Buffer: Large content (3000자)
   - **Metadata 재설정** (라인 633, 637-638):
     - item_idx = 101
     - section_item_idx = 100 (None이므로 재설정됨)

4. **Second Flush**: Chunk 2 생성

**결과**:

**Chunk 1 (Header)**:
```python
{
  "text": "REFERENCES ",
  "metadata": {
    "item_idx": 100,
    "section_item_idx": 100,
    "page_start": 7,
    "page_end": 7
  }
}
```

**Chunk 2 (Content)**:
```python
{
  "text": "[Large content...]",
  "metadata": {
    "item_idx": 101,
    "section_item_idx": 100,  # Block 2의 section_item_idx로 재설정됨
    "page_start": 7,          # Flush 후 복원됨
    "page_end": 7
  }
}
```

### 시나리오 3: Overlap 케이스 (buf > chunk_overlap)

**처리** (라인 557-564):
- Overlap 영역 유지: `buf = buf[-chunk_overlap:]`
- 메타데이터 **유지**:
  - `start_page = end_page` (이전 페이지 정보 유지)
  - `item_idx`, `section_text`, `section_item_idx` 모두 유지
- 다음 블록 추가 시:
  - `item_idx` 업데이트 (새 블록 값)
  - `page_end` 업데이트 (새 블록 페이지)

## 구현 세부사항

### 메타데이터 업데이트 타이밍

#### Phase 1: Flush 전 (Before Flush)
**위치**: 라인 609-618

```python
# section 정보: None일 때만 설정 (컨텍스트 유지)
if section_text is None:
    section_text = section_text_from_block
if section_item_idx is None:
    section_item_idx = section_item_idx_from_block

# content_type: 매번 업데이트
content_type = content_type_from_block
```

#### Phase 2: Piece 추가 후 (After Adding to Buffer)
**위치**: 라인 631-639

```python
# item_idx: 항상 업데이트 (마지막 블록 추적)
item_idx = item_idx_from_block

# section_item_idx: None일 때만 업데이트 (flush 후 reset된 경우)
if section_item_idx is None:
    section_item_idx = section_item_idx_from_block
```

### Flush 후 처리

#### First Flush (Before Adding Piece)
**위치**: 라인 621-627

```python
if len(buf) + len(piece) > chunk_size:
    chunk = create_chunk()
    if chunk:
        yield chunk
    # Page 정보 복원 (이미 604-606에서 소비되었으므로)
    start_page = page
    end_page = page
```

#### Second Flush (After Adding Piece)
**위치**: 라인 641-651

```python
if len(buf) >= chunk_size:
    chunk = create_chunk()
    if chunk:
        yield chunk
    # 모든 메타데이터 reset (다음 블록이 설정)
    content_type = None
    item_idx = None
    section_text = None
    section_item_idx = None
```

## 문제 해결 이력

### Issue 1: Overlap 처리 시 메타데이터 누락
- **문제**: Overlap이 chunk_overlap보다 작을 때 메타데이터가 None으로 reset
- **해결**: 메타데이터를 다음 블록 처리 시 재설정하도록 수정

### Issue 2: item_idx가 첫 번째 블록 값 사용
- **문제**: 버퍼가 비었을 때만 item_idx 설정 → 첫 블록 값만 캡처
- **해결**: piece 추가 **후** 매번 item_idx 업데이트 → 마지막 블록 값 사용

### Issue 3: page_start/page_end가 None
- **문제**: Flush 전에 page 정보가 소비되어 flush 후 None으로 설정
- **해결**: First flush 후 현재 블록의 page로 복원 (라인 626-627)

### Issue 4: section_item_idx가 None
- **문제**: Flush 후 reset되고 재설정 로직 없음
- **해결**: Piece 추가 후 None일 때 재설정 로직 추가 (라인 637-638)

## 테스트 권장사항

### 테스트 케이스 1: 다중 블록 단일 청크
- 여러 작은 블록이 하나의 청크로 병합
- `item_idx`가 마지막 블록 값인지 확인

### 테스트 케이스 2: 짧은 헤더 + 큰 컨텐츠
- REFERENCES 섹션 같은 짧은 헤더 + 긴 내용
- 두 번째 청크의 메타데이터가 None이 아닌지 확인

### 테스트 케이스 3: Overlap 시나리오
- chunk_overlap > 청크 크기
- Overlap 청크의 메타데이터 유지 확인

### 테스트 케이스 4: 페이지 경계
- 블록이 여러 페이지에 걸쳐 있는 경우
- `page_start` ≠ `page_end` 확인

## 참고사항

- 모든 메타데이터 업데이트는 `nonlocal` 변수를 통해 관리됨
- `create_chunk()` 함수는 현재 nonlocal 변수 값을 스냅샷으로 저장
- Overlap 처리는 메타데이터 유지 여부를 결정하는 중요한 분기점
- `source_item_idxs`는 디버깅 및 추적 목적으로 모든 기여 블록 기록
