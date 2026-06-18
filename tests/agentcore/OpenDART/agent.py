"""
OpenDART 재무 정보 조회 AgentCore 진입점

이 모듈은 Amazon Bedrock AgentCore의 진입점으로,
LangGraph 워크플로우를 실행하여 사용자 쿼리에 응답합니다.

사용법:
    agentcore dev  # 로컬 개발 서버 시작
    agentcore deploy  # AgentCore Runtime에 배포
    agentcore invoke '{"prompt": "우리은행의 2024년 재무 정보를 알려줘", "user_groups": ["admin"]}'
"""
import logging
from typing import Dict, Any, List
from langchain_core.messages import HumanMessage
from bedrock_agentcore import BedrockAgentCoreApp

from opendart_workflow import create_opendart_graph, AgentState

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# BedrockAgentCoreApp 인스턴스 생성
app = BedrockAgentCoreApp()

# LangGraph 워크플로우 생성 (모듈 로드 시 한 번만 생성)
graph = create_opendart_graph(skip_summary=False)
logger.info("✅ OpenDART LangGraph 워크플로우 초기화 완료")


@app.entrypoint
def invoke(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    AgentCore 진입점 함수

    이 함수는 AgentCore Runtime에 의해 호출됩니다.

    Args:
        payload (Dict[str, Any]): 요청 페이로드
            - prompt (str): 사용자 쿼리 (필수)
            - user_groups (List[str]): 사용자 그룹 목록 (선택, 기본값: [])
            - skip_summary (bool): 요약 건너뛰기 (선택, 기본값: False)

    Returns:
        Dict[str, Any]: 응답
            - response (str): 에이전트 응답
            - metadata (Dict): 메타데이터 (회사 코드, 연도 등)

    Examples:
        >>> invoke({"prompt": "우리은행의 2024년 재무 정보를 알려줘", "user_groups": ["admin"]})
        {
            "response": "우리은행의 2024년 재무 정보는 다음과 같습니다...",
            "metadata": {
                "corp_code": "00123456",
                "year": "2024"
            }
        }
    """
    try:
        # 페이로드 파싱
        data = payload.get("data", {})
        user_query = data.get("text", "")
        user_groups = payload.get("userGroups", ["admin"])
        skip_summary = payload.get("skip_summary", False)

        if not user_query:
            return {
                "response": "오류: 사용자 쿼리(prompt)가 필요합니다.",
                "metadata": {"error": "missing_prompt"}
            }

        logger.info(f"🚀 OpenDART 에이전트 실행: query='{user_query}', groups={user_groups}")

        # 사용자 그룹 컨텍스트 추가
        user_auth_context = " ".join([f"[user: {group}]" for group in user_groups]) if user_groups else ""
        contexted_prompt = f"{user_auth_context} {user_query}".strip()

        # 초기 상태 생성
        initial_state: AgentState = {
            "messages": [HumanMessage(content=contexted_prompt)],
            "corp_code": "",
            "bsns_year": "",
            "user_groups": user_groups,
            "financial_data": {},
            "skip_summary": skip_summary
        }

        # LangGraph 워크플로우 실행
        final_state = graph.invoke(initial_state)

        # 마지막 메시지 추출
        last_message = final_state["messages"][-1]
        response_text = last_message.content if hasattr(last_message, 'content') else str(last_message)

        logger.info(f"✅ OpenDART 에이전트 실행 완료: {len(response_text)} 문자 응답")

        # 응답 생성
        result = {
            "response": response_text,
            "metadata": {
                "corp_code": final_state.get("corp_code", ""),
                "year": final_state.get("bsns_year", ""),
                "has_financial_data": bool(final_state.get("financial_data"))
            }
        }

        return result

    except Exception as e:
        logger.error(f"❌ OpenDART 에이전트 실행 중 오류: {str(e)}", exc_info=True)
        return {
            "response": f"오류가 발생했습니다: {str(e)}",
            "metadata": {"error": str(e)}
        }


# AgentCore CLI를 위한 표준 인터페이스
def lambda_handler(event: Dict[str, Any], context: Any = None) -> Dict[str, Any]:
    """
    AWS Lambda 핸들러 (AgentCore Runtime에서 호출)

    Args:
        event (Dict[str, Any]): Lambda 이벤트
        context (Any): Lambda 컨텍스트

    Returns:
        Dict[str, Any]: Lambda 응답
    """
    return invoke(event)


if __name__ == "__main__":
    # AgentCore 개발 서버 실행
    app.run()
