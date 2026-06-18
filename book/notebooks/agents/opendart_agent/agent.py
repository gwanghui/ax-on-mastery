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
import json
import os
from typing import Dict, Any, List
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from bedrock_agentcore import BedrockAgentCoreApp
import boto3

# .env 파일 로드 (AgentCore Runtime에서 환경변수 설정용)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv가 없으면 OS 환경변수만 사용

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
# skip_summary는 런타임에 AgentState를 통해 제어됨
graph = create_opendart_graph()
logger.info("✅ OpenDART LangGraph 워크플로우 초기화 완료")


@app.entrypoint
async def invoke(payload: Dict[str, Any], context: Any):
    """
    AgentCore 진입점 함수 (Async Streaming)

    이 함수는 AgentCore Runtime에 의해 호출되며, 실시간 스트리밍을 지원합니다.

    Args:
        payload (Dict[str, Any]): 요청 페이로드
            - prompt (str): 사용자 쿼리 (필수)
            - user_groups (List[str]): 사용자 그룹 목록 (선택, 기본값: [])
            - skip_summary (bool): 요약 건너뛰기 (선택, 기본값: False)
        context (Any): AgentCore 컨텍스트

    Yields:
        Dict[str, Any]: 스트리밍 청크
            - type: "content" | "metadata" | "result" | "error"
            - data: 청크 데이터

    Examples:
        >>> async for chunk in invoke({"prompt": "우리은행의 2024년 재무 정보를 알려줘"}, context):
        ...     print(chunk)
    """
    try:
        # 페이로드 로깅 (디버깅용)
        logger.info(f"📦 Received payload: {payload}")
        logger.info(f"🔑 Session ID: {context.session_id}")
        
        # 페이로드 파싱
        user_query = payload.get("prompt", "")
        if not user_query:
            user_query = payload.get("text", "")
        if not user_query and "data" in payload:
            user_query = payload.get("data", {}).get("text", "")

        if not user_query:
            logger.warning(f"⚠️ No prompt found in payload: {payload}")
            yield {
                "type": "error",
                "data": "오류: 사용자 쿼리(prompt)가 필요합니다.",
                "metadata": {"error": "missing_prompt"}
            }
            return

        user_groups = payload.get("userGroups", ["admin"])
        skip_summary = payload.get("skip_summary", False)
        conversation_history = payload.get("conversation_history", [])

        # 모델 ID 처리 (CAESAR에서 전달)
        model_id = payload.get("modelId")
        if not model_id:
            provider = payload.get("provider")
            model_name = payload.get("modelName")
            if provider and model_name:
                model_id = f"{provider}.{model_name}"
        
        # 환경 변수로 설정 (opendart_workflow.py에서 사용)
        if model_id:
            # CAESAR 형식 (bedrock.xxx) -> Bedrock API 형식 (xxx)
            bedrock_model_id = model_id.replace("bedrock.", "")
            os.environ["BEDROCK_MODEL_ID"] = bedrock_model_id
            logger.info(f"🎯 Using model from CAESAR: {bedrock_model_id}")
        else:
            bedrock_model_id = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
            logger.info("ℹ️ No model specified, using default from workflow")

        logger.info(f"🚀 OpenDART 에이전트 실행: query='{user_query}', groups={user_groups}")

        # 사용자 그룹 컨텍스트 추가
        user_auth_context = " ".join([f"[user: {group}]" for group in user_groups]) if user_groups else ""
        contexted_prompt = f"{user_auth_context} {user_query}".strip()

        # 초기 상태 생성 (대화 이력 포함)
        history_messages = []
        for msg in conversation_history:
            role = msg.get("role", "")
            content = msg.get("content", "")
            if role == "user":
                history_messages.append(HumanMessage(content=content))
            elif role == "assistant":
                history_messages.append(AIMessage(content=content))
        
        if history_messages:
            logger.info(f"📜 대화 이력 {len(history_messages)}개 메시지 로드")
        
        initial_state: AgentState = {
            "messages": history_messages + [HumanMessage(content=contexted_prompt)],
            "companies": [],
            "corp_code": "",
            "bsns_year": "",
            "user_groups": user_groups,
            "financial_data": {},
            "financial_data_list": [],
            "skip_summary": skip_summary
        }

        # LangGraph 워크플로우 실행 (비스트리밍 모드로 데이터 수집)
        # process_input과 get_financial 노드만 실행하여 재무 데이터 수집
        logger.info("📊 Step 1: 재무 데이터 수집 중...")
        final_state = graph.invoke(initial_state)
        
        # 재무 데이터 확인 (복수 회사 지원)
        financial_data_list = final_state.get("financial_data_list", [])
        # 하위 호환: financial_data_list가 없지만 financial_data가 있는 경우
        if not financial_data_list and final_state.get("financial_data"):
            financial_data_list = [{
                "company_name": "조회 기업",
                "bsns_year": final_state.get("bsns_year", ""),
                "data": final_state["financial_data"]
            }]

        if not financial_data_list:
            error_msg = "권한이 없거나 재무 데이터를 조회할 수 없습니다."
            for msg in final_state.get("messages", []):
                if isinstance(msg, SystemMessage):
                    error_msg = msg.content
                    break

            yield {
                "type": "error",
                "data": error_msg,
                "metadata": {"status": "no_data"}
            }
            return

        financial_data_str = json.dumps(financial_data_list, ensure_ascii=False)
        company_names = [item["company_name"] for item in financial_data_list]

        # Subagent mode (skip_summary=True): return compressed financial data
        if skip_summary:
            compressed = []
            for item in financial_data_list:
                fd = item.get("data", {})
                # 빈 값 항목 제거하여 토큰 절약
                if isinstance(fd, dict):
                    fd = {k: v for k, v in fd.items() if v not in ("", None, [], {})}
                compressed.append({
                    "company_name": item["company_name"],
                    "bsns_year": item.get("bsns_year", ""),
                    "data": fd,
                })
            compressed_str = json.dumps(compressed, ensure_ascii=False)
            logger.info(f"📋 [Subagent] 재무 데이터 반환 ({', '.join(company_names)}): {len(financial_data_str)} → {len(compressed_str)} 문자")
            yield {
                "type": "result",
                "data": compressed_str,
                "metadata": {
                    "mode": "subagent",
                    "companies": company_names,
                    "bsns_year": final_state.get("bsns_year", ""),
                }
            }
            return

        # Standalone mode: stream LLM summary of financial data
        logger.info(f"📝 Step 2: 재무 데이터 스트리밍 요약 중 ({', '.join(company_names)})...")

        from opendart_workflow import SYSTEM_INSTRUCTION
        import boto3

        # 복수 기업/연도인 경우 비교 분석 지침 추가
        comparison_instruction = ""
        if len(financial_data_list) > 1:
            comparison_instruction = """
추가 지침: 복수 기업 또는 복수 연도의 재무 데이터가 제공되었습니다.
각 기업/연도별로 개별 요약을 제공한 후, 마지막에 비교 분석 섹션을 추가하여 주요 지표를 비교해 주세요.
비교 시 표(table) 형식을 활용하면 더욱 좋습니다."""

        # 사용자 그룹 컨텍스트 포함 (authorization check를 위해)
        summary_prompt = f"""{SYSTEM_INSTRUCTION}
{comparison_instruction}
사용자 요청: {contexted_prompt}
다음의 재무 데이터를 시스템 지침에 따라 분석하고 요약해주세요:
{financial_data_str}"""

        # Bedrock Converse Stream API를 직접 호출하여 토큰 스트리밍
        final_response = ""

        # Bedrock client 생성
        region_name = os.environ.get("AWS_BEDROCK_REGION_NAME", "us-west-2")
        bedrock = boto3.client('bedrock-runtime', region_name=region_name)

        # 대화 이력을 Bedrock converse 형식으로 변환
        converse_messages = []
        for msg in conversation_history:
            role = msg.get("role", "")
            content = msg.get("content", "")
            if role in ("user", "assistant") and content:
                converse_messages.append({
                    "role": role,
                    "content": [{"text": content}]
                })

        # 현재 요청 추가
        converse_messages.append({
            "role": "user",
            "content": [{"text": summary_prompt}]
        })

        # 스트리밍 요청
        streaming_response = bedrock.converse_stream(
            modelId=bedrock_model_id,
            messages=converse_messages,
            system=[{"text": SYSTEM_INSTRUCTION}, {"cachePoint": {"type": "default"}}] if SYSTEM_INSTRUCTION else None,
            inferenceConfig={
                "maxTokens": 2000,
                "temperature": 0.7,
            }
        )

        # 스트림에서 토큰 추출 및 전송
        for chunk in streaming_response.get('stream', []):
            if 'contentBlockDelta' in chunk:
                delta = chunk['contentBlockDelta']['delta']
                if 'text' in delta:
                    token = delta['text']
                    yield {
                        "type": "content",
                        "data": token
                    }
                    final_response += token

        logger.info(f"✅ OpenDART 에이전트 실행 완료 ({', '.join(company_names)}): {len(final_response)} 문자 응답")

        # 최종 결과 메타데이터
        yield {
            "type": "result",
            "data": final_response,
            "metadata": {
                "model_used": bedrock_model_id,
                "response_length": len(final_response),
                "companies": company_names,
                "corp_code": final_state.get("corp_code", ""),
                "bsns_year": final_state.get("bsns_year", "")
            }
        }

    except Exception as e:
        logger.error(f"❌ OpenDART 에이전트 실행 중 오류: {str(e)}", exc_info=True)
        yield {
            "type": "error",
            "data": f"오류가 발생했습니다: {str(e)}",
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
