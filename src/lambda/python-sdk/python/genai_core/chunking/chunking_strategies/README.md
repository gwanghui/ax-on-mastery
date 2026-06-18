# 커스텀 청킹 전략 추가 가이드

이 디렉토리는 문서를 청크로 분할하는 다양한 전략을 구현하기 위한 전략 패턴을 사용합니다. 개발자는 `ChunkingStrategy` 기본 클래스를 상속받아 커스텀 청킹 전략을 추가할 수 있습니다.

## 커스텀 청킹 전략 추가 방법

### 1. 새로운 전략 파일 생성

`chunking_strategies` 디렉토리에 새로운 Python 파일을 생성합니다:

```
genai_core/chunking_strategies/my_custom_strategy.py
```

### 2. ChunkingStrategy 클래스 상속

`base.py`의 `ChunkingStrategy` 클래스를 상속받아 필수 메서드들을 구현합니다:

```python
from typing import List, Dict, Any
from .base import ChunkingStrategy

class MyCustomChunkingStrategy(ChunkingStrategy):
    
    @classmethod
    def get_strategy_name(cls) -> str:
        return "my_custom"
    
    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        return "나만의 커스텀 전략" if locale == "ko" else "My Custom Strategy"
    
    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        return "커스텀 청킹 전략 설명" if locale == "ko" else "Custom chunking strategy description"
    
    @classmethod
    def get_priority(cls) -> int:
        return 10  # 낮은 숫자 = 높은 우선순위
    
    @classmethod
    def get_parameters_spec(cls, locale: str = "ko") -> List[Dict[str, Any]]:
        return [
            {
                "name": "my_param",
                "display_name": "내 파라미터" if locale == "ko" else "My Parameter",
                "type": "int",
                "description": "파라미터 설명" if locale == "ko" else "Parameter description",
                "required": True,
                "show": True,
                "default": "1000",
                "min": 100,
                "max": 10000
            }
        ]
    
    @staticmethod
    def split_text(content: str, **kwargs) -> List[str] | Dict[str, Any]:
        # 커스텀 청킹 로직 구현
        my_param = int(kwargs.get('my_param', 1000))
        
        # 예시: 단순한 길이 기반 분할
        chunks = []
        for i in range(0, len(content), my_param):
            chunks.append(content[i:i + my_param])
        
        return chunks
```

### 3. 자동 등록

파일을 저장하면 `registry.py`의 `discover_strategies()` 함수가 자동으로 새로운 전략을 감지하고 등록합니다. 별도의 등록 과정은 필요하지 않습니다.

## 필수 구현 메서드

### 클래스 메서드
- `get_strategy_name()`: 전략의 고유 이름 반환
- `get_strategy_display_name()`: UI에 표시될 이름 반환
- `get_strategy_description()`: 전략 설명 반환
- `get_priority()`: 표시 우선순위 반환 (낮은 숫자 = 높은 우선순위)
- `get_parameters_spec()`: 전략에서 사용할 파라미터 스펙 반환

### 정적 메서드
- `split_text()`: 실제 텍스트 분할 로직 구현

## 파라미터 스펙 형식

```python
{
    "name": "parameter_name",           # 파라미터 이름
    "display_name": "표시 이름",        # UI 표시 이름
    "type": "int|float|string|boolean", # 파라미터 타입
    "description": "파라미터 설명",      # 설명
    "required": True|False,             # 필수 여부
    "show": True|False,                 # UI 표시 여부
    "default": "기본값",                # 기본값 (문자열로 설정)
    "min": 최소값,                      # 숫자 타입의 최소값
    "max": 최대값                       # 숫자 타입의 최대값
}
```

## 고급 기능

### 커스텀 저장 로직

기본 저장 로직을 오버라이드하려면 `store_chunks()` 메서드를 구현합니다:

```python
@classmethod
def store_chunks(cls, replace, workspace, document, document_sub_id, chunks, chunk_complements, path=None):
    # 커스텀 저장 로직 구현
    pass
```

### 계층적 청킹

계층적 구조의 청크를 반환하려면 `split_text()`에서 딕셔너리를 반환합니다:

```python
return {
    "parent_chunks": [...],
    "child_chunks_by_parent": {...},
    "child_to_parent_map": {...}
}
```

## 기존 전략 참고

- `recursive.py`: 재귀적 문자 분할
- `semantic.py`: 의미 기반 분할  
- `hierarchical.py`: 계층적 분할

이 파일들을 참고하여 커스텀 전략을 구현하세요.