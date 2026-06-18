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


# 회사 정보 타입
class CompanyInfo(TypedDict):
    name: Annotated[str, "회사명"]
    corp_code: Annotated[str, "회사 코드"]
    bsns_year: Annotated[str, "회계 연도"]

# 상태 정의
class AgentState(TypedDict):
    messages: Annotated[list, "채팅 히스토리"]
    companies: Annotated[list, "회사 정보 목록 (CompanyInfo)"]
    corp_code: Annotated[str, "회사 코드 (하위 호환)"]
    bsns_year: Annotated[str, "회계 연도 (하위 호환)"]
    user_groups: Annotated[list, "사용자 그룹"]
    financial_data: Annotated[dict, "재무 데이터 (단일 회사, 하위 호환)"]
    financial_data_list: Annotated[list, "기업별 재무 데이터 목록"]
    skip_summary: Annotated[bool, "요약 건너뛰기"]


def _call_bedrock_converse_streaming(prompt: str, system_prompt: str, model_id: str, region_name: str):
    """
    Amazon Bedrock Converse API를 스트리밍 모드로 호출합니다.
    
    Args:
        prompt (str): 사용자 프롬프트
        system_prompt (str): 시스템 프롬프트
        model_id (str): Bedrock 모델 ID
        region_name (str): AWS 리전
        
    Yields:
        str: 토큰 스트림
    """
    bedrock = boto3.client('bedrock-runtime', region_name=region_name)

    messages = [
        {
            "role": "user",
            "content": [{"text": prompt}]
        }
    ]

    kwargs = {
        "modelId": model_id,
        "messages": messages,
        "inferenceConfig": {
            "maxTokens": 2000,
            "temperature": 0.7,
        }
    }

    if system_prompt:
        kwargs["system"] = [
            {"text": system_prompt},
            {"cachePoint": {"type": "default"}},
        ]

    try:
        response = bedrock.converse_stream(**kwargs)
        stream = response.get('stream')
        if stream:
            for event in stream:
                if 'contentBlockDelta' in event:
                    delta = event['contentBlockDelta']['delta']
                    if 'text' in delta:
                        yield delta['text']
    except Exception as e:
        logger.error(f"Bedrock API 호출 실패 (streaming): {str(e)}")
        raise


def _call_bedrock_converse_sync(prompt: str, system_prompt: str, model_id: str, region_name: str) -> str:
    """
    Amazon Bedrock Converse API를 동기 모드로 호출합니다.
    
    Args:
        prompt (str): 사용자 프롬프트
        system_prompt (str): 시스템 프롬프트
        model_id (str): Bedrock 모델 ID
        region_name (str): AWS 리전
        
    Returns:
        str: LLM 응답 텍스트
    """
    bedrock = boto3.client('bedrock-runtime', region_name=region_name)

    messages = [
        {
            "role": "user",
            "content": [{"text": prompt}]
        }
    ]

    kwargs = {
        "modelId": model_id,
        "messages": messages,
        "inferenceConfig": {
            "maxTokens": 2000,
            "temperature": 0.7,
        }
    }

    if system_prompt:
        kwargs["system"] = [
            {"text": system_prompt},
            {"cachePoint": {"type": "default"}},
        ]

    try:
        response = bedrock.converse(**kwargs)
        content = response['output']['message']['content'][0]['text']
        return content
    except Exception as e:
        logger.error(f"Bedrock API 호출 실패 (sync): {str(e)}")
        raise


def call_bedrock_converse(prompt: str, system_prompt: str = "", streaming: bool = False):
    """
    Amazon Bedrock Converse API를 호출하여 LLM 응답을 받습니다.

    Args:
        prompt (str): 사용자 프롬프트
        system_prompt (str): 시스템 프롬프트 (선택)
        streaming (bool): True이면 스트리밍 모드로 토큰을 yield, False이면 전체 응답 반환

    Returns:
        str (streaming=False): LLM 응답 텍스트
        Generator (streaming=True): 토큰 스트림
    """
    model_id = os.environ.get("BEDROCK_MODEL_ID") or "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    region_name = os.environ.get("AWS_BEDROCK_REGION_NAME", "us-west-2")

    if streaming:
        return _call_bedrock_converse_streaming(prompt, system_prompt, model_id, region_name)
    else:
        return _call_bedrock_converse_sync(prompt, system_prompt, model_id, region_name)


def process_user_input(state: AgentState) -> AgentState:
    """
    사용자 입력을 분석하여 회사명과 연도를 추출합니다.
    복수 회사 ("삼성전자와 SK하이닉스", "삼성전자, LG전자") 를 지원합니다.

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

        # 대화 이력을 컨텍스트로 구성
        conversation_context = ""
        prior_messages = state["messages"][:-1]  # 마지막 메시지 제외
        if prior_messages:
            context_lines = []
            for msg in prior_messages[-6:]:  # 최근 6개까지만
                if isinstance(msg, HumanMessage):
                    context_lines.append(f"User: {msg.content[:200]}")
                elif isinstance(msg, AIMessage):
                    context_lines.append(f"Assistant: {msg.content[:200]}")
            if context_lines:
                conversation_context = "\n\nPrevious conversation:\n" + "\n".join(context_lines) + "\n"

        # LLM을 사용하여 회사명과 연도 추출 (복수 회사 지원)
        extraction_prompt = f"""Based on the system instructions, extract ALL company names and their corresponding years from the user's latest message.
If the user refers to a previous conversation (e.g., "방금", "아까", "그 회사"), use the conversation history to resolve the reference.
{conversation_context}
Latest user message: {user_query}

CRITICAL RULES:
1. Return ONLY a valid JSON object without any markdown formatting, code blocks, or explanations.
2. Do NOT use ```json or ``` markers. Return the raw JSON directly.
3. The "companies" field MUST be a JSON array, where each element has "company" and "year".
4. Each company name must be a SINGLE company. If the query mentions multiple companies (e.g. "삼성전자와 LG전자", "삼성전자, LG전자"), split them into separate entries.
5. Do NOT combine multiple company names into one string. "삼성전자와 LG전자" is TWO companies: "삼성전자" and "LG전자".
6. If all companies share the same year, repeat the year for each entry.

Format: {{"companies": [{{"company": "...", "year": "..."}}, ...]}}

Example 1 - Single company:
Input: "삼성전자의 2024년 재무 정보를 요약해 줘"
Response: {{"companies": [{{"company": "삼성전자", "year": "2024"}}]}}

Example 2 - Multiple companies with "와/과":
Input: "삼성전자와 LG전자의 2024년 재무 정보를 비교해줘"
Response: {{"companies": [{{"company": "삼성전자", "year": "2024"}}, {{"company": "LG전자", "year": "2024"}}]}}

Example 3 - Multiple companies with comma:
Input: "삼성전자, LG전자, SK하이닉스의 2023년 실적을 비교해줘"
Response: {{"companies": [{{"company": "삼성전자", "year": "2023"}}, {{"company": "LG전자", "year": "2023"}}, {{"company": "SK하이닉스", "year": "2023"}}]}}

Example 4 - Different years:
Input: "삼성전자의 2023년과 2024년 재무 정보를 비교해줘"
Response: {{"companies": [{{"company": "삼성전자", "year": "2023"}}, {{"company": "삼성전자", "year": "2024"}}]}}"""

        response = call_bedrock_converse(extraction_prompt, SYSTEM_INSTRUCTION, streaming=False)
        logger.info(f"[process_user_input] LLM 응답: {response}")

        # Markdown 코드 블록 제거 (```json ... ``` 또는 ``` ... ```)
        response_clean = response.strip()
        if response_clean.startswith("```"):
            lines = response_clean.split('\n')
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            response_clean = '\n'.join(lines).strip()

        # JSON 파싱
        extracted = json.loads(response_clean)

        # Check for authorization error from LLM
        if "error" in extracted:
            error_message = extracted["error"]
            logger.warning(f"LLM 권한 체크 실패: {error_message}")
            state["messages"].append(SystemMessage(content=error_message))
            return state

        companies_raw = extracted.get("companies", [])
        if not companies_raw:
            state["messages"].append(
                SystemMessage(content="회사명 또는 연도를 추출할 수 없습니다. 질의를 다시 확인해 주세요.")
            )
            return state

        companies = []
        for item in companies_raw:
            company_name = item.get("company", "").strip()
            bsns_year = item.get("year", "").strip()
            if not company_name or not bsns_year:
                logger.warning(f"회사명 또는 연도가 비어 있어 건너뜁니다: {item}")
                continue

            try:
                corp_code = get_corp_code(company_name)
            except (ValueError, Exception) as e:
                logger.warning(f"기업 코드 조회 실패: {company_name} - {str(e)}")
                state["messages"].append(
                    SystemMessage(content=f"기업 정보를 찾을 수 없습니다: {company_name}")
                )
                continue

            # 권한 확인
            if not check_authorization(user_groups=state.get("user_groups", []), corp_code=corp_code):
                state["messages"].append(
                    SystemMessage(content=f"'{company_name}'에 대한 권한이 없습니다. 관리자 인증이 필요합니다.")
                )
                continue

            companies.append(CompanyInfo(name=company_name, corp_code=corp_code, bsns_year=bsns_year))

        if not companies:
            state["messages"].append(
                SystemMessage(content="조회 가능한 기업이 없습니다. 기업명과 권한을 확인해 주세요.")
            )
            return state

        state["companies"] = companies

        # 하위 호환: 첫 번째 회사 정보를 corp_code/bsns_year에도 설정
        state["corp_code"] = companies[0]["corp_code"]
        state["bsns_year"] = companies[0]["bsns_year"]

        logger.info(f"추출된 기업 정보: {companies}")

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
    복수 회사를 순회하며 각각의 재무 데이터를 수집합니다.

    Args:
        state (AgentState): 현재 상태

    Returns:
        AgentState: 업데이트된 상태
    """
    try:
        companies = state.get("companies", [])

        if companies:
            # 복수 회사 지원
            financial_data_list = []
            for company in companies:
                logger.info(f"📊 OpenDART API 조회: {company['name']} (corp_code={company['corp_code']}, year={company['bsns_year']})")
                try:
                    financial_data = call_dart_api(company["corp_code"], company["bsns_year"])
                    financial_data_list.append({
                        "company_name": company["name"],
                        "bsns_year": company["bsns_year"],
                        "data": financial_data
                    })
                except Exception as e:
                    logger.error(f"{company['name']} 재무 데이터 조회 실패: {str(e)}")
                    state["messages"].append(
                        SystemMessage(content=f"{company['name']}의 재무 데이터 조회 중 오류가 발생했습니다: {str(e)}")
                    )

            state["financial_data_list"] = financial_data_list

            # 하위 호환: 단일 회사인 경우 financial_data에도 설정
            if len(financial_data_list) == 1:
                state["financial_data"] = financial_data_list[0]["data"]
            elif financial_data_list:
                state["financial_data"] = financial_data_list[0]["data"]

        elif state.get("corp_code") and state.get("bsns_year"):
            # 하위 호환: companies가 없지만 corp_code가 있는 경우 (기존 단일 회사 경로)
            logger.info(f"📊 OpenDART API 조회 (legacy): corp_code={state['corp_code']}, year={state['bsns_year']}")
            financial_data = call_dart_api(state["corp_code"], state["bsns_year"])
            state["financial_data"] = financial_data
            state["financial_data_list"] = [{
                "company_name": "unknown",
                "bsns_year": state["bsns_year"],
                "data": financial_data
            }]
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
    재무 데이터를 처리합니다.
    - skip_summary=True: 재무 데이터를 JSON 형태로 반환
    - skip_summary=False: LLM을 사용하여 재무 데이터를 요약

    복수 회사인 경우 비교 분석 지침을 추가합니다.

    Note: 이 함수는 스트리밍을 지원하지 않습니다.
    스트리밍은 agent.py에서 직접 Bedrock API를 호출하여 처리합니다.

    Args:
        state (AgentState): 현재 상태

    Returns:
        AgentState: 업데이트된 상태
    """
    try:
        financial_data_list = state.get("financial_data_list", [])

        # 하위 호환: financial_data_list가 없지만 financial_data가 있는 경우
        if not financial_data_list and state.get("financial_data"):
            financial_data_list = [{
                "company_name": "조회 기업",
                "bsns_year": state.get("bsns_year", ""),
                "data": state["financial_data"]
            }]

        if financial_data_list:
            financial_data_str = json.dumps(financial_data_list, ensure_ascii=False)

            # skip_summary가 True이면 raw 데이터를 반환
            if state.get("skip_summary", False):
                company_names = [item["company_name"] for item in financial_data_list]
                logger.info(f"📋 재무 데이터 원본 반환 (요약 건너뜀): {', '.join(company_names)}")
                state["messages"].append(
                    SystemMessage(content=json.dumps(financial_data_list, ensure_ascii=False, indent=2))
                )
            else:
                # LLM을 사용하여 요약
                company_names = [item["company_name"] for item in financial_data_list]
                logger.info(f"📝 재무 데이터 요약 중 ({', '.join(company_names)}): {len(financial_data_str)} 문자")

                # 초기 사용자 메시지 가져오기
                initial_user_message = ""
                for msg in state["messages"]:
                    if isinstance(msg, HumanMessage):
                        initial_user_message = msg.content
                        break

                # 사용자 그룹 컨텍스트 추가 (authorization check를 위해)
                user_groups = state.get("user_groups", [])
                user_auth_context = " ".join([f"[user: {group}]" for group in user_groups]) if user_groups else ""

                # 복수 기업/연도인 경우 비교 분석 지침 추가
                comparison_instruction = ""
                if len(financial_data_list) > 1:
                    comparison_instruction = """
추가 지침: 복수 기업 또는 복수 연도의 재무 데이터가 제공되었습니다.
각 기업/연도별로 개별 요약을 제공한 후, 마지막에 비교 분석 섹션을 추가하여 주요 지표를 비교해 주세요.
비교 시 표(table) 형식을 활용하면 더욱 좋습니다."""

                summary_prompt = f"""{SYSTEM_INSTRUCTION}
{comparison_instruction}
사용자 요청: {user_auth_context} {initial_user_message}
다음의 재무 데이터를 시스템 지침에 따라 분석하고 요약해주세요:
{financial_data_str}"""

                # 스트리밍 없이 전체 응답 반환 (비스트리밍 모드)
                response = call_bedrock_converse(summary_prompt, streaming=False)
                logger.info(f"[summarize_data] LLM 요약 완료")

                state["messages"].append(SystemMessage(content=response))
        else:
            state["messages"].append(
                SystemMessage(content="권한이 없거나 해당 질의에 대한 재무 데이터가 조회되지 않았습니다.")
            )

    except Exception as e:
        logger.error(f"데이터 처리 중 오류: {str(e)}")
        state["messages"].append(
            SystemMessage(content=f"데이터 처리 중 오류가 발생했습니다: {str(e)}")
        )

    return state


def create_opendart_graph() -> StateGraph:
    """
    OpenDART 재무 정보 조회 LangGraph 워크플로우를 생성합니다.

    워크플로우는 항상 동일한 구조를 가지며, skip_summary는 AgentState를 통해
    런타임에 제어됩니다. summarize_data 노드 내부에서 state.skip_summary를
    확인하여 요약 여부를 결정합니다.

    Returns:
        StateGraph: 컴파일된 LangGraph 워크플로우

    Workflow:
        process_input -> get_financial -> summarize -> END

        - process_input: 사용자 입력에서 회사명과 연도 추출
        - get_financial: OpenDART API를 통해 재무 데이터 조회
        - summarize: state.skip_summary에 따라 raw 데이터 반환 또는 LLM 요약
    """
    # StateGraph 생성
    workflow = StateGraph(AgentState)

    # 노드 추가
    workflow.add_node("process_input", process_user_input)
    workflow.add_node("get_financial", get_financial_data)
    workflow.add_node("summarize", summarize_data)

    # 시작점 설정
    workflow.set_entry_point("process_input")

    # 엣지 추가 - 항상 동일한 구조
    workflow.add_edge("process_input", "get_financial")
    workflow.add_edge("get_financial", "summarize")
    workflow.add_edge("summarize", END)

    # 워크플로우 컴파일
    return workflow.compile()
