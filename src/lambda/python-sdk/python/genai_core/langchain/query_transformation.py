from langchain.prompts import PromptTemplate
from langchain_aws import ChatBedrock
from langchain_community.chat_models import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser
from langchain.callbacks.base import BaseCallbackHandler
from langchain.callbacks.manager import CallbackManager
from typing import Any, Dict, List, Optional
import time
import genai_core.clients

class QueryExpansionCallbackHandler(BaseCallbackHandler):
    def __init__(self) -> None:
        super().__init__()
        self.start_time = None

    def on_chain_start(
            self, serialized: Dict[str, Any], inputs: Dict[str, Any], **kwargs: Any
    ) -> None:
        """체인 시작 시 호출"""
        self.start_time = time.time()
        print("\n🔄 쿼리 확장 시작...")
        print(f"📝 원본 쿼리: {inputs['query']}")
        print(f"🎯 확장 목표 개수: {inputs['number']}\n")

    def on_chain_end(
            self, outputs: Dict[str, Any], **kwargs: Any
    ) -> None:
        """체인 종료 시 호출"""
        duration = time.time() - self.start_time
        print("\n✨ 쿼리 확장 완료")
        print(f"⏱️ 소요 시간: {duration:.2f}초\n")
        if isinstance(outputs, list):
            print("📋 확장된 쿼리 목록:")
            for idx, query in enumerate(outputs, 1):
                print(f"{idx}. {query}")
        print("\n" + "="*50)

    def on_chain_error(
            self, error: Exception, **kwargs: Any
    ) -> None:
        """체인 에러 발생 시 호출"""
        print(f"\n❌ 오류 발생: {str(error)}")

class QueryExpander:
    def __init__(self, prompt: Optional[str] = None, model: str = "gpt-4o-mini", append_original_query: bool = True):
        self.model = model
        self.append_original_query = append_original_query

        # 콜백 핸들러 생성
        self.callback_handler = QueryExpansionCallbackHandler()

        # 기본 프롬프트 템플릿 정의
        if prompt is None:
            prompt = """
You are part of an information system that processes users queries about general or special area like banking services.
You expand a given query into {number} queries that are similar in meaning.
Retain the form of the original query.
Keep the exact meaning of the original query as maximum as possible, and DO NOT induce any new information.

CRITICAL INSTRUCTIONS:
- Return ONLY the expanded queries, each on a separate line
- NO additional text, comments, explanations, or markup characters
- NO phrases like "Let me rephrase", "Standalone question", "Here are", "The expanded queries are"
- NO introductory or concluding statements
- NO numbered lists or bullet points
- Start your response directly with the first expanded query

Structure:
Follow the structure shown below in examples to generate expanded queries.
Examples:
1. Example Query 1: "climate change effects"
Example Expanded Queries: 
impact of climate change
consequences of global warming
effects of environmental changes

2. Example Query 2: "machine learning algorithms"
Example Expanded Queries:
neural networks
clustering
supervised learning
deep learning

Your Task:
Query: "{query}"

Generate {number} expanded queries (one per line, start immediately with the first query):
            """
        # LangChain 컴포넌트 설정
        self.prompt = PromptTemplate(
            template=prompt,
            input_variables=["query", "number"]
        )

        # (2025-05-29) KSH: OPENAI_API_KEY가 설정되어 있지 않으면 Bedrock 모델을 사용하도록 변경
        openai = genai_core.clients.get_openai_client()
        if openai:
            # Temperature를 다소 높여서 다양한 결과를 얻도록 설정
            print(f"✅ OpenAI 모델을 사용하여 쿼리 확장: {model}")
            self.llm = ChatOpenAI(
                model=model,
                temperature=0.7,
                # callbacks=[self.callback_handler]
            )
        else:
            # model = "anthropic.claude-3-5-sonnet-20241022-v2:0"  # Amazon Bedrock 모델
            # model = "anthropic.claude-3-5-haiku-20241022-v1:0"  # Amazon Bedrock 모델
            model = "us.anthropic.claude-haiku-4-5-20251001-v1:0"  # (2026-04-21) Claude 4.x는 temperature OR top_p만 사용 가능
            print(f"✅ Amazon Bedrock Claude 모델을 사용하여 쿼리 확장: {model}")
            bedrock_client = genai_core.clients.get_bedrock_client()
            self.llm = ChatBedrock(
                model=model,
                client=bedrock_client,
                model_kwargs={
                    "temperature": 0.7,
                    "max_tokens": 4096,
                }
            )

        # 파이프라인 정의
        self.chain = (
                self.prompt
                | self.llm
                | StrOutputParser()
                | (lambda x: x.split("\n"))
                | (lambda x: [item.strip().strip('"').strip("'") for item in x])
        )
        # .with_config(callbacks=[self.callback_handler]))  # 체인 전체에 콜백 적용

    def run(self, query: str, number: int = 3) -> List[str]:
        # LLM을 통한 쿼리 확장

        # 실행 시작 콜백
        self.callback_handler.on_chain_start(
            serialized={"name": "QueryExpander"},
            inputs={"query": query, "number": number}
        )

        try:
            # 체인 실행
            expanded_queries = self.chain.invoke({
                "query": query,
                "number": number
            })

            # append_original_query가 True인 경우 원본 쿼리를 결과 리스트의 첫 번째로 추가
            if self.append_original_query:
                result = [query] + [q for q in expanded_queries if q and q.strip().strip('"').strip("'")]
            else:
                result = [q for q in expanded_queries if q and q.strip().strip('"').strip("'")]

            # 실행 완료 콜백
            self.callback_handler.on_chain_end(outputs=result)

            return result

        except Exception as e:
            # 에러 발생 시 콜백
            self.callback_handler.on_chain_error(error=e)
            raise e
