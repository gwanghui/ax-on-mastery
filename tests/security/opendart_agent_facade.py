import os
import sys

here = os.path.dirname(__file__)

import dotenv
# (2025-07-08) KSH: .env 파일 Fallback
dotenv.load_dotenv(dotenv_path=os.path.join(here, "../../.env"), override=True)

sys.path.append(here + "/../../src/lambda/python-sdk/python")
sys.path.append(here + "/../../src/lambda/model-interfaces/langchain/functions/request-handler")
sys.path.append(here + "/../../book/notebooks")
import logging
from datetime import datetime
import uuid
import warnings
warnings.filterwarnings('ignore')

from genai_core.registry import registry
from genai_core.workspaces import get_workspace
from aws_lambda_powertools import Logger
import adapters  # (중요) noqa: F401 Needed to register the adapters

# 로깅 설정
# (2025-05-05) KSH: 매우 중요!
# 몇몇 MCP 클라이언트, 특히 Amazon Q Developer CLI에서 표준 출력에 JSON 형식의 로그 데이터가
# 표시될 경우 JsonRpcError가 발생할 수 있다.
# 이를 막기 위해 아래와 같이 로깅을 설정한다.
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)

logger = logging.getLogger('opendart-agent-facade')
logging.getLogger("langchain_core.callbacks.manager").setLevel(logging.ERROR)

from datetime import datetime
import pytz

import boto3
from botocore.exceptions import ClientError

# DynamoDB 시간 저장 및 조회 타임존 이슈 Workaround
# 백엔드 환경에는 영향 없음
# KST = pytz.timezone('Asia/Seoul')
UTC = pytz.UTC
current_time = datetime.now(UTC)

def get_user_groups(user_pool_id, user_id):
    """
    Amazon Cognito의 User ID로부터 User Group을 조회한다.

    Args:
        user_pool_id (str): Cognito User Pool ID
        user_id (str): Cognito 사용자 ID

    Returns:
        list: 사용자가 속한 그룹 목록
    """
    try:
        # Cognito Identity Provider 클라이언트 생성
        cognito_client = boto3.client('cognito-idp')

        # 사용자의 그룹 멤버십 조회
        response = cognito_client.admin_list_groups_for_user(
            Username=user_id,
            UserPoolId=user_pool_id
        )

        # 그룹 이름 목록 추출
        groups = [group['GroupName'] for group in response['Groups']]
        return groups

    except ClientError as e:
        print(f"Error getting user groups: {e}")
        return []

# def on_llm_new_token(user_id, session_id, *args, **kwargs) -> None:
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
    session_id = data.get("sessionId")
    images = data.get("images", [])
    documents = data.get("documents", [])
    videos = data.get("videos", [])
    system_prompts = detail.get("systemPrompts", {})
    advanced_rag = data.get("advancedRag", False)
    application_id = data.get("applicationId", None)
    application_name = data.get("applicationName", None)
    if not session_id:
        session_id = str(uuid.uuid4())

    application_id = data.get("applicationId", None)
    application_name = data.get("applicationName", None)
    skip_summary = data.get("skipSummary", False)

    if application_id:
        logger.info(f"Application ID: {application_id}")
    if application_name:
        logger.info(f"Application Name: {application_name}")

    adapter = None
    if application_id and application_name:
        try:
            adapter = registry.get_adapter(f"application.{application_name}")
        except Exception as e:
            logger.info(f"Application adapter for {application_name} not found and fallback to model adapter: {str(e)}")

    if not adapter:
        adapter = registry.get_adapter(f"{provider}.{model_id}")

    adapter.on_llm_new_token = lambda *args, **kwargs: on_llm_new_token(
        user_id, session_id, *args, **kwargs
    )

    model = adapter(
        model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
        mode=mode,
        session_id=session_id,
        user_id=user_id,
        model_kwargs=data.get("modelKwargs", {}),
    )

    # Add skip_summary to system_prompts for run_with_chain_v2() extraction
    system_prompts_with_skip = {**system_prompts, "skip_summary": skip_summary}

    response = model.run(
        prompt=prompt,
        workspace_id=workspace_id,
        user_groups=user_groups,
        images=images,
        documents=documents,
        videos=videos,
        system_prompts=system_prompts_with_skip,
        advanced_rag=advanced_rag,
    )

    logger.debug(f"Model adapter response: {response}")

    return response


def perform_agent(user_id, query, workspace_id=None, **kwargs):
    # 사용자 그룹 조회
    user_pool_id = os.environ.get("AUTHENTICATION_USER_POOL_ID", "")
    user_groups = get_user_groups(user_pool_id, user_id)
    print(f"Identified User ID: {user_id}, User Groups: {user_groups}")

    advanced_rag = False
    if workspace_id:
        workspace = get_workspace(workspace_id)
        if workspace:
            advanced_rag = workspace.get("advanced_rag", False)
    detail = {
        "action": "run",
        "modelInterface": "langchain",
        "direction": "IN",
        "timestamp": str(int(datetime.now().timestamp())),  # 현재 시간의 타임스탬프
        "userId": user_id,
        "userGroups": user_groups,
        "data": {
            "modelName": "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
            "provider": "bedrock",
            # "sessionId": "aa5d7f3e-f889-43bc-8130-949276397e6f",
            "images": [],
            "documents": [],
            "videos": [],
            "workspaceId": workspace_id,
            "modelKwargs": {
                "streaming": True,
                "maxTokens": 4096,
                "temperature": 0.1,
                "topP": 0.9,
                "seed": 0
            },
            "text": query,
            "mode": "chain",
            "advancedRag": advanced_rag,
            "applicationId": "agent-test",      # Dummy
            "applicationName": "전자공시 에이전트 애플리케이션"
        }
    }
    if kwargs.get("skip_summary", False):
        detail["data"]["skipSummary"] = kwargs.get("skip_summary", False)

    return handle_run(detail)
