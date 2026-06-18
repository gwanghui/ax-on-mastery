# RecursiveCharacterTextSplitter 동작 원리

## 핵심 아이디어

**"재귀적으로 점점 더 작은 구분자를 시도"** 하는 splitter입니다.

## 전체 흐름 (2단계)

### Step 1: 재귀 분할 (`_split_text`)

기본 separator: `["\n\n", "\n", " ", ""]`

1. 텍스트에 존재하는 **가장 큰 구분자**를 선택하여 split
2. 각 조각이 `chunk_size`보다 작으면 → good_splits 버퍼에 쌓기
3. `chunk_size`보다 크면 → **다음 구분자**로 재귀 분할
4. 쌓인 good_splits를 Step 2(`_merge_splits`)로 병합

### Step 2: 병합과 Overlap (`_merge_splits`)

작은 조각들을 `chunk_size`에 맞게 합치면서, 청크 간 overlap을 만듭니다.

> **중요**: Overlap은 조각의 중간을 자르지 않습니다. 항상 **조각 단위 통째로** 남기거나 제거합니다.

## 구체적인 예시

```
chunk_size=20, chunk_overlap=8, separator=" "(길이 1)
splits = [A(5), B(7), C(6), D(5)]
예: A="Hello", B="Beautiful", C="World!", D="Sunny"
```

### 청크1 만들기

```
A(5) 추가 → current_doc=[A],     total = 5
B(7) 추가 → current_doc=[A,B],   total = 5 + 1(sep) + 7 = 13
C(6) 추가 → current_doc=[A,B,C], total = 13 + 1(sep) + 6 = 20  ← OK
```

### D 추가 시 — chunk_size 초과

```
D(5) 추가하면? → 20 + 1(sep) + 5 = 26 > 20  ← 초과!
```

**① 청크1 저장**: `"Hello Beautiful World!"`

**② Overlap 처리** — 앞에서부터 조각 단위로 pop:

```
current_doc=[A(5), B(7), C(6)], total=20

pop A → total = 20 - 5 - 1(sep) = 14    14 > 8 → 계속
pop B → total = 14 - 7 - 1(sep) = 6      6 ≤ 8 → 멈춤!

남은 것: current_doc=[C(6)], total=6
```

**③ D 추가**: `current_doc=[C, D], total = 6 + 1(sep) + 5 = 12`

### 루프 종료 — 남은 것 저장

**청크2 저장**: `"World! Sunny"`

### 최종 결과

```
청크1: "Hello Beautiful World!"    [A, B, C]
청크2: "World! Sunny"              [C, D]

       청크1                 청크2
┌────────────────────┐ ┌────────────┐
│ Hello Beautiful World! │ World! Sunny │
└────────────────────┘ └────────────┘
                  ↑──────↑
               C("World!")가
             조각 통째로 겹침
```

## 핵심 포인트

| 항목 | 설명 |
|------|------|
| **분할** | 큰 구분자부터 시도, 안 되면 작은 구분자로 재귀 |
| **병합** | 작은 조각들을 chunk_size까지 합침 |
| **Overlap 단위** | 글자가 아닌 **조각 단위 통째로** 남기거나 제거 |
| **Overlap = 0** | 마지막 남은 조각이 chunk_overlap보다 크면 전부 제거되어 발생 |
