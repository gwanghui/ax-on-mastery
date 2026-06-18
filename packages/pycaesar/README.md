# pycaesar

AX on Mastery (Samsung SDS GenAI Platform) Python 클라이언트 라이브러리

## 설치

```bash
pip install pycaesar
```

개발 모드 설치 (이 저장소에서):
```bash
cd packages/pycaesar
pip install -e ".[dev]"
```

## 빠른 시작

### 클라이언트 생성

```python
from pycaesar import CaesarClient

# CloudFormation 스택에서 자동으로 엔드포인트 정보 조회
client = CaesarClient(
    username="user@example.com",
    password="your-password",
    aws_profile="genai-general",      # AWS 프로필 (선택)
    stack_name="AxOnMasteryStack",     # 기본값
    region="ap-northeast-2",           # 기본값
)
```

### 채팅

```python
# 동기 방식 (응답 완료 대기)
response = client.chat("안녕하세요, AWS에 대해 알려주세요.")
print(response.content)

# 스트리밍 방식 (토큰 단위 출력)
for token in client.chat_stream("서울의 날씨는 어때?"):
    print(token, end="", flush=True)
print()
```

### RAG 모드 채팅

```python
# 워크스페이스 지정하여 RAG 모드로 채팅
response = client.chat(
    "이 문서에서 보안 관련 내용을 요약해줘",
    workspace_id="ws-abc123",
)
print(response.content)
```

### 모델 및 워크스페이스 조회

```python
# 사용 가능한 모델 목록
models = client.list_models()
for m in models:
    print(f"{m.provider}/{m.name} (RAG: {m.rag_supported})")

# 워크스페이스 목록
workspaces = client.list_workspaces()
for ws in workspaces:
    print(f"{ws.name} ({ws.engine}) - docs: {ws.documents}")
```

### 시맨틱 검색

```python
result = client.semantic_search(
    workspace_id="ws-abc123",
    query="AWS 보안 모범 사례",
)
for item in result.items:
    print(f"[{item.score:.3f}] {item.title}: {item.content[:100]}...")
```

### 문서 관리

```python
# 텍스트 문서 추가
client.add_text_document(
    workspace_id="ws-abc123",
    title="AWS 소개",
    content="Amazon Web Services(AWS)는 클라우드 컴퓨팅 플랫폼입니다...",
)

# Q&A 문서 추가
client.add_qna_document(
    workspace_id="ws-abc123",
    question="AWS란 무엇인가요?",
    answer="AWS는 Amazon의 클라우드 서비스 플랫폼입니다.",
)

# 웹사이트 크롤링
client.add_website(
    workspace_id="ws-abc123",
    address="https://docs.aws.amazon.com/",
    follow_links=True,
    limit=50,
)
```

### 직접 GraphQL 쿼리

```python
# 래핑되지 않은 API에 직접 접근
result = client.execute_graphql(
    query="query { checkHealth }",
)
```

## 주요 파라미터

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| `model` | Claude Sonnet 4.5 | 사용할 LLM 모델 |
| `provider` | `bedrock` | 모델 제공자 |
| `workspace_id` | `None` | RAG 워크스페이스 ID |
| `streaming` | `True` | 스트리밍 사용 여부 |
| `max_tokens` | `2000` | 최대 생성 토큰 수 |
| `temperature` | `0.7` | 샘플링 온도 |
| `top_p` | `0.9` | Top-p 샘플링 |
| `timeout` | `120` | WebSocket 타임아웃 (초) |

## 패키지 구조

```text
pycaesar/
├── pyproject.toml
├── README.md
├── src/pycaesar/
│   ├── __init__.py              # 패키지 진입점
│   ├── client.py                # CaesarClient - 통합 클라이언트 (메인 인터페이스)
│   ├── auth.py                  # Cognito 인증 + CloudFormation 자동 설정 조회
│   ├── graphql.py               # GraphQL HTTP 요청 처리
│   ├── websocket.py             # AppSync WebSocket 구독 (실시간 스트리밍)
│   ├── chat.py                  # Chat API (sendQuery + 응답 수신)
│   ├── rag.py                   # RAG API (workspace, document, search, session)
│   ├── models.py                # Pydantic 데이터 모델 (GraphQL 타입 매핑)
│   └── exceptions.py            # 예외 클래스 정의
└── tests/
```

### 모듈별 역할

| 모듈 | 설명 |
|------|------|
| `client.py` | `CaesarClient` 통합 클래스. 채팅, RAG, 세션, 모델 조회 등 모든 기능을 하나의 인터페이스로 제공 |
| `auth.py` | `CognitoAuth` - JWT 토큰 획득/자동 갱신. `resolve_stack_config()` - CloudFormation에서 엔드포인트 자동 조회 |
| `graphql.py` | `GraphQLClient` - AppSync HTTP 엔드포인트에 GraphQL query/mutation 전송 |
| `websocket.py` | `AppSyncWebSocket` - AppSync 실시간 WebSocket 구독. 스트리밍 토큰 수신 처리 |
| `chat.py` | `ChatAPI` - `sendQuery` mutation 전송 + WebSocket 구독으로 응답 수집 (동기/스트리밍) |
| `rag.py` | `RagAPI` - 워크스페이스/문서/시맨틱검색/세션/애플리케이션 등 RAG 관련 GraphQL 연산 |
| `models.py` | `ChatRequest`, `Workspace`, `Model`, `SemanticSearchResult` 등 Pydantic 데이터 모델 |
| `exceptions.py` | `CaesarError`, `AuthenticationError`, `GraphQLError`, `WebSocketError` 등 예외 |

## 의존성

- `boto3` - AWS SDK (Cognito 인증, CloudFormation 스택 조회)
- `requests` - GraphQL HTTP 요청
- `websockets` - AppSync WebSocket 구독
- `pydantic` - 데이터 모델 검증
