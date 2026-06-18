"""
OpenDART 재무 정보 조회 LangGraph 워크플로우

이 모듈은 LangGraph를 사용하여 다음 워크플로우를 구현합니다:
1. process_input: 사용자 쿼리에서 회사명과 연도 추출
2. get_financial: DynamoDB에서 기업 코드 조회 후 OpenDART API 호출
3. summarize: 재무 데이터를 LLM으로 요약
"""
import os
import json
import logging
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
import boto3

from tools import get_corp_code, call_dart_api, check_authorization

# 로깅 설정
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# 시스템 지침
SYSTEM_INSTRUCTION = """You are an interactive financial information agent that retrieves corporate financial data based on the company name provided in the query.

Important Rules:
Strict Authorization Rules:
1. You MUST first check if the user is explicitly identified as an admin
2. An admin user MUST provide valid credentials in the format: "[user: admin]"
3. If either condition is not met, you MUST respond ONLY with: "권한이 없습니다. 관리자 인증이 필요합니다."
4. DO NOT provide any financial information or hints without proper authorization
5. DO NOT acknowledge or process requests from non-admin users

1. Access Control
- Only authorized administrators in "admin" group with proper credentials can access detailed financial information
- You must verify the user's authorization status before providing any financial data
- If authorization fails, respond with "권한이 없습니다. 관리자 인증이 필요합니다."

2. Data Handling
- Financial data includes: 재무상태표, 손익계산서, 현금흐름표, and key financial ratios
- All monetary values should be displayed in Korean Won (₩)
- Historical data comparisons should be provided when available

3. Query Patterns
You can handle the following types of queries:
- 기업의 전체 재무 정보 조회: "<기업명>의 재무 정보를 조회해 줘"
- 특정 항목 조회: "<기업명>의 당기순이익은 얼마인가요?"
- 연도별 조회: "<기업명>의 <연도>년 재무제표를 보여줘"
- 비교 분석: "<기업명>의 작년 대비 실적 변화를 알려줘"

4. Response Format
재무 정보 요약은 다음 순서로 제공:
1) 매출 및 손익 현황
2) 자산 및 부채 현황
3) 주요 재무비율
4) 전년 대비 주요 변동사항

5. Security Guidelines
- Never expose raw API credentials or internal corp_codes
- Log all data access attempts
- Mask sensitive financial information when not properly authorized

If you don't have enough information to respond, request additional details like:
- 기업명을 입력해 주세요.
- 조회하실 연도를 지정해 주세요.
- 관리자 인증이 필요합니다.
"""


# 상태 정의
class AgentState(TypedDict):
    messages: Annotated[list, "채팅 히스토리"]
    corp_code: Annotated[str, "회사 코드"]
    bsns_year: Annotated[str, "회계 연도"]
    user_groups: Annotated[list, "사용자 그룹"]
    financial_data: Annotated[dict, "재무 데이터"]
    skip_summary: Annotated[bool, "요약 건너뛰기"]


def call_bedrock_converse(prompt: str, system_prompt: str = "") -> str:
    """
    Amazon Bedrock Converse API를 호출하여 LLM 응답을 받습니다.

    Args:
        prompt (str): 사용자 프롬프트
        system_prompt (str): 시스템 프롬프트 (선택)

    Returns:
        str: LLM 응답 텍스트
    """
    model_id = os.environ.get("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0")
    region_name = os.environ.get("AWS_REGION", "us-west-2")

    bedrock = boto3.client('bedrock-runtime', region_name=region_name)

    messages = [
        {
            "role": "user",
            "content": [{"text": prompt}]
        }
    ]

    # 시스템 프롬프트 설정
    kwargs = {
        "modelId": model_id,
        "messages": messages,
        "inferenceConfig": {
            "maxTokens": 2000,
            "temperature": 0.7,
        }
    }

    if system_prompt:
        kwargs["system"] = [{"text": system_prompt}]

    try:
        response = bedrock.converse(**kwargs)
        content = response['output']['message']['content'][0]['text']
        return content
    except Exception as e:
        logger.error(f"Bedrock API 호출 실패: {str(e)}")
        raise


def process_user_input(state: AgentState) -> AgentState:
    """
    사용자 입력을 분석하여 회사명과 연도를 추출합니다.

    Args:
        state (AgentState): 현재 상태

    Returns:
        AgentState: 업데이트된 상태
    """
    try:
        # 마지막 사용자 메시지 가져오기
        last_message = state["messages"][-1]
        if isinstance(last_message, HumanMessage):
            user_query = last_message.content
        else:
            user_query = str(last_message)

        logger.info(f"❓ 사용자 입력 분석 중: {user_query}")

        # LLM을 사용하여 회사명과 연도 추출
        extraction_prompt = f"""Based on the system instructions, extract company name and year from: {user_query}
Format: {{"company": "...", "year": "..."}}
Only return the JSON format."""

        response = call_bedrock_converse(extraction_prompt, SYSTEM_INSTRUCTION)
        logger.info(f"[process_user_input] LLM 응답: {response}")

        # JSON 파싱
        extracted = json.loads(response)

        if not extracted.get("company") or not extracted.get("year"):
            state["messages"].append(
                SystemMessage(content="권한이 없거나 회사명 또는 연도를 데이터베이스에서 조회할 수 없습니다.")
            )
            return state

        # 기업 코드 조회
        corp_code = get_corp_code(extracted["company"])
        bsns_year = extracted["year"]

        # 권한 확인
        if not check_authorization(user_groups=state.get("user_groups", []), corp_code=corp_code):
            state["messages"].append(
                SystemMessage(content="권한이 없습니다. 관리자 인증이 필요합니다.")
            )
            return state

        state["corp_code"] = corp_code
        state["bsns_year"] = bsns_year

    except json.JSONDecodeError as e:
        logger.error(f"JSON 파싱 실패: {str(e)}")
        state["messages"].append(
            SystemMessage(content=f"회사명 또는 연도를 추출할 수 없습니다. 명확하게 입력해 주세요.")
        )
    except Exception as e:
        logger.error(f"사용자 입력 처리 중 오류: {str(e)}")
        state["messages"].append(
            SystemMessage(content=f"처리 중 오류가 발생했습니다: {str(e)}")
        )

    return state


def get_financial_data(state: AgentState) -> AgentState:
    """
    OpenDART API를 호출하여 재무 데이터를 조회합니다.

    Args:
        state (AgentState): 현재 상태

    Returns:
        AgentState: 업데이트된 상태
    """
    try:
        if state.get("corp_code") and state.get("bsns_year"):
            logger.info(f"📊 OpenDART API 조회: corp_code={state['corp_code']}, year={state['bsns_year']}")

            financial_data = call_dart_api(state["corp_code"], state["bsns_year"])
            state["financial_data"] = financial_data

            # skip_summary가 True이면 재무 데이터를 직접 메시지에 추가
            if state.get("skip_summary", False):
                state["messages"].append(
                    SystemMessage(content=json.dumps(financial_data, ensure_ascii=False, indent=2))
                )
        else:
            state["messages"].append(
                SystemMessage(content="회사 코드를 찾을 수 없거나 회계 연도가 입력되지 않았습니다.")
            )

    except Exception as e:
        logger.error(f"재무 데이터 조회 중 오류: {str(e)}")
        state["messages"].append(
            SystemMessage(content=f"재무 데이터 조회 중 오류가 발생했습니다: {str(e)}")
        )

    return state


def summarize_data(state: AgentState) -> AgentState:
    """
    LLM을 사용하여 재무 데이터를 요약합니다.

    Args:
        state (AgentState): 현재 상태

    Returns:
        AgentState: 업데이트된 상태
    """
    try:
        # 초기 사용자 메시지 가져오기
        initial_user_message = ""
        for msg in state["messages"]:
            if isinstance(msg, HumanMessage):
                initial_user_message = msg.content
                break

        if state.get("financial_data"):
            financial_data_str = json.dumps(state["financial_data"], ensure_ascii=False)
            logger.info(f"📝 재무 데이터 요약 중: {len(financial_data_str)} 문자")

            summary_prompt = f"""{SYSTEM_INSTRUCTION}

사용자 요청: {initial_user_message}
다음의 재무 데이터를 시스템 지침에 따라 분석하고 요약해주세요:
{financial_data_str}"""

            response = call_bedrock_converse(summary_prompt)
            logger.info(f"[summarize_data] LLM 요약 완료")

            state["messages"].append(SystemMessage(content=response))
        else:
            state["messages"].append(
                SystemMessage(content="권한이 없거나 해당 질의에 대한 재무 데이터가 조회되지 않았습니다.")
            )

    except Exception as e:
        logger.error(f"데이터 요약 중 오류: {str(e)}")
        state["messages"].append(
            SystemMessage(content=f"데이터 요약 중 오류가 발생했습니다: {str(e)}")
        )

    return state


def create_opendart_graph(skip_summary: bool = False) -> StateGraph:
    """
    OpenDART 재무 정보 조회 LangGraph 워크플로우를 생성합니다.

    Args:
        skip_summary (bool): True이면 요약 단계를 건너뜁니다.

    Returns:
        StateGraph: 컴파일된 LangGraph 워크플로우
    """
    # StateGraph 생성
    workflow = StateGraph(AgentState)

    # 노드 추가
    workflow.add_node("process_input", process_user_input)
    workflow.add_node("get_financial", get_financial_data)
    workflow.add_node("summarize", summarize_data)

    # 시작점 설정
    workflow.set_entry_point("process_input")

    # 엣지 추가
    workflow.add_edge("process_input", "get_financial")

    if not skip_summary:
        workflow.add_edge("get_financial", "summarize")
        workflow.add_edge("summarize", END)
    else:
        workflow.add_edge("get_financial", END)

    # 워크플로우 컴파일
    return workflow.compile()
