"""
langchain-caesar LangChain 체인 예제

사용법:
  1. 환경 변수 설정 또는 아래 값을 직접 수정
  2. pip install -e ../pycaesar && pip install -e ".[dev]"
  3. python simple_caesar_chat_example.py
"""

import os

from pycaesar import CaesarClient
from langchain_caesar import CaesarChatModel
from langchain_core.prompts import ChatPromptTemplate

# --- CaesarClient 생성 (GraphQL 엔드포인트와 Cognito 정보를 직접 지정) ---
client = CaesarClient(
    username=os.environ.get("COGNITO_USERNAME", "user@example.com"),
    password=os.environ.get("COGNITO_PASSWORD", "your-password"),
    graphql_endpoint=os.environ.get(
        "CHATBOT_API_GRAPHQL_API_URL",
        "https://xxxxx.appsync-api.ap-northeast-2.amazonaws.com/graphql",
    ),
    user_pool_id=os.environ.get("AUTHENTICATION_USER_POOL_ID", "ap-northeast-2_XxxXxxXxx"),
    client_id=os.environ.get("AUTHENTICATION_USER_POOL_WEB_CLIENT_ID", "1a2b3c4d5e6f7g8h9i0j"),
)

# --- LangChain ChatModel 래핑 ---
llm = CaesarChatModel(client=client)

# --- LangChain 체인에서 사용 ---
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant that speaks Korean."),
    ("human", "{input}"),
])

chain = prompt | llm

# --- 1) 동기 호출 ---
print("동기적으로 호출합니다. 잠시만 기다려 주세요...")
result = chain.invoke({"input": "AWS Lambda란 무엇인가요?"})
print(result.content)

# --- 2) 스트리밍 호출 ---
print("\n스트리밍으로 호출합니다...")
for chunk in chain.stream({"input": "AWS Lambda란 무엇인가요?"}):
    print(chunk.content, end="", flush=True)
print()  # 줄바꿈
