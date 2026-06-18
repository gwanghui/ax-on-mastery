# langchain-caesar

AX on Mastery (Samsung SDS GenAI Platform) LangChain 통합 패키지

## 설치

```bash
pip install langchain-caesar
```

개발 모드 설치 (이 저장소에서):
```bash
cd packages/pycaesar && pip install -e .
cd ../langchain-caesar && pip install -e ".[dev]"
```

## 빠른 시작

### ChatModel 사용

```python
from pycaesar import CaesarClient
from langchain_caesar import CaesarChatModel

# pycaesar 클라이언트 생성 (AWS Profile 사용)
client = CaesarClient(
    username="user@example.com",
    password="your-password",
    aws_profile="genai-general",
)

# 또는 GraphQL 엔드포인트와 Cognito 정보를 직접 지정 (CloudFormation 조회 생략)
client = CaesarClient(
    username="user@example.com",
    password="your-password",
    graphql_endpoint="https://xxxxx.appsync-api.ap-northeast-2.amazonaws.com/graphql",
    user_pool_id="ap-northeast-2_XxxXxxXxx",
    client_id="1a2b3c4d5e6f7g8h9i0j",
)

# LangChain ChatModel로 감싸기
llm = CaesarChatModel(client=client)

# 직접 호출
response = llm.invoke("안녕하세요")
print(response.content)

# 스트리밍
for chunk in llm.stream("서울의 날씨는?"):
    print(chunk.content, end="", flush=True)
```

### LangChain 체인에서 사용

```python
from langchain_core.prompts import ChatPromptTemplate

prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant that speaks Korean."),
    ("human", "{input}"),
])

chain = prompt | llm
result = chain.invoke({"input": "AWS Lambda란 무엇인가요?"})
print(result.content)
```

### Retriever 사용 (RAG)

```python
from langchain_caesar import CaesarRetriever

retriever = CaesarRetriever(
    client=client,
    workspace_id="ws-abc123",
)

# 관련 문서 검색
docs = retriever.invoke("AWS 보안 모범 사례")
for doc in docs:
    print(f"[{doc.metadata['score']:.3f}] {doc.page_content[:100]}...")
```

### RAG 체인 구성

```python
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

template = """다음 문맥을 기반으로 질문에 답변하세요.

문맥:
{context}

질문: {question}
"""
prompt = ChatPromptTemplate.from_template(template)

def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

rag_chain = (
    {"context": retriever | format_docs, "question": RunnablePassthrough()}
    | prompt
    | llm
    | StrOutputParser()
)

answer = rag_chain.invoke("보안 모범 사례는 무엇인가요?")
print(answer)
```

## 모델 파라미터

`CaesarChatModel` 생성 시 다음 파라미터를 설정할 수 있습니다:

| 파라미터 | 기본값 | 설명 |
|---------|--------|------|
| `client` | (필수) | `CaesarClient` 인스턴스 |
| `model_name` | Claude Sonnet 4.5 | 사용할 모델 |
| `provider` | `bedrock` | 모델 제공자 |
| `workspace_id` | `None` | RAG 워크스페이스 |
| `max_tokens` | `2000` | 최대 생성 토큰 |
| `temperature` | `0.7` | 샘플링 온도 |
| `top_p` | `0.9` | Top-p 파라미터 |

## 패키지 구조

```text
langchain-caesar/
├── pyproject.toml
├── README.md
├── src/langchain_caesar/
│   ├── __init__.py              # 패키지 진입점 (CaesarChatModel, CaesarRetriever 공개)
│   ├── chat_model.py            # CaesarChatModel(BaseChatModel) - LLM 채팅 어댑터
│   └── retriever.py             # CaesarRetriever(BaseRetriever) - 시맨틱 검색 어댑터
└── tests/
```

### 모듈별 역할

| 모듈 | 설명 |
|------|------|
| `chat_model.py` | `BaseChatModel` 구현. `invoke()`, `stream()` 등 LangChain 표준 인터페이스 지원. pycaesar의 `chat()`/`chat_stream()` 래핑 |
| `retriever.py` | `BaseRetriever` 구현. pycaesar의 `semantic_search()`를 LangChain `Document` 리스트로 변환 |

## 의존성

- `pycaesar` - AX on Mastery Python 클라이언트 (독립 패키지)
- `langchain-core` - LangChain 핵심 추상화 (BaseChatModel, BaseRetriever 등)
