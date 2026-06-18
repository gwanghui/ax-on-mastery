"""
OpenDART Agent 로컬 테스트 스크립트

사전 준비:
  1. cp .env.example .env  → 환경변수 설정
  2. pip install boto3 langgraph langchain-core python-dotenv

사용법:
  cd book/notebooks/agents/opendart_agent
  python test_local.py
  python test_local.py --query "삼성전자의 2024년 재무 정보를 요약해줘"
  python test_local.py --query "삼성전자와 SK하이닉스 2024년 비교" --mode subagent
"""
import os
import sys
import json
import argparse
import logging
import asyncio

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logging.getLogger("botocore").setLevel(logging.WARNING)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logger = logging.getLogger("test_local")


def test_workflow(query: str):
    """LangGraph workflow만 테스트 — 회사명 추출 + 재무 데이터 조회."""
    print("=" * 60)
    print(f"TEST: Workflow (process_input → get_financial)")
    print(f"  query: {query}")
    print("=" * 60)

    from opendart_workflow import create_opendart_graph, AgentState
    from langchain_core.messages import HumanMessage

    graph = create_opendart_graph()

    state: AgentState = {
        "messages": [HumanMessage(content=f"[user: admin] {query}")],
        "companies": [],
        "corp_code": "",
        "bsns_year": "",
        "user_groups": ["admin"],
        "financial_data": {},
        "financial_data_list": [],
        "skip_summary": True,
    }

    result = graph.invoke(state)

    companies = result.get("companies", [])
    data_list = result.get("financial_data_list", [])

    print(f"\n✅ 추출된 기업: {companies}")
    print(f"✅ 재무 데이터: {len(data_list)}건")

    for item in data_list:
        name = item.get("company_name", "?")
        year = item.get("bsns_year", "?")
        data = item.get("data", {})
        print(f"\n  📊 {name} ({year}년)")
        print(f"     항목 수: {len(data)}")
        if data:
            first_key = list(data.keys())[0]
            print(f"     예시: {first_key} = {str(data[first_key])[:100]}")

    print()


async def test_agent(query: str, mode: str = "standalone"):
    """전체 agent 테스트 — AgentCore entrypoint 시뮬레이션."""
    print("=" * 60)
    print(f"TEST: Agent ({mode} mode)")
    print(f"  query: {query}")
    print("=" * 60)

    from agent import invoke

    class FakeContext:
        session_id = "test-local"

    payload = {
        "prompt": query,
        "userGroups": ["admin"],
        "skip_summary": mode == "subagent",
        "mode": mode,
    }

    async for chunk in invoke(payload, FakeContext()):
        chunk_type = chunk.get("type", "?")
        data = chunk.get("data", "")

        if chunk_type == "content":
            print(data, end="", flush=True)
        elif chunk_type == "result":
            if len(data) > 500:
                print(f"\n\n📋 Result ({len(data)} chars):")
                print(data[:500] + "...")
            else:
                print(f"\n\n📋 Result: {data}")
        elif chunk_type == "error":
            print(f"\n❌ Error: {data}")
        elif chunk_type == "thinking":
            print(f"  💭 {data}")

    print()


def main():
    parser = argparse.ArgumentParser(description="OpenDART Agent 로컬 테스트")
    parser.add_argument("--query", default="삼성전자의 2024년 재무 정보를 요약해줘",
                        help="Test query")
    parser.add_argument("--mode", choices=["workflow", "standalone", "subagent", "all"], default="all",
                        help="Test mode")
    args = parser.parse_args()

    print(f"\n📊 OpenDART Agent 로컬 테스트\n")

    if args.mode in ("workflow", "all"):
        test_workflow(args.query)

    if args.mode in ("standalone", "all"):
        asyncio.run(test_agent(args.query, "standalone"))

    if args.mode in ("subagent", "all"):
        asyncio.run(test_agent(args.query, "subagent"))

    print("=" * 60)
    print("✅ 테스트 완료")
    print("=" * 60)


if __name__ == "__main__":
    main()
