# genai_core Python SDK

전체 시스템의 핵심 공유 라이브러리. Lambda Layer로 배포 (`/opt/python/genai_core/`).

## Architecture

**Plugin 아키텍처** (Strategy Pattern + 동적 로딩):
- 전략 클래스가 ABC 상속 → Registry가 `pkgutil.iter_modules()` + `inspect.getmembers()`로 자동 발견
- `discover_strategies()` 가 import 시점에 호출되어 자동 등록

## Modules

| 모듈 | 역할 |
|------|------|
| `aurora/` | Aurora pgvector 벡터 스토어 (chunks, query, create, delete) |
| `opensearch/` | OpenSearch 벡터 스토어 (동일 인터페이스) |
| `bedrock_kb/` | Bedrock Knowledge Base 관리/쿼리 |
| `bedrock_agent/` | Bedrock Agent 런타임 통합 |
| `kendra/` | Kendra 검색 서비스 통합 |
| `chunking/` | 문서 청킹 전략 (recursive, semantic, hierarchical, ragx) |
| `parsing/` | 문서 파싱 전략 (default, custom_pdf, ragx) |
| `guardrails/` | 입출력 검증 — Policy Chain + Guardrail Strategy |
| `langchain/` | LangChain 유틸 (히스토리, 리트리버, 쿼리 변환) |
| `embeddings.py` | 임베딩 생성 (멀티 프로바이더, Task 타입별 라우팅) |
| `models.py` | LLM 디스커버리 (Bedrock, OpenAI, Azure, SageMaker) |
| `clients.py` | AWS 서비스 클라이언트 (캐싱 적용) |
| `workspaces.py` | 워크스페이스 CRUD (DynamoDB) |
| `documents.py` | 문서 CRUD + 상태 추적 |
| `registry/` | 모델 어댑터 레지스트리 (정규식 패턴 매칭) |
| `websites/` | 웹 크롤링 + 사이트맵 |
| `auth.py` | Cognito 유저/이메일 추출 |
| `utils/` | comprehend, 파일 삭제, JSON, WebSocket 유틸 |

## Strategy 사용법

```python
# 청킹
from genai_core.chunking.chunking_strategies import get_strategy
strategy = get_strategy("recursive")

# 파싱
from genai_core.parsing.parsing_strategies import get_strategy
parser = get_strategy("default")

# 가드레일
from genai_core.guardrails.guardrail_policies import PolicyChainBuilder, PolicyLoader
from genai_core.guardrails.guardrail_strategies.registry import GuardrailStrategyRegistry
strategy = GuardrailStrategyRegistry.get_strategy("builtin")
```

## 의존성 관리

- `setup.py` 최소 — 실제 의존성은 Lambda Layer에서 관리
- boto3, langchain, openai, guardrails-ai, pydantic, numpy 등
- 설정: Parameter Store (Bedrock 리전), Secrets Manager (API 키)

## Gotchas

- **Strategy 자동 발견 실패**: ABC 상속 오류나 문법 에러가 있으면 조용히 등록 안 됨
- **Embedding Task 타입**: `Task.STORE`, `Task.RETRIEVE` 등에 따라 다른 엔드포인트 라우팅
- **청크 3중 저장**: S3 (원본) + DynamoDB (메타) + 벡터 DB (임베딩)
- **RAG-X 파싱**: `embed_summary=True` 로 문서 요약 임베딩 추가 생성
- **가드레일 우선순위**: 복수 정책 실패 시 최고 우선순위 결과 사용. 비동기 실패=통과, 동기 실패=차단
- **한국어 PII**: 주민번호, 여권, 신용카드, 은행계좌, 건강보험, 운전면허, 휴대폰, 주소 인식기 포함
- **LangSmith 자동 활성화**: Secrets Manager에 키 존재 시 자동 트레이싱 활성화
- **DynamoDB 수동 페이지네이션**: `last_evaluated_key` 기반, 대형 테이블에서 지연 발생 가능
