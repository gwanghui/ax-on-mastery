from concurrent.futures import ThreadPoolExecutor
import os
import re
from enum import Enum
import logging
import threading
import time
import json
from uuid import UUID

from aws_lambda_powertools import Logger
from langchain.callbacks.base import BaseCallbackHandler
from langchain.chains.conversation.base import ConversationChain
from langchain.chains import ConversationalRetrievalChain
from langchain.chains.retrieval import create_retrieval_chain
from langchain.chains.history_aware_retriever import create_history_aware_retriever
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.memory import ConversationBufferMemory
from langchain.prompts.prompt import PromptTemplate
from langchain.chains.conversational_retrieval.prompts import (
    QA_PROMPT,
    CONDENSE_QUESTION_PROMPT,
)
from langchain.schema.runnable import (
    RunnableMap,
    RunnableLambda
)
from typing import Dict, List, Any, Union, Literal, Callable, Optional

from genai_core.langchain import (
    WorkspaceRetriever,
    SearchResultCollector,
    flatten_and_dedup_docs,
    DynamoDBChatMessageHistory
)
from genai_core.types import ChatbotMode
from genai_core.types import CommonError
from genai_core.clients import get_bedrock_client, get_lambda_client

from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.outputs import LLMResult, ChatGeneration
from langchain_core.messages.ai import AIMessage, AIMessageChunk
from langchain_core.messages.human import HumanMessage
from langchain_aws import ChatBedrockConverse
from genai_core.langchain import (
    QueryExpander
)


def format_docs_for_ragx_context(docs: List[Any]) -> str:
    """
    RAG-X용 컨텍스트 포맷팅: 텍스트 청크와 멀티모달 콘텐츠를 구분하여 포맷팅.

    Args:
        docs: List of LangChain Document objects

    Returns:
        Formatted context string with separated text and multimodal content
    """
    text_chunks = []
    multimodal_refs = []

    for doc in docs:
        metadata = doc.metadata
        content_type = metadata.get("content_type", "text")

        if content_type == "text":
            # 텍스트 청크는 Primary Context로
            text_chunks.append(
                f"[Text Chunk from {metadata.get('title', 'Unknown')}]\n{doc.page_content}\n"
            )
        else:
            # 멀티모달은 Reference Materials로
            multimodal_data = metadata.get("multimodal_data", {})

            if content_type == "image":
                ref = f"[Image Reference from {metadata.get('title', 'Unknown')}]\n"
                ref += f"AI-Generated Summary: {doc.page_content}\n"

                # 원본 이미지 데이터
                if multimodal_data and multimodal_data.get("image_base64"):
                    resized_size = multimodal_data.get("resized_size", "unknown")
                    ref += f"Original Image Data: Available (base64 encoded, {resized_size} bytes)\n"
                    # Vision 모델인 경우 이미지를 직접 전달할 수도 있음
                    # ref += f"Image: {multimodal_data['image_base64'][:100]}...\n"

                multimodal_refs.append(ref)

            elif content_type == "table":
                ref = f"[Table Reference from {metadata.get('title', 'Unknown')}]\n"
                ref += f"AI-Generated Summary: {doc.page_content}\n"

                # 원본 테이블 데이터
                if multimodal_data and multimodal_data.get("table_body"):
                    table_body = multimodal_data["table_body"]
                    # 테이블이 너무 크면 일부만 표시
                    max_table_length = 2000
                    if len(table_body) > max_table_length:
                        ref += f"\nOriginal Table Data (truncated):\n{table_body[:max_table_length]}...\n"
                    else:
                        ref += f"\nOriginal Table Data:\n{table_body}\n"

                multimodal_refs.append(ref)

    # 최종 컨텍스트 구성
    context_parts = []

    if text_chunks:
        context_parts.append("=== Primary Context (Text Chunks) ===\n")
        context_parts.append("These are direct excerpts from documents. Use these as your primary source of truth.\n\n")
        context_parts.append("\n".join(text_chunks))

    if multimodal_refs:
        context_parts.append("\n\n=== Reference Materials (AI-Generated Summaries) ===\n")
        context_parts.append(
            "Note: The following are AI-generated summaries of images and tables. "
            "Use with caution and verify against original data when available. "
            "When answering, mention that these are AI-generated summaries if relevant.\n\n"
        )
        context_parts.append("\n".join(multimodal_refs))

    return "".join(context_parts) if context_parts else "No relevant context found."

import warnings
warnings.filterwarnings("ignore", category=PendingDeprecationWarning)

logger = Logger(__name__)

# (2025-05-25) KSH: RAGAS 평가 수행이나 기타 터미널에서 실행 시 예외 트레이스가 실행 창의 가독성을 방해하므로 로깅 설정을 통해 간결하게 출력합니다.
SUPPRESS_TRACE_BACK = os.getenv("SUPPRESS_TRACE_BACK", "false").lower() == "true"
if SUPPRESS_TRACE_BACK:
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
        level=logging.INFO
    )

class Mode(Enum):
    CHAIN = "chain"


class LLMStartHandler(BaseCallbackHandler):
    def __init__(self, apply_guardrails_if_configured=False):
        super().__init__()
        self.prompts = []
        self.usage = None
        self.apply_guardrails_if_configured = apply_guardrails_if_configured

    # Langchain callbacks
    # https://python.langchain.com/v0.2/docs/concepts/#callbacks
    def on_llm_start(
            self, serialized: Dict[str, Any], prompts: List[str], **kwargs: Any
    ) -> Any:
        for prompt in prompts:
            self.prompts.append(prompt)

        # Send status message.
        try:
            self.send_status_message("💬 모델을 호출하고 있습니다...", append_new_line=True)
        except Exception as e:
            pass

    def on_llm_end(
            self, response: LLMResult, *, run_id, parent_run_id, **kwargs: Any
    ) -> Any:
        generation = response.generations[0][0]  # only one llm request
        if (
                generation is not None
                and isinstance(generation, ChatGeneration)
                and isinstance(generation.message, AIMessage)
        ):
            # In case of rag there could be 2 llm calls.
            if self.usage is None:
                self.usage = {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                }
            self.usage = {
                "input_tokens": self.usage.get("input_tokens", 0)
                                + generation.message.usage_metadata.get("input_tokens", 0),
                "output_tokens": self.usage.get("output_tokens", 0)
                                 + generation.message.usage_metadata.get("output_tokens", 0),
                "total_tokens": self.usage.get("total_tokens", 0)
                                + generation.message.usage_metadata.get("total_tokens", 0),
            }

        if self.apply_guardrails_if_configured:
            try:
                self.send_status_message("\n\n(🔐 모델 응답에 대한 최종 가드레일 검사를 수행하고 있습니다...)", run_id, parent_run_id, append_new_line=True)
            except Exception as e:
                pass

    def send_status_message(self, message: str, run_id: Optional[UUID] = None, parent_run_id: Optional[UUID] = None, append_new_line: bool = False):
        """상태 메시지를 클라이언트로 전송"""
        if hasattr(self, 'on_llm_new_token') and callable(getattr(self, 'on_llm_new_token')):
            try:
                import uuid
                temp_run_id = str(uuid.uuid4()) if run_id is None else str(run_id)
                temp_parent_run_id = str(uuid.uuid4()) if parent_run_id is None else str(parent_run_id)

                # append_new_line이 True이면 개행 문자 추가
                formatted_message = f"{message}\n" if append_new_line else message

                # lambda에서 user_id, session_id는 이미 바인딩되어 있음
                # 따라서 self, token, run_id, chunk, parent_run_id만 전달
                self.on_llm_new_token(
                    formatted_message,   # token 매개변수
                    temp_run_id,            # run_id 매개변수
                    formatted_message,   # chunk 매개변수 (실제 langchain index.py의 on_llm_new_token 메서드에 전달되는 chunk는 샤용되지 않으므로 생략 가능)
                    temp_parent_run_id      # parent_run_id 매개변수
                )
                logger.debug(f"상태 메시지 전송 완료: {message}")
            except Exception as e:
                logger.warning(f"상태 메시지 전송 실패: {message}, 오류: {str(e)}")
        else:
            logger.debug(f"on_llm_new_token 메서드가 없어 상태 메시지를 전송하지 않음: {message}")

class ModelAdapter:
    def __init__(
            self,
            session_id,
            user_id,
            mode=ChatbotMode.CHAIN.value,
            disable_streaming=False,
            model_kwargs={},
            *args,
            **kwargs
    ):
        self.session_id = session_id
        self.user_id = user_id
        self._mode = mode
        self.model_kwargs = model_kwargs
        # Disable streaming since the guardrails are applied after the full response
        # With the exception of Bedrock models
        self.disable_streaming = (
                disable_streaming or self.should_call_apply_bedrock_guardrails()
        )
        self.apply_guardrails_if_configured = kwargs.get("apply_guardrails_if_configured", False)

        self.callback_handler = LLMStartHandler(apply_guardrails_if_configured=self.apply_guardrails_if_configured)
        self.__bind_callbacks()

        self.chat_history = self.get_chat_history()
        self.llm = self.get_llm(model_kwargs)

    def __bind_callbacks(self):
        callback_methods = [method for method in dir(self) if method.startswith("on_")]
        valid_callback_names = [
            attr for attr in dir(self.callback_handler) if attr.startswith("on_")
        ]

        for method in callback_methods:
            if method in valid_callback_names:
                setattr(self.callback_handler, method, getattr(self, method))

    def get_bedrock_guardrails(self) -> dict:
        if "BEDROCK_GUARDRAILS_ID" in os.environ:
            return {
                "guardrailIdentifier": os.environ["BEDROCK_GUARDRAILS_ID"],
                "guardrailVersion": os.environ.get(
                    "BEDROCK_GUARDRAILS_VERSION", "DRAFT"
                ),
            }
        return {}

    def should_call_apply_bedrock_guardrails(self) -> bool:
        guardrails = self.get_bedrock_guardrails()
        return len(guardrails.keys()) > 0

    def apply_bedrock_guardrails(self, source: str, content: str):
        if self.should_call_apply_bedrock_guardrails():
            bedrock = get_bedrock_client()
            guardrails = self.get_bedrock_guardrails()
            response = bedrock.apply_guardrail(
                guardrailIdentifier=guardrails.get("guardrailIdentifier"),
                guardrailVersion=guardrails.get("guardrailVersion"),
                source=source,
                content=[
                    {
                        "text": {
                            "text": content,
                        }
                    },
                ],
            )
            if response.get("action") == "GUARDRAIL_INTERVENED":
                outputs = response.get("outputs")
                return {
                    "sessionId": self.session_id,
                    "type": "text",
                    # This message is the one configured in the
                    # bedrock guardrail settings
                    "content": (
                        response.get("outputs")[0].get("text")
                        if len(outputs) > 0
                        else "I cannot answer this question."
                    ),
                }
        else:
            return None

    def get_internal_guardrails(self) -> dict:
        if "INTERNAL_GUARDRAILS_LAMBDA_FUNCTION_NAME" in os.environ:
            return {
                "internalGuardrailsLambdaFunctionName": os.environ["INTERNAL_GUARDRAILS_LAMBDA_FUNCTION_NAME"],
                "internalGuardrailsLambdaFunctionAlias": os.environ.get(
                    "INTERNAL_GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME", "$LATEST"
                ),
            }
        return {}

    def should_call_apply_internal_guardrails(self) -> bool:
        internal_guardrails = self.get_internal_guardrails()
        return len(internal_guardrails.keys()) > 0


    """
    (2025-09-10) KSH: 내부 (Internal) (Guardrails AI 기반) 가드레일 적용
    내부 가드레일에는 두 종류가 있음
        - 5개의 범주에서 기본적인 기능이 구현된 내장 가드레일 (Built-in 가드레일)
        - 고객이 직접 정의한 커스텀 가드레일 (Custom 가드레일) - 추후 개발 예정
    (권장) Amazon Bedrock 가드레일과 혼용하지 말 것
    """
    def apply_internal_guardrails(self, text: str, context: Union[str, List[str]] = None, source: Literal['INPUT', 'OUTPUT'] = 'OUTPUT', **kwargs):
        if self.should_call_apply_internal_guardrails():
            try:
                internal_guardrails = self.get_internal_guardrails()
                internal_guardrails_lambda_function_name = internal_guardrails.get("internalGuardrailsLambdaFunctionName")
                internal_guardrails_lambda_function_alias = internal_guardrails.get("internalGuardrailsLambdaFunctionAlias")

                if not internal_guardrails_lambda_function_name:
                    print("Internal guardrails Lambda function ARN is not set")
                    return None

                # Lambda 클라이언트 생성
                lambda_client = get_lambda_client()

                # Lambda 함수 호출을 위한 페이로드 구성
                payload = {
                    "text": text,
                    "source": source.lower()
                }

                # 컨텍스트 적용
                if context:
                    if isinstance(context, list):
                        payload["context"] = "\n\n".join(context)
                    else:
                        payload["context"] = context

                # 메타데이터 적용
                if kwargs:
                    # (참고) metadata만 추출하여 전달 -> 현재는 아래처럼 전체 kwargs를 전달
                    # metadata = kwargs.get('metadata', {})
                    # if metadata:
                    #     payload["metadata"] = metadata
                    payload["metadata"] = kwargs

                # 함수 이름: ARN:alias 형태로 구성
                function_name = f"{internal_guardrails_lambda_function_name}:{internal_guardrails_lambda_function_alias}"

                # Lambda 함수 호출
                response = lambda_client.invoke(
                    FunctionName=function_name,
                    InvocationType='RequestResponse',
                    Payload=json.dumps(payload)
                )

                # Lambda 응답 파싱
                # 응답 페이로드
                response_payload = json.loads(response['Payload'].read().decode('utf-8'))
                response_body = response_payload.get('body', '{}')
                # 호출 메타데이터
                response_status_code = response['StatusCode']
                response_executed_version = response['ExecutedVersion']

                # 가드레일의 Passed 여부
                validation_passed = response_body.get('validationPassed', True) # Fail-open
                raw_llm_output = response_body.get('rawLlmOutput', text)
                validated_output = response_body.get('validatedOutput')

                # 검증 결과 Block을 해야하는 경우 (Validation Failed)
                if not validation_passed:
                    logger.info(f"Internal guardrails blocked the contexts: source={source}, text={text}, context={context}, metadata={kwargs}, response_status_code={response_status_code}, response_executed_version={response_executed_version}")
                    return {
                        "sessionId": self.session_id,
                        "type": "text",
                        "validateionPassed": False,
                        "content": validated_output if validated_output else "I cannot answer this question."
                    }

                # 검증 결과 Masking을 해야하는 경우 (Validation Passed + Validated Output이 원본 text와 다름)
                if validated_output and validated_output != text:
                    logger.info(f"Internal guardrails modified the output: source={source}, original_text={text}, validated_output={validated_output}, context={context}, metadata={kwargs}, response_status_code={response_status_code}, response_executed_version={response_executed_version}")
                    return {
                        "sessionId": self.session_id,
                        "type": "text",
                        "validateionPassed": True,
                        "content": validated_output
                    }

                # 가드레일이 개입하지 않은 경우 None 반환 (통과)
                return None

            except Exception as e:
                logger.warning(f"Error calling internal guardrails Lambda function: {str(e)}. Returning None to continue the original process.")
                # 에러 발생 시에도 None 반환하여 원래 프로세스 계속 진행
                return None
        else:
            return None

    def add_files_to_message_history(self, images=[], documents=[], videos=[]):
        # Needs to be implemented per adapter. (For example Bedrock needs to use base64)
        if len(images) > 0 or len(documents) > 0 or len(videos) > 0:
            raise CommonError("Adapter does not support files as a input")
        return

    def get_endpoint(self, model_id):
        clean_name = "SAGEMAKER_ENDPOINT_" + re.sub(r"[\s.\/\-_]", "", model_id).upper()
        if os.getenv(clean_name):
            return os.getenv(clean_name)
        else:
            return model_id

    def get_llm(self, model_kwargs={}):
        raise ValueError("llm must be implemented")

    def get_embeddings_model(self, embeddings):
        raise ValueError("embeddings must be implemented")

    def get_chat_history(self):
        return DynamoDBChatMessageHistory(
            table_name=os.environ["SESSIONS_TABLE_NAME"],
            session_id=self.session_id,
            user_id=self.user_id,
        )

    def get_memory(self, output_key=None, return_messages=False):
        return ConversationBufferMemory(
            memory_key="chat_history",
            chat_memory=self.chat_history,
            return_messages=return_messages,
            output_key=output_key,
        )

    def get_prompt(self, custom_prompt=None):
        template = """The following is a friendly conversation between a human and an AI. If the AI does not know the answer to a question, it truthfully says it does not know.

        Current conversation:
        {chat_history}

        Question: {input}"""  # noqa: E501

        return PromptTemplate.from_template(template)

    def get_condense_question_prompt(self, custom_prompt=None):
        return CONDENSE_QUESTION_PROMPT

    def get_qa_prompt(self, custom_prompt=None):
        return QA_PROMPT

    def generate_image(self, input: dict, files=None):
        raise CommonError("This adapter does not support image generation")

    def generate_video(self, input: dict, files=None):
        raise CommonError("This adapter does not support video generation")

    def format_prompt(self, prompt, messages, files):
        # Needs to be implemented per adapter. (For example Bedrock needs to use base64)
        raise CommonError("Prompt formatting not supported for this adapter")

    """
    (2025-03-17) KSH:
    확장 옵션에 따라 RAG 체인을 생성합니다.
    """
    def create_retrieval_chain_with_options(
            self,
            workspace_id,
            llm,
            llm_without_streaming,
            system_prompts,
            *args,
            **kwargs
    ):
        advanced_rag = kwargs.get('advanced_rag', False)

        # 기본 WorkspaceRetriever 설정
        base_retriever = WorkspaceRetriever(
            workspace_id=workspace_id,
            context_document_limit=kwargs.get('context_document_limit', 3),
            use_semantic_search=kwargs.get("use_semantic_search", True),
            expand_context=kwargs.get("expand_context", False),
            expand_context_max_chars=kwargs.get("expand_context_max_chars", None),
            callback_handler=self.callback_handler
        )
        history_aware_retriever = create_history_aware_retriever(
            llm_without_streaming,
            base_retriever,
            self.get_condense_question_prompt(
                custom_prompt=system_prompts.get("condenseSystemPrompt")
            ),
        ).with_config(callbacks=[self.callback_handler])

        # 디버깅을 위한 로그 추가
        def debug_input(x):
            logger.info(f"Input to history_aware_retriever: {x}")
            logger.info(f"Input type: {type(x)}")
            return x

        def format_for_history_aware_retriever(expanded_queries_and_history):
            expanded_queries = expanded_queries_and_history["expanded_queries"]
            chat_history = expanded_queries_and_history["chat_history"]

            try:
                # 각 쿼리를 100자로 제한하여 표시
                truncated_queries = [query[:100] + "..." if len(query) > 100 else query for query in expanded_queries]
                queries_text = ", ".join([f"'{q}'" for q in truncated_queries])

                # 확장된 쿼리 수와 내용을 포함한 상태 메시지 전송
                self.callback_handler.send_status_message(
                    f"🔄 {len(expanded_queries)}개의 확장된 쿼리로 문서 검색을 시작합니다: {queries_text}",
                    append_new_line=True
                )
            except Exception as e:
                logger.warning(f"Error while sending status message for expanded queries: {str(e)}")


            # 각 쿼리를 history_aware_retriever가 기대하는 형식으로 변환
            return [{
                "input": query,  # history_aware_retriever가 기대하는 키
                "chat_history": chat_history
            } for query in expanded_queries]

            # 검색 결과를 수집하는 함수
        def collect_search_results(docs):
            return collector.collect_documents(docs)

        # 검색 결과 수집기
        collector = SearchResultCollector(base_retriever)

        if advanced_rag:
            # 기본 쿼리 확장 수
            num_query_expansions = kwargs.get('num_query_expansions', 2)
            # 쿼리 확장 모델
            # (주의) OpenAI API 키 설정 필요 (OPENAI_API_KEY)
            query_expansion_model = kwargs.get('query_expansion_model', "gpt-4o-mini")
            query_expander = QueryExpander(model=query_expansion_model)

            # (2025-06-12) KSH: 쿼리 확장 검색 병렬화 로직 MVP 로직
            # def parallel_retrieve(queries):
            #     with ThreadPoolExecutor() as executor:
            #         # 각 쿼리에 대해 history_aware_retriever를 병렬 실행
            #         results = list(executor.map(
            #             lambda q: history_aware_retriever.invoke(q),
            #             queries
            #         ))
            #     return results

            def parallel_retrieve(queries, max_workers=3, max_retries=2):
                """병렬 검색 실행 + 에러 핸들링"""
                def _retry_invoke(query, retries_left):
                    print(f"✅ 질의 실행 (혹은 재시도): {query} (retries left: {retries_left}, thread: {threading.get_ident()})")
                    try:
                        return history_aware_retriever.invoke(query)
                    except Exception as e:
                        if retries_left > 0:
                            # TODO: 지수 백오프 적용
                            time.sleep(1)
                            return _retry_invoke(query, retries_left-1)
                        print(f"🚨 {max_retries} 재시도 후 질의 실패: {str(e)}")
                        return None

                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    # 각 쿼리에 대해 재시도 메커니즘 적용
                    future_results = [
                        executor.submit(_retry_invoke, q, max_retries)
                        for q in queries
                    ]
                    # None 결과 필터링
                    return [f.result() for f in future_results if f.result() is not None]

            def parallel_retrieve_optimized(queries, max_workers=3, max_retries=2):
                """OpenSearch 최적화된 병렬 검색"""

                # 상태 메시지 전송
                self.callback_handler.send_status_message(
                    f"⚡ {len(queries)}개의 쿼리를 병렬로 검색 중입니다...",
                    append_new_line=True
                )

                def _invoke_with_retry(query, retries_left):
                    try:
                        return history_aware_retriever.invoke(query)
                    except Exception as e:
                        if retries_left > 0:
                            time.sleep(0.5 * (max_retries - retries_left + 1))
                            return _invoke_with_retry(query, retries_left - 1)
                        logger.warning(f"검색 실패 after {max_retries} retries: {str(e)}")
                        return []  # None 대신 빈 리스트 반환

                actual_max_workers = min(max_workers, len(queries))

                with ThreadPoolExecutor(max_workers=actual_max_workers) as executor:
                    future_to_query = {
                        executor.submit(_invoke_with_retry, query, max_retries): query
                        for query in queries
                    }

                    results = []
                    completed = 0
                    for future in future_to_query:
                        try:
                            result = future.result(timeout=30)
                            if result:  # None이나 빈 리스트가 아닌 경우에만 추가
                                results.append(result)
                            completed += 1

                            self.callback_handler.send_status_message(
                                f"📊 검색 진행률: {completed}/{len(queries)} 완료",
                                append_new_line=False
                            )
                        except Exception as e:
                            logger.warning(f"Future 실행 실패: {str(e)}")
                            completed += 1

                # 빈 결과 처리: 최소 하나의 빈 리스트라도 반환하여 체인이 계속 진행되도록 함
                if not results:
                    results = [[]]  # 빈 문서 리스트 하나라도 반환

                return results

            # 쿼리 확장 함수 - Explicit 함수로 정의하여 디버깅 시 브레이크포인트 설정 가능
            def _expanded_queries(x):
                # 여기에 브레이크포인트 찍기
                return query_expander.run(
                    query=x["input"],
                    number=num_query_expansions
                )

            # 디버그 용 래퍼 함수
            def debug_wrapper(fn):
                def inner(*args, **kwargs):
                    breakpoint()  # VS Code에서 자동으로 디버거 중단
                    return fn(*args, **kwargs)
                return inner

            # KSH: 심화 과제 2번
            # 아래 코드는 쿼리 확장 모델을 사용하여 쿼리를 확장하는 체인입니다.
            # 체인 구성을 완성해 주세요.
            # (2025-06-12) KSH: 아래 쿼리 확장 체인에서 "history_aware_retriever.map()"은 Langchain의 RunnableEach 기능을 통해 자체적으로 병렬 수행됩니다.
            # 하지만 오픈서치의 ThreadPool Queue, Throttling과 같은 제한으로 인해 완전한 병렬 수행의 효율성을 보장하지 못할 수 있습니다.
            # 추후 오픈서치의 Multi-Search 기능을 활용하여 병렬 검색을 최적화할 수 있습니다. - https://docs.opensearch.org/docs/latest/api-reference/search-apis/multi-search/
            retrieval_chain = (
                    RunnableMap({
                        "expanded_queries": _expanded_queries,
                        "chat_history": lambda x: x.get("chat_history", [])  # chat_history가 없을 경우 빈 리스트 반환
                    })
                    # | debug_input
                    | RunnableLambda(format_for_history_aware_retriever)
                    | RunnableLambda(lambda x: parallel_retrieve_optimized(x, max_workers=4, max_retries=2))
                    # | history_aware_retriever.map()
                    # 아래는 Langchain Runnable Each 병렬 기능을 사용하지 않고 별도의 커스텀 병렬화 로직을 적용합니다.
                    # | RunnableLambda(lambda x: parallel_retrieve(x, max_workers=num_query_expansions + 1, max_retries=3))
                    | RunnableLambda(lambda x: flatten_and_dedup_docs(x, callback_handler=self.callback_handler))
                    | RunnableLambda(collect_search_results)
            )

            # 확장된 쿼리에 의한 LLM 결과의 관련성을 검사하는 체인을 구성할 수도 있으나,
            # 체인이 과하게 복잡해지므로 현재 수준에 구현을 멈춥니다.
            # 만약 쿼리 확장으로 인해 환각 (Hallucination)이 발현될 경우 실습 주피터 노트북 파일
            # (book/notebooks/day5_lab5_advanced_rag.ipynb) 파일을 참조하여 질의 대 답변의 연관성을 계산하여
            # 연관성이 떨어질 경우 답변을 하지 않도록 통제할 수 있습니다.
        else:
            # 기존 검색 체인
            retrieval_chain = (
                RunnableMap({
                    "input": lambda x: x["input"],
                    "chat_history": lambda x: x.get("chat_history", [])  # chat_history 명시적 전달
                })
                | history_aware_retriever
                | RunnableLambda(collect_search_results)
            )

        # QA Chain with custom document formatting for RAG-X
        # RAG-X 파싱 전략인 경우 커스텀 포맷팅 사용
        import genai_core.workspaces
        workspace = genai_core.workspaces.get_workspace(workspace_id)
        parsing_strategy = workspace.get("parsing_strategy", "default")

        if parsing_strategy == "ragx":
            # RAG-X용 document 변환 함수
            def format_docs(docs):
                return format_docs_for_ragx_context(docs)

            # create_stuff_documents_chain과 호환되는 방식으로 커스텀 포맷팅 적용
            from langchain_core.output_parsers import StrOutputParser

            # Document 포맷팅을 포함한 QA chain 생성
            qa_chain = (
                {
                    "context": lambda x: format_docs(x.get("context", [])),
                    "input": lambda x: x.get("input", ""),
                    "chat_history": lambda x: x.get("chat_history", [])  # chat_history 전달
                }
                | self.get_qa_prompt(custom_prompt=system_prompts.get("systemPromptRag"))
                | llm
                | StrOutputParser()
            )
        else:
            # 기존 방식
            qa_chain = create_stuff_documents_chain(
                llm,
                self.get_qa_prompt(custom_prompt=system_prompts.get("systemPromptRag")),
            )

        # 최종 RAG Chain
        rag_chain = create_retrieval_chain(retrieval_chain, qa_chain)

        return rag_chain, base_retriever, collector

    def run_with_chain_v2(
            self,
            user_prompt,
            workspace_id=None,
            images=[],
            sessions_documents=[],
            videos=[],
            user_groups=None,
            system_prompts={},
            *args,
            **kwargs,
    ):
        if not self.llm:
            raise ValueError("llm must be set")

        self.callback_handler.prompts = []
        workspace_documents = []
        retriever = None
        collector = None

        if workspace_id:
            chain, retriever, collector = self.create_retrieval_chain_with_options(
                workspace_id,
                self.llm,
                self.get_llm(),
                system_prompts,
                advanced_rag=kwargs.get("advanced_rag", False),
                num_query_expansions=kwargs.get("num_query_expansions", 2),
                query_expansion_model=kwargs.get("query_expansion_model", "gpt-4o-mini"),
                use_semantic_search=kwargs.get("use_semantic_search", True),
                context_document_limit=kwargs.get("context_document_limit", 3),
                search_limit=kwargs.get("context_document_limit", 3),
                expand_context=kwargs.get("expand_context", False),
                expand_context_max_chars=kwargs.get("expand_context_max_chars", None)
            )
        else:
            chain = (
                    self.get_prompt(custom_prompt=system_prompts.get("systemPrompt"))
                    | self.llm
            )

        conversation = RunnableWithMessageHistory(
            chain,
            lambda session_id: self.chat_history,
            history_messages_key="chat_history",
            input_messages_key="input",
            output_messages_key="output",
        )

        config = {"configurable": {"session_id": self.session_id}}
        self.add_files_to_message_history(images, sessions_documents, videos)
        try:
            # Send status message before model invocation
            # (🚨 참고 2026-04-10) KSH: 중복 호출로서 LLM Callback Handler에서 전달되므로 비활성화.
            # self.callback_handler.send_status_message(
            #     "💬 모델을 호출하고 있습니다..." if not workspace_id else "🔍 검색된 문서로 모델을 호출하고 있습니다...",
            #     append_new_line=True
            # )

            # Debug streaming conditions
            streaming_disabled = self.disable_streaming
            guardrails_enabled = self.should_call_apply_bedrock_guardrails()
            streaming_requested = self.model_kwargs.get("streaming", False)

            logger.info(
                f"Streaming conditions: disable_streaming={streaming_disabled}, "
                f"guardrails={guardrails_enabled}, streaming_requested={streaming_requested}"
            )

            if (
                    not self.disable_streaming
                    and not self.should_call_apply_bedrock_guardrails()
                    and self.model_kwargs.get("streaming", False)
            ):
                logger.info("Using streaming mode")
                answer = ""
                ###########################################
                # 스트리밍 호출
                ###########################################
                for chunk in conversation.stream(
                        input={"input": user_prompt}, config=config
                ):
                    logger.debug("chunk", chunk=chunk)
                    if "answer" in chunk:
                        answer = answer + chunk["answer"]
                    elif isinstance(chunk, AIMessageChunk):
                        for c in chunk.content:
                            if "text" in c:
                                answer = answer + c.get("text")
            else:
                logger.info("Using non-streaming mode")
                ###########################################
                # 일반 호출
                ###########################################
                response = conversation.invoke(
                    input={"input": user_prompt}, config=config
                )
                if "answer" in response:
                    answer = response.get("answer")  # RAG flow
                else:
                    answer = response.content
        except Exception as e:
            self.callback_handler.send_status_message("🚨 오류가 발생하여 응답을 생성하지 못했습니다. 잠시 후 다시 시도해 주세요.", append_new_line=True)
            if SUPPRESS_TRACE_BACK:
                logger.error(f"🚨 Error in run_with_chain_v2 🚨: {e}")
            else:
                logger.exception(e)
            raise e

        if workspace_id:
            # In the RAG flow, the history is not updated automatically
            self.chat_history.add_message(HumanMessage(user_prompt))
            self.chat_history.add_message(AIMessage(answer))
        if collector is not None:
            workspace_documents = []
            for doc in collector.get_all_documents():
                clean_metadata = dict(doc.metadata)
                # Strip large binary data (image_base64) from multimodal_data
                # to prevent exceeding AppSync WebSocket 1MB payload limit.
                # The base64 data was already used for LLM prompt construction
                # and is not needed in the final response metadata.
                mm = clean_metadata.get("multimodal_data")
                if mm and "image_base64" in mm:
                    clean_metadata["multimodal_data"] = {
                        k: (v if k != "image_base64" else "<omitted>")
                        for k, v in mm.items()
                    }
                # 확장 청크의 page_content가 SNS 256KB 제한을 초과하지 않도록 truncate
                page_content = doc.page_content
                if clean_metadata.get("expanded") and len(page_content) > 2000:
                    page_content = page_content[:2000] + "\n\n... [확장 컨텍스트 일부 생략] ..."
                workspace_documents.append({
                    "page_content": page_content,
                    "metadata": clean_metadata,
                })

        clean_prompts = []
        for prompt in self.callback_handler.prompts:
            # Remove JSON from the promt (which contains binary of input files)
            clean_prompts.append(re.sub(r"\[{.*}\]*", "*FILE*", prompt))

        metadata = {
            "modelId": self.model_id,
            "modelKwargs": self.model_kwargs,
            "mode": self._mode,
            "sessionId": self.session_id,
            "userId": self.user_id,
            "documents": workspace_documents,
            "prompts": clean_prompts,
            "usage": self.callback_handler.usage,
        }

        if is_admin_role(user_groups):
            self.chat_history.add_metadata(
                {
                    **metadata,
                    "images": images,
                    "videos": videos,
                    "documents": sessions_documents + workspace_documents,
                }
            )

        if (
                self.callback_handler.usage is not None
                and "total_tokens" in self.callback_handler.usage
        ):
            # Used by Cloudwatch filters to generate a metric of token usage.
            logger.info(
                "Usage Metric",
                # Each unique value of model id will create a
                # new cloudwatch metric (each one has a cost)
                model=self.model_id,
                metric_type="token_usage",
                value=self.callback_handler.usage.get("total_tokens"),
            )

        response = {
            "sessionId": self.session_id,
            "type": "text",
            "content": answer,
        }

        if is_admin_role(user_groups) and metadata is not None:
            response["metadata"] = metadata
        else:
            response["metadata"] = {
                "sessionId": self.session_id,
            }

        # (2025-09-13) KSH: (TODO) Guardrail 검증을 위해 metadata 포함하여 전달
        return response

    def run_with_chain(
            self,
            user_prompt,
            workspace_id=None,
            user_groups=None,
            system_prompts={},
    ):
        if not self.llm:
            raise ValueError("llm must be set")

        # (2025-08-09) KSH: "gpt-5" 지원을 위한 호출 정보 추가 표시
        logger.info(f"Inside run_with_chain() method:")
        logger.info(f"Running with model: {self.model_id}")
        logger.info(f"Running with model kwargs: {self.model_kwargs}")
        logger.info(f"Running with session ID: {self.session_id}")
        logger.info(f"Running with user ID: {self.user_id}")
        if workspace_id:
            logger.info(f"Running with workspace ID: {workspace_id}")
        logger.info(f"Running with user groups: {user_groups}")
        logger.info(f"Running with system prompts: {system_prompts}")
        logger.info(f"Running with disable streaming: {self.disable_streaming}")
        logger.info(f"Running with model mode: {self._mode}")
        if self.should_call_apply_bedrock_guardrails():
            guardrails = self.get_bedrock_guardrails()
            logger.info(f"Running with Bedrock guardrails: {guardrails}")

        self.callback_handler.prompts = []

        if workspace_id:
            conversation = ConversationalRetrievalChain.from_llm(
                self.llm,
                WorkspaceRetriever(workspace_id=workspace_id),
                condense_question_llm=self.get_llm({"streaming": False}),
                condense_question_prompt=self.get_condense_question_prompt(
                    custom_prompt=system_prompts.get("condenseSystemPrompt")
                ),
                combine_docs_chain_kwargs={
                    "prompt": self.get_qa_prompt(
                        custom_prompt=system_prompts.get("systemPromptRag")
                    )
                },
                return_source_documents=True,
                memory=self.get_memory(output_key="answer", return_messages=True),
                verbose=True,
                callbacks=[self.callback_handler],
            )
            result = conversation({"question": user_prompt})
            logger.debug(result["source_documents"])
            documents = [
                {
                    "page_content": doc.page_content,
                    "metadata": doc.metadata,
                }
                for doc in result["source_documents"]
            ]

            metadata = {
                "modelId": self.model_id,
                "modelKwargs": self.model_kwargs,
                "mode": self._mode,
                "sessionId": self.session_id,
                "userId": self.user_id,
                "workspaceId": workspace_id,
                "documents": documents,
                "prompts": self.callback_handler.prompts,
            }

            if is_admin_role(user_groups) and metadata is not None:
                self.chat_history.add_metadata(metadata)

            response = {
                "sessionId": self.session_id,
                "type": "text",
                "content": result["answer"],
            }

            if is_admin_role(user_groups) and metadata is not None:
                response["metadata"] = metadata
            else:
                response["metadata"] = {
                    "sessionId": self.session_id,
                }
            # (2025-09-13) KSH: (TODO) Guardrail 검증을 위해 metadata 포함하여 전달
            return response

        ################################
        # 대화 체인 호출
        ################################
        conversation = ConversationChain(
            llm=self.llm,
            prompt=self.get_prompt(custom_prompt=system_prompts.get("systemPrompt")),
            memory=self.get_memory(),
            verbose=True,
        )
        # (2025-08-09) KSH: "gpt-5" 배포 환경에서 아래 에러 발생 - 추가 트러블슈팅을 위한 로깅
        # HTTP Request: POST https://api.openai.com/v1/chat/completions \"HTTP/1.1 400 Bad Request\"
        logger.info(f"Running conversation.predict with user_prompt: {user_prompt}")
        try:
            answer = conversation.predict(
                input=user_prompt, callbacks=[self.callback_handler]
            )
        except Exception as e:
            logger.error(f"Error during conversation.predict: {str(e)}")
            logger.error(f"Error type: {type(e).__name__}")

            # Check if it's an OpenAI API error
            if hasattr(e, 'response') and hasattr(e.response, 'status_code'):
                logger.error(f"HTTP Status Code: {e.response.status_code}")
                logger.error(f"Response content: {e.response.text}")

            raise e

        metadata = {
            "modelId": self.model_id,
            "modelKwargs": self.model_kwargs,
            "mode": self._mode,
            "sessionId": self.session_id,
            "userId": self.user_id,
            "documents": [],
            "prompts": self.callback_handler.prompts,
        }

        if is_admin_role(user_groups) and metadata is not None:
            self.chat_history.add_metadata(metadata)

        response = {
            "sessionId": self.session_id,
            "type": "text",
            "content": answer,
        }

        if is_admin_role(user_groups) and metadata is not None:
            response["metadata"] = metadata

        # (2025-09-13) KSH: (TODO) Guardrail 검증을 위해 metadata 포함하여 전달
        return response

    def run_with_media_generation_chain(
            self, prompt, user_groups=None, images=[], documents=[], videos=[]
    ):
        # Get chat history
        messages = self.chat_history.messages
        # Format prompt
        input = self.format_prompt(prompt, messages, images + videos)

        self.add_files_to_message_history(images, documents, videos)

        try:
            if self._mode == ChatbotMode.IMAGE_GENERATION.value:
                # Chain process for image generation
                ai_response = self.generate_image(input, files=images)
            elif self._mode == ChatbotMode.VIDEO_GENERATION.value:
                # Chain process for video generation
                ai_response = self.generate_video(input, files=images)
            else:
                raise ValueError(f"unknown media generation mode {self._mode}")
        except Exception as e:
            logger.exception(e)
            raise e

        # Add user files and mesage to chat history
        user_message_metadata = {
            "modelId": self.model_id,
            "modelKwargs": self.model_kwargs,
            "mode": self._mode,
            "sessionId": self.session_id,
            "userId": self.user_id,
            "images": images,
            "documents": documents,
            "videos": videos,
        }
        self.chat_history.add_user_message(prompt)
        self.chat_history.add_metadata(user_message_metadata)

        # Add AI files and message to chat history
        ai_images = ai_response.get("images", [])
        ai_videos = ai_response.get("videos", [])

        ai_response_metadata = {
            "modelId": self.model_id,
            "modelKwargs": self.model_kwargs,
            "mode": self._mode,
            "sessionId": self.session_id,
            "userId": self.user_id,
            "images": ai_images,
            "videos": ai_videos,
        }

        ai_text_response = ai_response.get("content", "")
        self.chat_history.add_ai_message(ai_text_response)

        if is_admin_role(user_groups):
            ai_response_metadata.update(
                {
                    "prompts": [input.get("last_message")],
                }
            )
        self.chat_history.add_metadata(ai_response_metadata)

        response = {
            "sessionId": self.session_id,
            "type": "text",
            "content": ai_response.get("content"),
            "metadata": ai_response_metadata,
        }

        return response

    def _process_internal_guardrails_input_complete(self, prompt):
        """내부 가드레일을 사용하여 입력을 검증하고 처리합니다."""
        # 가드레일 검증 시작 알림
        self.callback_handler.send_status_message("📌 가드레일이 입력을 검증하고 있습니다...", append_new_line=True)

        internal_guardrail_response = self.apply_internal_guardrails(
            # (참고) "source": 대소문자 구별없이 사용가능하지만 Bedrock 가드레일과의 일관성을 위해 대문자를 사용 -> 내부적으로는 소문자로 변환됨
            text=prompt,
            source="INPUT"
        )

        if internal_guardrail_response is not None:
            validation_passed: bool = internal_guardrail_response.get("validationPassed", True)
            if validation_passed:
                logger.info("Internal guardrail returned a validated response with validationPassed as True."
                            "This typically happens when the response includes PII-related information to be masked.")
                # (주의) "INPUT"에 대해서는 대화 히스토리에 추가하지 않음.
                # TODO: 검토할 것!
                # # Replace the last message in the history with the masked content
                # self.chat_history.replace_last_message(
                #     internal_guardrail_response.get("content")
                # )
                # Replace the prompt to be used with the masked content.
                modified_prompt = internal_guardrail_response["content"]
                # 프롬프트가 변경되었음을 포함한 검증 완료 알림
                self.callback_handler.send_status_message(f"⚠️ 가드레일 검증이 완료되었지만 입력을 변경하여 처리합니다. 변경된 입력: [{modified_prompt}]", append_new_line=True)
                return modified_prompt, None
            else:
                # 차단 알림
                self.callback_handler.send_status_message("🚨 가드레일에 의해 차단되었습니다.", append_new_line=True)
                logger.info("Blocking input message using Internal Guardrails")
                return prompt, internal_guardrail_response
        else:
            # 검증 완료 알림
            self.callback_handler.send_status_message("✅ 가드레일 검증이 완료되었습니다.", append_new_line=True)
            return prompt, None

    def run(
            self,
            prompt,
            workspace_id=None,
            images=[],
            documents=[],
            videos=[],
            user_groups=[],
            system_prompts={},
            *args,
            **kwargs,
    ):
        logger.debug(f"run with {kwargs}")
        logger.debug(f"workspace_id {workspace_id}")
        logger.debug(f"mode: {self._mode}")

        # (2025-09-10) KSH: 내부 (Internal, Amazon Bedrock 가드레일) (Guardrails AI 기반) 가드레일 적용
        # 🚨 Amazon Bedrock 가드레일은 잠정 적용
        # 내부 가드레일에는 두 종류가 있음
        #   - 5개의 범주에서 기본적인 기능이 구현된 내장 가드레일 (Built-in 가드레일)
        #   - 고객이 직접 정의한 커스텀 가드레일 (Custom 가드레일) - 추후 개발 예정
        apply_guardrails_if_configured = self.apply_guardrails_if_configured
        logger.info(f"📌 Apply internal guardrails? {apply_guardrails_if_configured}")

        # (2026-03-23) KSH: Amazon Bedrock 가드레일도 프론트엔드에서 사용 여부를 검사한 후 적용
        # (🚨 경고) 이는 편의성을 위한 것이 실제 고객 환경에서는 조건을 제거하고 Bedrock 가드레일이 설정되어 있으면 조건없이 호출하는 것으로 환원할 것.
        # guardrail_response = self.apply_bedrock_guardrails(source="INPUT", content=prompt)
        guardrail_response = self.apply_bedrock_guardrails(source="INPUT", content=prompt) if apply_guardrails_if_configured else None
        if guardrail_response is not None:
            logger.info("Blocking intput message using Guardrails")
            return guardrail_response

        if apply_guardrails_if_configured:
            prompt, blocked_response = self._process_internal_guardrails_input_complete(prompt)
            if blocked_response is not None:
                return blocked_response

        if self._mode == ChatbotMode.CHAIN.value:
            # Use run_with_chain_v2 for ChatBedrockConverse and Gateway models
            # Gateway models should also use v2 as they follow the same pattern
            use_chain_v2 = isinstance(self.llm, ChatBedrockConverse) or \
                          (hasattr(self.llm, '_llm_type') and self.llm._llm_type.startswith('gateway-'))

            if use_chain_v2:
                response = self.run_with_chain_v2(
                    prompt,
                    workspace_id,
                    images,
                    documents,
                    videos,
                    user_groups,
                    system_prompts=system_prompts,
                    advanced_rag=kwargs.get("advanced_rag", False),
                    use_semantic_search=kwargs.get("use_semantic_search", True),
                    context_document_limit=kwargs.get("context_document_limit", 3),
                    expand_context=kwargs.get("expand_context", False),
                    expand_context_max_chars=kwargs.get("expand_context_max_chars", None)
                )
            else:
                response = self.run_with_chain(
                    prompt,
                    workspace_id,
                    user_groups,
                    system_prompts=system_prompts,
                )
            # (2025-08-26) KSH: apply_bedrock_guardrails -> bedrock.apply_guardrail 호출
            # 자세한 apply_guardrail의 동작은 다음 문서 참조, 특히 source="OUTPUT" 부분에 주목할 것
            # - (강추) https://aws.amazon.com/ko/blogs/tech/protecting-llm-streaming-output-with-amazon-bedrock-guardrails/ 그리고
            # - https://github.com/kwangwl/bedrock_guardrails_streaming.git
            # - https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/bedrock-runtime/client/apply_guardrail.html
            # - https://builder.aws.com/content/2jMMl8bpX6u5z3MFG3qVYfUzOrr/amazon-bedrock-guardrails-api-part-1
            
            # (2026-03-23) KSH: Amazon Bedrock 가드레일도 프론트엔드에서 사용 여부를 검사한 후 적용
            # (🚨 경고) 이는 편의성을 위한 것이 실제 고객 환경에서는 조건을 제거하고 Bedrock 가드레일이 설정되어 있으면 조건없이 호출하는 것으로 환원할 것.
            # guardrail_response = self.apply_bedrock_guardrails(source="OUTPUT", content=response.get("content"))
            guardrail_response = self.apply_bedrock_guardrails(source="OUTPUT", content=response.get("content")) if apply_guardrails_if_configured else None
            if guardrail_response is not None:
                # Replace the last message in the history
                logger.info("Blocking ouput message using Guardrails")
                self.chat_history.replace_last_message(
                    guardrail_response.get("content")
                )
                return guardrail_response

            # (2025-09-13) KSH: 내부 (Internal) (Guardrails AI 기반) 가드레일 적용
            if apply_guardrails_if_configured:
                guardrail_result = self._process_internal_guardrails_output(response, prompt)
                if guardrail_result is not None:
                    return guardrail_result

            return response

        elif self._mode in [
            ChatbotMode.IMAGE_GENERATION.value,
            ChatbotMode.VIDEO_GENERATION.value,
        ]:
            # Media generation
            return self.run_with_media_generation_chain(
                prompt,
                user_groups,
                images,
                documents,
                videos,
            )

        raise ValueError(f"unknown mode {self._mode}")

    def _process_internal_guardrails_output(self, response, prompt):
        """내부 가드레일을 사용하여 출력을 검증하고 처리합니다."""
        llm_response = response.get("content")

        # 문서에서 컨텍스트 추출
        context = []
        try:
            documents = response.get('metadata', {}).get('documents', [])
            if isinstance(documents, list):
                context = [
                    doc.get('page_content', '')
                    for doc in documents
                    if isinstance(doc, dict) and 'page_content' in doc
                ]
            logger.debug(f"Extracted {len(context)} page_content items from documents")
        except Exception as e:
            logger.warning(f"Error extracting page_content from documents: {str(e)}")
            context = []

        user_message = prompt

        # 내부 가드레일 적용
        internal_guardrail_response = self.apply_internal_guardrails(
            text=llm_response,
            source="OUTPUT",
            context=context,
            user_message=user_message
        )

        if internal_guardrail_response is not None:
            validation_passed: bool = internal_guardrail_response.get("validationPassed", True)
            if validation_passed:
                logger.info("Internal guardrail returned a validated response with validationPassed as True. "
                            "This happens when the response includes PII-related information to be masked.")
                # Replace the last message in the history with the masked content
                self.chat_history.replace_last_message(
                    internal_guardrail_response.get("content")
                )
                # Replace the response.content to be returned with the masked content.
                response["content"] = internal_guardrail_response["content"]
                return response
            else:
                logger.info("Blocking output message using Internal Guardrails")
                # Replace the last message in the history
                self.chat_history.replace_last_message(
                    internal_guardrail_response.get("content")
                )
                return internal_guardrail_response
        else:
            logger.info("No issues found by Internal Guardrails on output message")
            return None


def is_admin_role(user_groups):
    if user_groups and ("admin" in user_groups or "workspace_manager" in user_groups):
        return True
    return False
