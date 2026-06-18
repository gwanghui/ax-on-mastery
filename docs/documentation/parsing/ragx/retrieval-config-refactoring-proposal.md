# Retrieval 파라미터 전달 경로 리팩터링 제안

**작성일**: 2026-04-19
**상태**: 제안 (향후 리팩터링 대상)
**관련**: `feature/expose-section-metadata-to-frontend` 브랜치에서 `expand_context` 전달 누락 버그 2건 발생

---

## 1. 현재 구조의 문제

파라미터가 **4단계에 걸쳐 각각 수동으로 명시적 전달**되고 있다:

```
index.py (추출)
  → model.run(**kwargs)
    → run_with_chain_v2(**kwargs)
      → create_retrieval_chain_with_options(**kwargs)
        → WorkspaceRetriever(expand_context=...)
```

새 옵션을 추가할 때마다 **4곳 모두에 `.get("key", default)`를 반복 추가**해야 하고, 하나라도 빠지면 조용히 기본값으로 폴백된다. `expand_context` 구현 시 실제로 2곳에서 누락이 발생했다.

### 영향받는 파일 및 행

| 단계 | 파일 | 패턴 |
|------|------|------|
| 1 | `index.py:99-100` | `data.get("expandContextIfSupported", False)` |
| 2 | `base.py:1207` | `kwargs.get("expand_context", False)` |
| 3 | `base.py:752` | `kwargs.get("expand_context", False)` |
| 4 | `base.py:492` | `kwargs.get("expand_context", False)` |

## 2. 개선 방안 A: Retrieval Config 데이터 클래스 도입 (추천)

### 핵심 아이디어

Retrieval 관련 옵션들을 하나의 데이터 클래스로 묶어 단일 객체로 전달한다.

### 구현

```python
# adapters/base/types.py (신규 파일)
from dataclasses import dataclass

@dataclass
class RetrievalConfig:
    workspace_id: str
    context_document_limit: int = 3
    use_semantic_search: bool = True
    expand_context: bool = False
    advanced_rag: bool = False
```

### 변경 지점

- `index.py`: `RetrievalConfig` 객체를 생성하여 `model.run()`에 전달
- `base.py`: 중간 레이어에서 객체를 그대로 패스스루
- `WorkspaceRetriever`: `RetrievalConfig`를 받아 필드를 사용

### 장점

- 새 옵션 추가 시 **데이터 클래스에 필드 추가 + index.py에서 설정** 2곳만 수정
- 중간 레이어 수정 불필요
- 타입 안전성 확보
- 기본값이 한 곳에서 관리됨

### 단점

- `base.py`가 이미 1200줄+이므로 별도 파일(`adapters/base/types.py`)에 배치 필요
- 기존 `**kwargs` 패턴과의 호환성 전환 작업 필요

## 3. 개선 방안 B: kwargs 투과 전달 (간단하지만 덜 안전)

### 핵심 아이디어

중간 레이어에서 개별 파라미터를 나열하지 않고 `**kwargs`를 그대로 전달한다.

### 변경 지점

`run_with_chain_v2()` → `create_retrieval_chain_with_options()` 호출 시:

```python
# 현재 (파라미터 나열)
chain, retriever, collector = self.create_retrieval_chain_with_options(
    workspace_id, self.llm, self.get_llm(), system_prompts,
    advanced_rag=kwargs.get("advanced_rag", False),
    use_semantic_search=kwargs.get("use_semantic_search", True),
    context_document_limit=kwargs.get("context_document_limit", 3),
    expand_context=kwargs.get("expand_context", False)
)

# 변경 후 (kwargs 투과)
chain, retriever, collector = self.create_retrieval_chain_with_options(
    workspace_id, self.llm, self.get_llm(), system_prompts, **kwargs
)
```

### 장점

- 수정 범위 최소
- 새 파라미터 추가 시 중간 레이어 수정 불필요

### 단점

- 의도치 않은 kwargs가 하위 레이어로 전파될 수 있음
- 타입 안전성 없음
- 어떤 파라미터가 전달되는지 코드만 봐서는 파악 어려움

## 4. 권장 사항

**방안 A**를 추천한다. `base.py`의 복잡도를 고려하면 명시적 타입이 장기적으로 유지보수에 유리하다. 단기적으로 방안 B를 적용하고 이후 A로 전환하는 점진적 접근도 가능하다.
