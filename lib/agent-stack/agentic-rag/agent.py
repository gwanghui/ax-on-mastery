"""
Agentic RAG Agent — Strands + Bedrock AgentCore Runtime

Retrieves and analyzes workspace documents using semantic search,
with optional web search fallback. Supports standalone and subagent modes.

Architecture:
  - Standalone: Strands Agent with search tools → LLM synthesis with citations
  - Subagent: Direct retriever call → raw documents (no LLM, minimal latency)
"""
import os
import sys
import json
import logging
from typing import Dict, Any

import boto3
from strands import Agent, tool
from strands.models.bedrock import BedrockModel
from strands.models.model import CacheConfig
from strands.hooks import BeforeInvocationEvent, BeforeToolCallEvent, HookProvider, HookRegistry
from bedrock_agentcore.runtime import BedrockAgentCoreApp

from rag_lite import WorkspaceRetriever

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("agentic_rag")
logging.getLogger("botocore").setLevel(logging.WARNING)

BEDROCK_REGION = os.environ.get("AWS_BEDROCK_REGION_NAME", "us-west-2")
os.environ["AWS_DEFAULT_REGION"] = BEDROCK_REGION

DEFAULT_MODEL_ID = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"

MAX_TOOL_CALLS = 10


class ToolCallLimiter(HookProvider):
    """Limits total tool calls per invocation to prevent infinite loops."""

    def __init__(self, max_calls: int = MAX_TOOL_CALLS):
        self.max_calls = max_calls
        self._count = 0

    def register_hooks(self, registry: HookRegistry):
        registry.add_callback(BeforeInvocationEvent, self._reset)
        registry.add_callback(BeforeToolCallEvent, self._check)

    def _reset(self, event: BeforeInvocationEvent):
        self._count = 0

    def _check(self, event: BeforeToolCallEvent):
        self._count += 1
        if self._count > self.max_calls:
            logger.warning(f"Tool call limit reached ({self.max_calls})")
            event.cancel_tool = f"Tool call limit exceeded ({self.max_calls}). DO NOT CALL ANY MORE TOOLS. Respond with what you have."

try:
    from duckduckgo_search import DDGS
    WEB_SEARCH_AVAILABLE = True
except ImportError:
    WEB_SEARCH_AVAILABLE = False
    logger.warning("duckduckgo-search not installed. Web search unavailable.")

app = BedrockAgentCoreApp()


# ── Tools ────────────────────────────────────────────────────

@tool(context=True)
def search_workspace(query: str, tool_context, limit: int = 5) -> dict:
    """Search workspace documents using semantic search.

    Retrieves documents from the workspace via OpenSearch with cross-region
    support (AgentCore in us-west-2, RAG resources in ap-northeast-2).
    Results are deduplicated across multiple calls within the same invocation.

    Args:
        query: Search query with specific keywords. Be targeted, not verbose.
        limit: Max documents to return (default: 5, max: 10).

    Returns:
        Dictionary with status, total_documents, duplicates_removed, and documents array.
    """
    limit = max(1, min(limit, 10))

    workspace_id = tool_context.agent.state.get("workspace_id")
    if not workspace_id:
        return {"status": "error", "error": "Workspace ID not configured.", "documents": [], "total_documents": 0}

    query = (query or "").strip()
    if len(query) < 2:
        return {"status": "error", "error": "Query too short.", "documents": [], "total_documents": 0}

    logger.info(f"search_workspace: '{query}' in {workspace_id} (limit={limit})")

    try:
        seen_ids = tool_context.agent.state.get("_seen_doc_ids") or []

        retriever = WorkspaceRetriever(
            workspace_id=workspace_id,
            context_document_limit=limit,
            use_semantic_search=True,
        )
        documents = retriever._get_relevant_documents(query=query, run_manager=None)

        results, duplicates_removed = [], 0
        for doc in documents:
            meta = doc.metadata or {}
            doc_id = meta.get("document_id") or meta.get("chunk_id")
            if doc_id and doc_id in seen_ids:
                duplicates_removed += 1
                continue
            if doc_id:
                seen_ids.append(doc_id)
            results.append({
                "rank": len(results) + 1,
                "content": doc.page_content,
                "content_length": len(doc.page_content),
                "metadata": {
                    "chunk_id": meta.get("chunk_id"),
                    "document_id": meta.get("document_id"),
                    "title": meta.get("title", "Untitled"),
                    "path": meta.get("path", ""),
                    "score": round(meta.get("score", 0.0), 3) if meta.get("score") else None,
                },
            })

        tool_context.agent.state.set("_seen_doc_ids", seen_ids)

        if duplicates_removed:
            logger.info(f"dedup: removed {duplicates_removed}, returning {len(results)} new docs")

        return {
            "status": "success",
            "query": query,
            "workspace_id": workspace_id,
            "total_documents": len(results),
            "duplicates_removed": duplicates_removed,
            "documents": results,
        }
    except Exception as exc:
        logger.error(f"search_workspace error: {exc}", exc_info=True)
        msg = "Access denied." if "AccessDenied" in str(exc) else f"Search failed: {exc}"
        return {"status": "error", "error": msg, "documents": [], "total_documents": 0}


@tool
def search_web(query: str, max_results: int = 5) -> dict:
    """Search the internet for current information using DuckDuckGo.

    Use when workspace documents do NOT contain the answer, or the question
    is about recent news, current events, or general knowledge.

    Args:
        query: Search query with specific keywords.
        max_results: Number of results (default: 5, max: 10).

    Returns:
        Dictionary with status, total_results, and results array.
    """
    if not WEB_SEARCH_AVAILABLE:
        return {"status": "error", "error": "Web search unavailable.", "results": [], "total_results": 0}

    query = (query or "").strip()
    if not query:
        return {"status": "error", "error": "Query required.", "results": [], "total_results": 0}

    max_results = max(1, min(max_results, 10))
    logger.info(f"search_web: '{query}' (max={max_results})")

    try:
        raw = DDGS().text(query, max_results=max_results, region="kr-kr")
        results = [
            {"rank": i, "title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")[:500]}
            for i, r in enumerate(raw, 1)
        ]
        return {"status": "success", "query": query, "total_results": len(results), "results": results}
    except Exception as exc:
        logger.error(f"search_web error: {exc}", exc_info=True)
        return {"status": "error", "error": f"Web search failed: {exc}", "results": [], "total_results": 0}


# ── System Prompt ────────────────────────────────────────────

SYSTEM_PROMPT = """\
You are an intelligent document retrieval and analysis assistant.

TOOLS:
- search_workspace: Search workspace documents (semantic search)
- search_web: Search the internet (DuckDuckGo)

WORKFLOW:
1. ROUTE — Decide which tool to use based on the question.
   Workspace-specific → search_workspace. Current events → search_web.
2. SEARCH — Use ONE broad query first. Only retry with different keywords
   if the first search returned no relevant results. Max 3 attempts.
3. SYNTHESIZE — Answer based ONLY on retrieved information.
   Cite sources: [1] Document Title for workspace, [Web] Title for web.
4. If no information found, state it explicitly.

RULES:
- Prefer ONE well-crafted search over multiple similar searches.
- Never make up information beyond retrieved documents.
- Use Markdown for readability.
"""

SUBAGENT_PROMPT = """\
You are a document retrieval subagent. Search the workspace and return
raw results. Do not synthesize or explain. Be fast and concise.
"""


# ── Helpers ──────────────────────────────────────────────────

def _resolve_model_id(payload: dict) -> str:
    model_id = payload.get("modelId")
    if not model_id:
        provider = payload.get("provider")
        model_name = payload.get("modelName")
        if provider and model_name:
            model_id = f"{provider}.{model_name}"
    model_id = model_id or DEFAULT_MODEL_ID
    if model_id.startswith("bedrock."):
        model_id = model_id[len("bedrock."):]
    return model_id


def _verify_workspace(workspace_id: str) -> dict:
    """Verify workspace exists and is ready. Returns workspace info or raises."""
    rag_region = os.environ.get("WORKSPACES_TABLE_REGION", "ap-northeast-2")
    table_name = os.environ.get("WORKSPACES_TABLE_NAME")
    if not table_name:
        raise ValueError("WORKSPACES_TABLE_NAME not set")

    dynamodb = boto3.resource("dynamodb", region_name=rag_region)
    table = dynamodb.Table(table_name)
    response = table.get_item(Key={"workspace_id": workspace_id, "object_type": "workspace"})
    workspace = response.get("Item")

    if not workspace:
        raise ValueError(f"Workspace '{workspace_id}' not found.")
    if workspace.get("status") != "ready":
        raise ValueError(f"Workspace not ready (status: {workspace.get('status')}).")

    return workspace


_MAX_DOC_CONTENT = 1500  # supervisor가 합성하기에 충분한 분량


def _retrieve_documents(workspace_id: str, query: str, limit: int = 5) -> dict:
    """Direct retrieval for subagent mode — no LLM involved.

    Returns compressed results: content truncated, unnecessary metadata stripped.
    """
    retriever = WorkspaceRetriever(
        workspace_id=workspace_id,
        context_document_limit=limit,
        use_semantic_search=True,
    )
    documents = retriever._get_relevant_documents(query=query, run_manager=None)

    seen_ids, results, dupes = set(), [], 0
    for doc in documents:
        meta = doc.metadata or {}
        doc_id = meta.get("document_id") or meta.get("chunk_id")
        if doc_id and doc_id in seen_ids:
            dupes += 1
            continue
        if doc_id:
            seen_ids.add(doc_id)

        content = doc.page_content
        if len(content) > _MAX_DOC_CONTENT:
            content = content[:_MAX_DOC_CONTENT] + "..."

        results.append({
            "content": content,
            "title": meta.get("title", "Untitled"),
        })
    return {"results": results, "duplicates_removed": dupes}


# ── AgentCore Entrypoint ─────────────────────────────────────

@app.entrypoint
async def invoke(payload: Dict[str, Any]):
    """AgentCore Runtime entrypoint.

    This is a workspace-bound agent. WORKSPACE_ID is fixed at deployment time
    via .env file. Payload workspaceId is ignored.

    Payload:
        prompt: User question (required)
        modelId: Bedrock model ID (optional)
        mode: "standalone" | "subagent" (default: "standalone")
        conversation_history: [{role, content}] (optional)
    """
    logger.info("Agentic RAG invocation started")

    workspace_id = None
    user_query = None
    is_subagent = False

    try:
        user_query = (payload.get("prompt") or "").strip()
        # Workspace-bound: always use the fixed WORKSPACE_ID from .env
        workspace_id = os.environ.get("WORKSPACE_ID", "").strip()
        logger.info(f"WORKSPACE_ID from env: '{workspace_id}'")
        if not workspace_id:
            # fallback for backward compatibility
            workspace_id = (payload.get("workspaceId") or "").strip()
            logger.info(f"WORKSPACE_ID from payload: '{workspace_id}'")
        mode = payload.get("mode", "standalone").strip().lower()
        is_subagent = mode == "subagent"
        model_id = _resolve_model_id(payload)
        history = payload.get("conversation_history", [])

        if not user_query:
            yield {"type": "error", "data": "No prompt provided.", "metadata": {"status": "error"}}
            return

        if not workspace_id:
            yield {"type": "error", "data": "Workspace ID required.", "metadata": {"status": "error"}}
            return

        # Verify workspace
        if not is_subagent:
            yield {"type": "thinking", "data": "Verifying workspace..."}

        try:
            workspace = _verify_workspace(workspace_id)
            workspace_name = workspace.get("name", "Unknown")
            logger.info(f"Workspace verified: {workspace_name} ({workspace.get('engine')})")
        except ValueError as exc:
            yield {"type": "error", "data": str(exc), "metadata": {"status": "error", "workspace_id": workspace_id}}
            return

        # ── Subagent mode: direct retrieval, no LLM ──
        if is_subagent:
            logger.info(f"[subagent] Retrieving docs for: {user_query}")
            try:
                retrieval = _retrieve_documents(workspace_id, user_query)
                results = retrieval["results"]
                yield {
                    "type": "result",
                    "data": json.dumps({
                        "status": "success",
                        "query": user_query,
                        "workspace_id": workspace_id,
                        "workspace_name": workspace_name,
                        "total_documents": len(results),
                        "duplicates_removed": retrieval["duplicates_removed"],
                        "documents": results,
                    }, ensure_ascii=False),
                    "metadata": {"mode": "subagent", "workspace_id": workspace_id, "total_documents": len(results)},
                }
            except Exception as exc:
                yield {"type": "error", "data": f"Retrieval failed: {exc}", "metadata": {"status": "error"}}
            return

        # ── Standalone mode: Strands Agent with tools ──
        logger.info(f"[standalone] model={model_id}, query={user_query}")

        bedrock_model = BedrockModel(
            model_id=model_id,
            region_name=BEDROCK_REGION,
            max_tokens=4096,
            temperature=0.3,
            cache_config=CacheConfig(strategy="auto"),
        )

        tools_list = [search_workspace, search_web] if WEB_SEARCH_AVAILABLE else [search_workspace]

        # Build conversation history
        messages = []
        for msg in history or []:
            role = msg.get("role", "")
            content = msg.get("content", "")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": [{"text": content}]})

        agent = Agent(
            model=bedrock_model,
            tools=tools_list,
            system_prompt=SYSTEM_PROMPT,
            messages=messages,
            hooks=[ToolCallLimiter()],
        )

        # Set workspace_id in agent state for search_workspace tool
        agent.state.set("workspace_id", workspace_id)
        agent.state.set("_seen_doc_ids", [])

        # Stream agent response
        async for event in agent.stream_async(user_query):
            if "data" in event:
                data = event["data"]
                if isinstance(data, str) and data.strip():
                    yield {"type": "content", "data": data}
            elif "result" in event:
                result = event["result"]
                if hasattr(result, "message") and isinstance(result.message, dict):
                    parts = [b["text"] for b in result.message.get("content", []) if isinstance(b, dict) and "text" in b]
                    if parts:
                        yield {"type": "result", "data": "\n".join(parts)}
                        continue
                yield {"type": "result", "data": str(result)}

        logger.info("Agent execution completed")

    except Exception as exc:
        logger.error(f"Error: {exc}", exc_info=True)

        error_payload = {
            "status": "error",
            "error_type": type(exc).__name__,
            "error_message": str(exc),
            "agent": "agentic_rag",
            "retryable": isinstance(exc, (TimeoutError, ConnectionError)),
        }

        if is_subagent:
            yield {
                "type": "result",
                "data": json.dumps(error_payload, ensure_ascii=False),
                "metadata": {"status": "error", "mode": "subagent"},
            }
        else:
            yield {
                "type": "error",
                "data": f"Error: {exc}",
                "metadata": error_payload,
            }


if __name__ == "__main__":
    logger.info("Starting Agentic RAG (Strands + AgentCore Runtime)")
    app.run()
