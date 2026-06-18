* client.chat() - 동기 채팅 동작 확인
* client.chat_stream() - 스트리밍 채팅 동작 확인
* client.list_models() - 198개 모델 조회 성공
* client.list_workspaces() - 워크스페이스 조회 성공
* client.list_sessions() - 세션 21개 조회 성공
* client.list_rag_engines() - RAG 엔진 4개 조회 성공
* CaesarChatModel.invoke() - LangChain invoke 동작 확인
* CaesarChatModel.stream() - LangChain stream 동작 확인

```
packages/
├── pycaesar/                         # 독립 Python 클라이언트
│   ├── pyproject.toml
│   ├── README.md
│   └── src/pycaesar/
│       ├── __init__.py
│       ├── client.py                 # CaesarClient (통합 인터페이스)
│       ├── auth.py                   # Cognito 인증 + CloudFormation 자동 설정
│       ├── graphql.py                # GraphQL HTTP 클라이언트
│       ├── websocket.py              # AppSync WebSocket 구독
│       ├── chat.py                   # 채팅 API (동기 + 스트리밍)
│       ├── rag.py                    # RAG API (workspace, document, search)
│       ├── models.py                 # Pydantic 데이터 모델
│       └── exceptions.py             # 예외 클래스
└── langchain-caesar/                 # LangChain 어댑터
    ├── pyproject.toml
    ├── README.md
    └── src/langchain_caesar/
        ├── __init__.py
        ├── chat_model.py             # BaseChatModel 구현
        └── retriever.py              # BaseRetriever 구현
```