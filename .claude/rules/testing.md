---
paths:
  - "tests/**"
  - "integtests/**"
---

## Testing

- **TS (Jest)**: `tests/` — CDK 구성 단위 테스트 (`*.test.ts`)
- **Python (pytest)**: `tests/` — genai_core SDK, 가드레일, RAG, 보안 테스트 (`conftest.py` 참조)
- **통합 테스트**: `integtests/` — E2E 테스트 (Python)
- Python 테스트 의존성: `tests/requirements.txt`