import os
import sys
import asyncio

here = os.path.dirname(__file__)
sys.path.append(here + "/../../src/lambda/python-sdk/python")

# (2025-07-08) KSH: .env 파일 Fallback
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(here, "../../.env"), override=True)

from genai_core.workspaces import get_workspace
from genai_core.langchain.workspace_retriever import WorkspaceRetriever

import tempfile
from datetime import datetime

import argparse
from mcp.server.fastmcp import FastMCP
import logging

# 임시 디렉토리에 로그 파일 경로 설정
log_file_path = os.path.join(tempfile.gettempdir(), 'rag-mcp-server.log')

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file_path),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('rag-mcp-server')

import socket


def find_free_port(start_port=8000, max_tries=100):
    port = start_port
    for _ in range(max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("", port))
                return port
            except OSError:
                port += 1
    raise RuntimeError("사용 가능한 포트를 찾을 수 없습니다.")


port = find_free_port()

mcp = FastMCP("AxOnMastery RAG (Retrieval-Augmented Generation) Question Answering", port=port)


@mcp.tool()
async def query_rag(query: str) -> list[str]:
    """회사의 상품이나 서비스에 관련된 RAG 쿼리를 처리하는 함수입니다.
    Args:
            query (str): RAG 쿼리
    Returns:
            list[str]: RAG 쿼리 결과
    """
    logger.info(f"Received query: {query}", extra={
        "tool_name": "query_rag",
        "query": query,
        "timestamp": datetime.now().isoformat()
    })

    workspace_id = os.environ.get("WORKSPACE_ID")
    if not workspace_id:
        logger.error("WORKSPACE_ID is not set in the environment variables.")
        raise ValueError("Error: WORKSPACE_ID is not set.")

    logger.info(f"Workspace ID: {workspace_id}", extra={
        "tool_name": "query_rag",
        "workspace_id": workspace_id,
        "timestamp": datetime.now().isoformat()
    })
    workspace_retriever = WorkspaceRetriever(workspace_id=workspace_id, search_limit=5)
    documents = workspace_retriever._get_relevant_documents(query=query, run_manager=None)

    # "page_content" 필드만 추출하여 리스트로 변환
    results = [doc.page_content for doc in documents]
    return results


def run_server(transport: str = "stdio"):
    """MCP 서버를 실행합니다.
    Args:
            transport (str): 통신 방식 (stdio 또는 sse)
    """
    mcp.run(transport=transport)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="RAG 실행 MCP 서버")
    # 프로토콜: stdio 또는 sse
    parser.add_argument(
        "-p",
        "--protocol",
        type=str,
        default="sse",
        choices=["stdio", "sse"],
        help="통신 방식 [sse or stdio] (기본값: stdio)"
    )
    # .env 파일 경로
    parser.add_argument(
        "-e",
        "--env",
        type=str,
        default=os.path.join(os.path.dirname(__file__), "../../.env"),
        help=".env 파일의 경로 (기본값: 프로젝트 루트 경로의 .env)",
    )
    # 테스트 모드
    parser.add_argument(
        "-t",
        "--test",
        type=bool,
        default=False,
        help="테스트 모드 (기본값: False)",
    )
    # 워크스페이스 ID: MCP 모드일 때는 환경 변수로 지정됨
    parser.add_argument(
        "-w",
        "--workspace_id",
        type=str,
        default=None,
        help="워크스페이스 ID (기본값: None)",
    )
    # 쿼리: MCP 모드일 때는 LLM에 의해 지정됨
    parser.add_argument(
        "-q",
        "--query",
        type=str,
        default="상품을 소개해 주세요.",
        help="RAG 쿼리 (기본값: 상품을 소개해 주세요.)",
    )

    args = parser.parse_args()
    print(f"Loading environment variables from {args.env}")
    from dotenv import load_dotenv

    load_dotenv(dotenv_path=args.env, override=True)

    if args.workspace_id:
        os.environ["WORKSPACE_ID"] = args.workspace_id

    print("############## Environment Variables: ##############")
    for key in sorted(os.environ.keys()):
        print(f"{key}: {os.environ[key]}")
    print("############## End of Environment Variables ##############")

    if args.test:
        # 테스트 모드인 경우, "query_rag" 함수를 직접 호출하여 테스트합니다.
        test_query = args.query
        result = asyncio.run(query_rag(test_query))
        print(f"Test query: {test_query}")
        print(f"Test result: {result}")
    else:
        # 테스트 모드가 아닌 경우, MCP 서버를 실행합니다.
        print("Starting MCP server...")
        run_server(transport=args.protocol)
