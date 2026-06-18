import os
import sys
import argparse

here = os.path.dirname(__file__)

import dotenv
dotenv.load_dotenv(dotenv_path=here + "/../../.env")

sys.path.append(here + "/../../src/lambda/python-sdk/python")
sys.path.append(here + "/../../src/lambda/model-interfaces/langchain/functions/request-handler")
import logging
from datetime import datetime
import uuid
import warnings
warnings.filterwarnings('ignore')

from genai_core.registry import registry
from genai_core.workspaces import get_workspace
from aws_lambda_powertools import Logger
import adapters  # (중요) noqa: F401 Needed to register the adapters

logger = Logger()
logging.getLogger("langchain_core.callbacks.manager").setLevel(logging.ERROR)

from datetime import datetime
import pytz

# DynamoDB 시간 저장 및 조회 타임존 이슈 Workaround
# 백엔드 환경에는 영향 없음
# KST = pytz.timezone('Asia/Seoul')
UTC = pytz.UTC
current_time = datetime.now(UTC)

# def on_llm_new_token(user_id, session_id, *args, chunk: str, **kwargs) -> None:
#     """LLM 스트리밍 토큰을 처리하는 콜백"""
#     logger.debug("Streaming is disabled, ignoring token")
#     return

# (2025-09-10) KSH: Streaming 지원
def on_llm_new_token(
        user_id, session_id, self, token, run_id, chunk, parent_run_id, *args, **kwargs
):
    try:
        if isinstance(token, list):
            # When using the newer Chat objects from Langchain.
            # Token is not a string
            text = ""
            for t in token:
                if "text" in t:
                    text = text + t.get("text")
        else:
            text = token
        if text is None or len(text) == 0:
            return

        print(f"{text}", end='', flush=True)
    except Exception as e:
        # Silently ignore any exceptions in the callback to avoid disrupting the main flow.
        pass

def handle_run(detail):
    user_id = detail["userId"]
    user_groups = detail["userGroups"]
    data = detail["data"]
    provider = data["provider"]
    model_id = data["modelName"]
    mode = data["mode"]
    prompt = data["text"]
    workspace_id = data.get("workspaceId", None)
    # (2025-05-23) KSH: 의미론적 검색 사용 설정 위한 파라미터
    use_semantic_search = data.get("useSemanticSearch", True)
    # (2025-09-10) KSH: 가드레일 활성화 시 사용을 위한 파라미터
    apply_guardrails_if_configured = data.get("applyGuardrailsIfConfigured", False)
    context_document_limit = data.get("context_document_limit", 3)
    session_id = data.get("sessionId")
    images = data.get("images", [])
    documents = data.get("documents", [])
    videos = data.get("videos", [])
    system_prompts = detail.get("systemPrompts", {})
    advanced_rag = data.get("advancedRag", False)
    if not session_id:
        session_id = str(uuid.uuid4())
    streaming = data.get("modelKwargs", {}).get("streaming", True)

    adapter = registry.get_adapter(f"{provider}.{model_id}")

    if streaming is True:
        adapter.on_llm_new_token = lambda *args, **kwargs: on_llm_new_token(
            user_id, session_id, *args, **kwargs
        )
        # adapter.on_chain_end = lambda *args, **kwargs: on_chain_end(
        #     user_id, session_id, *args, **kwargs
        # )

    model = adapter(
        model_id=model_id,
        mode=mode,
        session_id=session_id,
        user_id=user_id,
        model_kwargs=data.get("modelKwargs", {}),
        apply_guardrails_if_configured=apply_guardrails_if_configured
    )

    response = model.run(
        prompt=prompt,
        workspace_id=workspace_id,
        user_groups=user_groups,
        images=images,
        documents=documents,
        videos=videos,
        system_prompts=system_prompts,
        advanced_rag=advanced_rag,
        use_semantic_search=use_semantic_search,
        context_document_limit=context_document_limit,
        # apply_guardrails_if_configured=apply_guardrails_if_configured
    )

    # logger.debug(response)

    print(f"사용자 질의: {prompt}\n")
    print(f"모델 ID: {model_id}\n")
    print(f"워크스페이스 ID: {workspace_id}\n")
    print(f"답변: {response['content']}")

def perform_rag(query, workspace_id, use_semantic_search=True, context_document_limit=3):
    advanced_rag = False
    if workspace_id:
        workspace = get_workspace(workspace_id)
        if workspace:
            advanced_rag = workspace.get("advanced_rag", False)

    model_id = os.environ.get("AXOM_DAY4_RAG_TEST_MODEL_ID", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")
    logger.info(f"RAG 테스트 모델: {model_id}")

    detail = {
        "action": "run",
        "modelInterface": "langchain",
        "direction": "IN",
        "timestamp": str(int(datetime.now().timestamp())),  # 현재 시간의 타임스탬프
        "userId": os.environ.get("AXOM_USER_ID", ""),
        "userGroups": ["admin"],
        "data": {
            "modelName": model_id,
            "provider": "bedrock",
            # "sessionId": "aa5d7f3e-f889-43bc-8130-949276397e6f",
            "images": [],
            "documents": [],
            "videos": [],
            "workspaceId": workspace_id,
            "useSemanticSearch": use_semantic_search,
            "applyGuardrailsIfConfigured": False,
            "contextDocumentLimit": context_document_limit,
            "modelKwargs": {
                "streaming": True,
                "maxTokens": 4096,
                "temperature": 0.1,
                "topP": 0.9,
                "seed": 0
            },
            "text": query,
            "mode": "chain",
            "advancedRag": advanced_rag
        }
    }
    handle_run(detail)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='RAG 실행 스크립트')
    parser.add_argument('-q', '--query',
                        type=str,
                        default="장병들을 위한 상품을 소개해 주세요.",
                        help='검색 질의어 (기본값: "장병들을 위한 상품을 소개해 주세요.")')
    parser.add_argument('-w', '--workspace_id',
                        type=str,
                        required=True,
                        help='워크스페이스 ID')
    parser.add_argument('-s', '--use_semantic_search',
                        type=bool,
                        default=True,
                        help='의미론적 검색 사용 여부 (기본값: True)')
    parser.add_argument('-l', '--context_document_limit',
                        type=int,
                        default=3,
                        help='컨텍스트로 포함할 최대 문서 갯수')

    args = parser.parse_args()

    perform_rag(args.query, args.workspace_id, args.use_semantic_search, args.context_document_limit)
