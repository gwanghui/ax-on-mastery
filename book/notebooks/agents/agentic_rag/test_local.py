"""
Agentic RAG 로컬 테스트 스크립트

사전 준비:
  1. cp .env.sample .env  → 환경변수 설정
  2. pip install strands-agents strands-agents-bedrock boto3 langchain-core opensearch-py python-dotenv

사용법:
  cd book/notebooks/agents/agentic_rag
  python test_local.py
  python test_local.py --workspace-id <ID> --query "검색할 내용"
"""
import os
import sys
import json
import argparse
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logging.getLogger("botocore").setLevel(logging.WARNING)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from strands import Agent
from strands.models.bedrock import BedrockModel
from strands.models.model import CacheConfig

from agent import (
    search_workspace, search_web, SYSTEM_PROMPT,
    _verify_workspace, _retrieve_documents, ToolCallLimiter,
    DEFAULT_MODEL_ID, WEB_SEARCH_AVAILABLE,
)

logger = logging.getLogger("test_local")


def test_retrieval(workspace_id: str, query: str):
    """Subagent 모드 테스트 — LLM 없이 직접 검색."""
    print("=" * 60)
    print(f"TEST: Direct Retrieval (subagent mode)")
    print(f"  workspace: {workspace_id}")
    print(f"  query: {query}")
    print("=" * 60)

    workspace = _verify_workspace(workspace_id)
    print(f"✅ Workspace verified: {workspace.get('name')} ({workspace.get('engine')})")

    retrieval = _retrieve_documents(workspace_id, query)
    results = retrieval["results"]
    print(f"✅ Found {len(results)} documents (dupes removed: {retrieval['duplicates_removed']})")

    for doc in results:
        title = doc.get("title", "Untitled")
        content_preview = doc.get("content", "")[:200]
        print(f"\n  📄 {title}")
        print(f"     {content_preview}...")

    print()


def test_standalone(workspace_id: str, query: str):
    """Standalone 모드 테스트 — Strands Agent로 검색 + LLM 합성."""
    print("=" * 60)
    print(f"TEST: Standalone Agent")
    print(f"  workspace: {workspace_id}")
    print(f"  query: {query}")
    print("=" * 60)

    model = BedrockModel(
        model_id=DEFAULT_MODEL_ID,
        region_name="us-west-2",
        max_tokens=4096,
        temperature=0.3,
        cache_config=CacheConfig(strategy="auto"),
    )

    tools = [search_workspace, search_web] if WEB_SEARCH_AVAILABLE else [search_workspace]

    agent = Agent(
        model=model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        hooks=[ToolCallLimiter()],
    )

    agent.state.set("workspace_id", workspace_id)
    agent.state.set("_seen_doc_ids", [])

    result = agent(query)
    print(f"\n🤖 Agent Response:\n{result}\n")


def main():
    parser = argparse.ArgumentParser(description="Agentic RAG 로컬 테스트")
    parser.add_argument("--workspace-id", default=os.environ.get("WORKSPACE_ID", ""),
                        help="Workspace ID (or set WORKSPACE_ID env var)")
    parser.add_argument("--query", default=os.environ.get("TEST_QUERY", "이 문서의 주요 내용을 요약해줘"),
                        help="Test query")
    parser.add_argument("--mode", choices=["retrieval", "standalone", "both"], default="both",
                        help="Test mode")
    args = parser.parse_args()

    if not args.workspace_id:
        print("❌ workspace-id가 필요합니다.")
        print("   python test_local.py --workspace-id <ID>")
        print("   또는 .env에 WORKSPACE_ID 설정")
        sys.exit(1)

    print(f"\n🔍 Agentic RAG 로컬 테스트\n")

    if args.mode in ("retrieval", "both"):
        test_retrieval(args.workspace_id, args.query)

    if args.mode in ("standalone", "both"):
        test_standalone(args.workspace_id, args.query)

    print("=" * 60)
    print("✅ 테스트 완료")
    print("=" * 60)


if __name__ == "__main__":
    main()
