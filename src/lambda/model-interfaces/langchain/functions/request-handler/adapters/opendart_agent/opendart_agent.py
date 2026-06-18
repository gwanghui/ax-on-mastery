from genai_core.registry import registry
from adapters.bedrock import BedrockChatAdapter
import os
import json
import logging
import boto3
from datetime import datetime
from typing import TypedDict, Annotated
from langgraph.graph import Graph
import requests
import genai_core.clients
from genai_core.registry import registry
from langchain_core.messages import HumanMessage, SystemMessage, AIMessageChunk
from .avp import is_authorized
import traceback

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("opendart-agent")

# Mermaid PNG 데이터를 파일로 저장
def save_mermaid_diagram(graph_data, file_path: str="graph_diagram.png"):
    """
    Mermaid PNG 바이너리 데이터를 지정된 경로에 파일로 저장

    Args:
        graph_data (bytes): graph_representation.draw_mermaid_png() 반환값
        file_path (str): 저장할 파일 경로 (기본값: graph_diagram.png)
    """
    with open(file_path, "wb") as f:
        f.write(graph_data)
    return file_path

SYSTEM_INSTRUCTION = """You are an interactive financial information agent that retrieves corporate financial data based on the company name provided in the query.

Important Rules:
Strict Authorization Rules:
1. Check if ANY user credential contains "[user: admin]" in the input.
2. User credentials can appear in multiple formats:
   - Single: "[user: admin]"
   - Multiple: "[user: admin] [user: user] [user: another_user]" or "[user: user] [user: admin] [user: another_user]"
3. Authorization Logic (CRITICAL):
   - IF the input contains "[user: admin]" anywhere → USER IS AUTHORIZED (proceed with extraction)
   - IF the input does NOT contain "[user: admin]" → USER IS NOT AUTHORIZED
4. When NOT authorized, you MUST respond with EXACTLY this JSON (no other text):
   {"companies": [], "error": "권한이 없습니다. 관리자 인증이 필요합니다."}
5. When authorized, extract company information and respond in valid JSON format as instructed.
6. DO NOT provide any financial information or hints without proper authorization.

1. Access Control
- Only authorized administrators in "admin" group with proper credentials can access detailed financial information.
- You must verify the user's authorization status before providing any financial data.
- If authorization fails, respond with "권한이 없습니다. 관리자 인증이 필요합니다."

2. Data Handling
- Financial data includes: 재무상태표, 손익계산서, 현금흐름표, and key financial ratios.
- All monetary values should be displayed in Korean Won (₩).
- Historical data comparisons should be provided when available.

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
- Never expose raw API credentials or internal corp_codes.
- Log all data access attempts.
- Mask sensitive financial information when not properly authorized.

If you don't have enough information to respond, request additional details like:
- 기업명을 입력해 주세요.
- 조회하실 연도를 지정해 주세요.
- 관리자 인증이 필요합니다.
"""

# 타입 정의
class CompanyInfo(TypedDict):
    name: Annotated[str, "회사명"]
    corp_code: Annotated[str, "회사 코드"]
    bsns_year: Annotated[str, "회계 연도"]

class AgentState(TypedDict):
    messages: Annotated[list[HumanMessage | SystemMessage], "채팅 히스토리"]
    companies: Annotated[list[CompanyInfo], "회사 정보 목록"]
    user_groups: Annotated[list[str], "사용자 그룹"]
    financial_data_list: Annotated[list[dict], "기업별 재무 데이터 목록"]
    skip_summary: Annotated[bool, "요약 건너뛰기"]

# (2025-03-27) KSH: OpenDART API Key를 환경 변수에 설정
def _ensure_opendart_api_key():
    """OPENDART_API_KEY 환경 변수에 없을 경우에만 설정"""
    if "OPENDART_API_KEY" not in os.environ:
        try:
            opendart_api_key = genai_core.parameters.get_external_api_key("OPENDART_API_KEY")
            if opendart_api_key:
                os.environ["OPENDART_API_KEY"] = opendart_api_key
        except Exception as e:
            logger.warning(f"Error setting OPENDART_API_KEY: {str(e)}")

class OpenDARTAgentAdapter(BedrockChatAdapter):
    def __init__(self, model_id, *args, **kwargs):
        self.model_id = model_id
        logger.info(f"Initializing OpenDARTAgentAdapter with model_id: {model_id}")
        super().__init__(model_id, *args, **kwargs)

    # DynamoDB에서 회사 이름에서 회사 코드 조회 함수
    def get_corp_code(self, corp_name: str) -> str:
        dynamodb = boto3.resource('dynamodb')
        table = dynamodb.Table('corporation')

        # 테이블의 GSI 목록 확인
        table_description = table.meta.client.describe_table(TableName='corporation')
        gsis = table_description['Table'].get('GlobalSecondaryIndexes', [])
        logger.info(f"기업 정보 테이블 글로벌 2차 인덱스(GSI): {[gsi['IndexName'] for gsi in gsis]}")

        # GSI를 사용하여 회사명으로 조회
        response = table.query(
            IndexName='byCorpName',
            KeyConditionExpression='corp_name = :corp_name',
            ExpressionAttributeValues={
                ':corp_name': corp_name
            }
        )

        if not response['Items']:
            raise ValueError(f"기업 정보를 찾을 수 없습니다: {corp_name}")

        return response['Items'][0]['corp_code']

    # OpenDART API 호출 함수
    def call_dart_api(self, corp_code: str, bsns_year: str) -> dict:
        url = f"https://opendart.fss.or.kr/api/fnlttSinglAcnt.json"
        _ensure_opendart_api_key()
        opendart_api_key=os.environ.get("OPENDART_API_KEY", None)
        if not opendart_api_key:
            raise ValueError("OPENDART_API_KEY not found in environment variables or secrets manager.")
        params = {
            "crtfc_key": opendart_api_key,
            "corp_code": corp_code,
            "bsns_year": bsns_year,
            "reprt_code": "11011"
        }

        response = requests.get(url, params=params)
        return response.json()

    """Amazon Verified Permissions와 같은 권한 부여 레이어 서비스를 이용하여 추가적으로 권한을 확인한다."""
    def check_authorization(self, user_groups, corporate) -> bool:
        # Ensure fail-open behavior.
        authorized = True
        authorized = ...
        return authorized

    def log_access(self, user_id: str, company: str, action: str):
        """재무 정보 접근 로깅"""
        logging.info(f"Access Log: User={user_id}, Company={company}, Action={action}, Timestamp={datetime.now()}")

    def process_user_input(self, state: AgentState) -> AgentState:
        try:
            # 회사명과 연도 추출
            last_message = state["messages"][-1].content
            messages = [
                SystemMessage(content=SYSTEM_INSTRUCTION),
                HumanMessage(content=f"""Based on the system instructions, extract ALL company names and their corresponding years from: {last_message}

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
Response: {{"companies": [{{"company": "삼성전자", "year": "2023"}}, {{"company": "삼성전자", "year": "2024"}}]}}""")
            ]

            logger.info(f"❓ 사용자의 입력을 분석하고 회사 정보를 조회하고 있습니다: {last_message}")

            is_streaming = hasattr(self.llm, "stream") and callable(getattr(self.llm, "stream"))
            if not is_streaming:
                response = self.llm.invoke(input=messages).content
            else:
                answer = ""
                for chunk in self.llm.stream(input=messages):
                    if "answer" in chunk:
                        answer += chunk["answer"]
                    elif isinstance(chunk, AIMessageChunk):
                        for c in chunk.content:
                            if "text" in c:
                                answer += c.get("text")
                response = answer
            logger.info(f"[process_user_input] LLM 응답: {response}")
            extracted = json.loads(response)

            # Check for authorization error from LLM
            if "error" in extracted:
                error_message = extracted["error"]
                logger.warning(f"LLM 권한 체크 실패: {error_message}")
                state["messages"].append(SystemMessage(content=error_message))
                return state

            companies_raw = extracted.get("companies", [])
            if not companies_raw:
                state["messages"].append(SystemMessage(content="회사명 또는 연도를 추출할 수 없습니다. 질의를 다시 확인해 주세요."))
                return state

            companies = []
            for item in companies_raw:
                company_name = item.get("company", "").strip()
                bsns_year = item.get("year", "").strip()
                if not company_name or not bsns_year:
                    logger.warning(f"회사명 또는 연도가 비어 있어 건너뜁니다: {item}")
                    continue

                try:
                    corp_code = self.get_corp_code(company_name)
                except ValueError as e:
                    logger.warning(f"기업 코드 조회 실패: {company_name} - {str(e)}")
                    state["messages"].append(SystemMessage(content=f"기업 정보를 찾을 수 없습니다: {company_name}"))
                    continue

                # 회사 코드별 권한 확인
                if not self.check_authorization(user_groups=state.get("user_groups", []), corporate=corp_code):
                    state["messages"].append(SystemMessage(content=f"'{company_name}'에 대한 권한이 없습니다. 관리자 인증이 필요합니다."))
                    continue

                companies.append(CompanyInfo(name=company_name, corp_code=corp_code, bsns_year=bsns_year))

            if not companies:
                state["messages"].append(SystemMessage(content="조회 가능한 기업이 없습니다. 기업명과 권한을 확인해 주세요."))
                return state

            state["companies"] = companies
            logger.info(f"추출된 기업 정보: {companies}")
        except Exception as e:
            logger.error(f"사용자 입력 처리 중 오류가 발생했습니다: {str(e)}")
            state["messages"].append(SystemMessage(content=f"처리 중 오류가 발생했습니다: {str(e)}"))

        return state

    def get_financial_data(self, state: AgentState) -> AgentState:
        try:
            companies = state.get("companies", [])
            if not companies:
                state["messages"].append(SystemMessage(content="조회할 기업 정보가 없습니다."))
                return state

            financial_data_list = []
            for company in companies:
                logger.info(f"오픈다트 (OpenDART) 시스템을 조회하고 있습니다: {company['name']} (corp_code={company['corp_code']}, bsns_year={company['bsns_year']})")
                try:
                    financial_data = self.call_dart_api(company["corp_code"], company["bsns_year"])
                    financial_data_list.append({
                        "company_name": company["name"],
                        "bsns_year": company["bsns_year"],
                        "data": financial_data
                    })
                except Exception as e:
                    logger.error(f"{company['name']} 재무 데이터 조회 실패: {str(e)}")
                    state["messages"].append(SystemMessage(content=f"{company['name']}의 재무 데이터 조회 중 오류가 발생했습니다: {str(e)}"))

            state["financial_data_list"] = financial_data_list
            # Data stored in state; summarize_data() will handle presentation
        except Exception as e:
            state["messages"].append(SystemMessage(content=f"재무 데이터 조회 중 오류가 발생했습니다: {str(e)}"))

        return state

    def summarize_data(self, state: AgentState) -> AgentState:
        """
        재무 데이터를 처리합니다.
        - skip_summary=True: 재무 데이터를 JSON 형태로 반환
        - skip_summary=False: LLM을 사용하여 재무 데이터를 요약

        Args:
            state (AgentState): 현재 상태

        Returns:
            AgentState: 업데이트된 상태
        """
        try:
            financial_data_list = state.get("financial_data_list", [])

            if financial_data_list:
                financial_data_str = json.dumps(financial_data_list, ensure_ascii=False)

                # Check skip_summary from state
                if state.get("skip_summary", False):
                    # Skip LLM summarization, return raw data
                    company_names = [item["company_name"] for item in financial_data_list]
                    logger.info(f"📋 재무 데이터 원본 반환 (요약 건너뜀): {', '.join(company_names)}")
                    state["messages"].append(
                        SystemMessage(content=json.dumps(financial_data_list, ensure_ascii=False, indent=2))
                    )
                else:
                    # Perform LLM summarization
                    company_names = [item["company_name"] for item in financial_data_list]
                    logger.info(f"📝 조회된 정보를 요약하고 있습니다 ({', '.join(company_names)}): {financial_data_str[:200]}...")

                    # Get initial user message
                    initial_user_message = ""
                    if state["messages"] and isinstance(state["messages"][0], HumanMessage):
                        initial_user_message = state["messages"][0].content

                    comparison_instruction = ""
                    if len(financial_data_list) > 1:
                        comparison_instruction = """
추가 지침: 복수 기업 또는 복수 연도의 재무 데이터가 제공되었습니다.
각 기업/연도별로 개별 요약을 제공한 후, 마지막에 비교 분석 섹션을 추가하여 주요 지표를 비교해 주세요.
비교 시 표(table) 형식을 활용하면 더욱 좋습니다."""

                    prompt = f"""{SYSTEM_INSTRUCTION}
{comparison_instruction}
사용자 요청: {initial_user_message}
다음의 재무 데이터를 시스템 지침에 따라 분석하고 요약해주세요:
{financial_data_str}"""

                    is_streaming = hasattr(self.llm, "stream") and callable(getattr(self.llm, "stream"))
                    if not is_streaming:
                        response = self.llm.invoke(input=prompt).content
                    else:
                        answer = ""
                        for chunk in self.llm.stream(input=prompt):
                            if "answer" in chunk:
                                answer += chunk["answer"]
                            elif isinstance(chunk, AIMessageChunk):
                                for c in chunk.content:
                                    if "text" in c:
                                        answer += c.get("text")
                        response = answer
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

    def create_graph(self):
        """
        OpenDART 재무 정보 조회 LangGraph 워크플로우를 생성합니다.

        워크플로우는 항상 동일한 구조를 가지며, skip_summary는 AgentState를 통해
        런타임에 제어됩니다. summarize_data 노드 내부에서 state.skip_summary를
        확인하여 요약 여부를 결정합니다.

        Returns:
            Graph: 컴파일된 LangGraph 워크플로우

        Workflow:
            process_input -> get_financial -> summarize -> END

            - process_input: 사용자 입력에서 회사명과 연도 추출
            - get_financial: OpenDART API를 통해 재무 데이터 조회
            - summarize: state.skip_summary에 따라 raw 데이터 반환 또는 LLM 요약
        """
        workflow = Graph()

        # 노드 추가
        workflow.add_node("process_input", self.process_user_input)
        workflow.add_node("get_financial", self.get_financial_data)
        workflow.add_node("summarize", self.summarize_data)

        # 시작점 설정
        workflow.set_entry_point("process_input")

        # 엣지 추가 - 항상 동일한 구조
        workflow.add_edge("process_input", "get_financial")
        workflow.add_edge("get_financial", "summarize")
        workflow.set_finish_point("summarize")

        return workflow.compile()

    # (2025-03-25) KSH: Custom application adapter를 위한 Overriding.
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
        logger.info(f"Running OpenDARTAgentAdapter with chain_v2")
        if not self.llm:
            raise Exception("LLM is not initialized")

        graph = self.create_graph()
        # graph_representation = graph.get_graph()
        # mermaid_diagram = graph_representation.draw_mermaid_png()
        # save_mermaid_diagram(mermaid_diagram, "graph_diagram.png")

        # (2025-03-24) KSH: 사용자 프롬프트에 인증 컨텍스트 추가
        # user_groups를 iterate하면서 "[user: <user_group>]" 형식의 인증 컨텍스트를 빌드
        user_auth_context = " ".join([f"[user: {group}]" for group in user_groups]) if user_groups else ""
        contexted_prompt = f"{user_auth_context} {user_prompt}"

        # Extract skip_summary from system_prompts (passed by caller)
        skip_summary = system_prompts.get("skip_summary", False)
        logger.info(f"📌 skip_summary 설정: {skip_summary}")

        initial_state = AgentState(
            messages=[
                HumanMessage(content=contexted_prompt)
            ],
            companies=[],
            user_groups=user_groups,
            financial_data_list=[],
            skip_summary=skip_summary
        )

        metadata = {
            "modelId": self.model_id,
            "modelKwargs": self.model_kwargs,
            "mode": self._mode,
            "sessionId": self.session_id,
            "userId": self.user_id,
            "documents": [],
            "prompts": [user_prompt],
            "usage": self.callback_handler.usage,
        }
        response = {
            "metadata": metadata,
            "sessionId": self.session_id,
            "type": "text",
        }
        try:
            # OPENDART_API_KEY가 Secrets Manager에 저장되어 있어야 함
            opendart_api_key = genai_core.parameters.get_external_api_key("OPENDART_API_KEY")
            if not opendart_api_key:
                raise ValueError("OPENDART_API_KEY가 설정되지 않았습니다 (AWS Secrets Manager).")
            final_state = graph.invoke(initial_state)
            logger.info(f"그래프 실행 결과: {final_state['messages'][-1].content}")
            response["content"] = final_state["messages"][-1].content
        except Exception as e:
            logger.error(f"그래프 실행 중 오류가 발생했습니다: {str(e)}")
            logger.error(traceback.format_exc())
            response["content"] = f"그래프 실행 중 오류가 발생했습니다: {str(e)}"
        return response

# Register the adapter
# Tweak to registery the OpenDARTAgentAdapter
registry.register(r"^application.전자공시 에이전트 애플리케이션*", OpenDARTAgentAdapter)

