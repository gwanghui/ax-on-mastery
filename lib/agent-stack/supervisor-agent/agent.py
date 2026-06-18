"""
Supervisor Agent — Strands + MCP Gateway + A2A Hybrid + AgentCore Runtime

Orchestrates specialist agents via hybrid approach:
- AgentCore agents → MCP Gateway tools (SigV4 auth, automatic)
- External agents → A2A protocol tools (OAuth2 Bearer token)
Both tool types coexist in a single supervisor agent.
"""
import os
import json
import time
import datetime
from typing import Dict, Any, List, Optional

from strands import Agent
from strands.models.bedrock import BedrockModel
from strands.models.model import CacheConfig
from strands.hooks import BeforeInvocationEvent, BeforeToolCallEvent, HookProvider, HookRegistry
from strands.tools.mcp.mcp_client import MCPClient
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from utils import streamablehttp_sigv4_temp_credentials

# ── Configuration ────────────────────────────────────────────

_team_gateway_path = os.path.join(os.path.dirname(__file__), "team_gateway_url.txt")
if os.path.exists(_team_gateway_path):
    with open(_team_gateway_path, "r", encoding="utf-8") as f:
        GATEWAY_MCP_URL = f.read().strip()
    print(f"Using team-specific Gateway: {GATEWAY_MCP_URL}")
else:
    GATEWAY_MCP_URL = os.environ.get("GATEWAY_MCP_URL", "")
    print(f"Using shared Gateway: {GATEWAY_MCP_URL}")

# A2A agent configs for external agents (baked into ZIP at team creation)
_a2a_config_path = os.path.join(os.path.dirname(__file__), "a2a_agent_configs.json")
A2A_AGENT_CONFIGS = []
if os.path.exists(_a2a_config_path):
    with open(_a2a_config_path, "r", encoding="utf-8") as f:
        A2A_AGENT_CONFIGS = json.loads(f.read())
    print(f"Loaded {len(A2A_AGENT_CONFIGS)} external A2A agent configs")

HAS_EXTERNAL_AGENTS = len(A2A_AGENT_CONFIGS) > 0

DEFAULT_MODEL = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"

MAX_TOOL_CALLS = 20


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
            print(f"Tool call limit reached ({self.max_calls})")
            event.cancel_tool = f"Tool call limit exceeded ({self.max_calls}). DO NOT CALL ANY MORE TOOLS. Respond with what you have."

app = BedrockAgentCoreApp()

# MCP client for AgentCore agents (always initialized)
print(f"Initializing supervisor with Gateway: {GATEWAY_MCP_URL}")
mcp_client = MCPClient(lambda: streamablehttp_sigv4_temp_credentials(GATEWAY_MCP_URL))

# Lazy tool discovery
_gateway_tools = None


def _get_gateway_tools() -> list:
    """Discover tools from Gateway on first request."""
    global _gateway_tools
    if _gateway_tools is not None:
        return _gateway_tools
    if not GATEWAY_MCP_URL:
        _gateway_tools = []
        return _gateway_tools
    print("Discovering tools from Gateway...")
    with mcp_client:
        _gateway_tools = mcp_client.list_tools_sync()
        print(f"Discovered {len(_gateway_tools)} tools")
    return _gateway_tools


# A2A agents for external agents (lazy initialization)
_a2a_agents = None


def _get_a2a_agents(selected_arns: List[str] = None) -> list:
    """Build A2A agent tools from baked-in config.

    Uses Strands A2AAgent which wraps A2A protocol communication.
    Each A2AAgent acts as a tool that the supervisor can invoke.
    Supports external agents with Bearer/OAuth2/API Key authentication.
    """
    global _a2a_agents
    if _a2a_agents is not None and not selected_arns:
        return _a2a_agents

    try:
        from strands.agent.a2a_agent import A2AAgent
    except ImportError:
        print("WARNING: strands A2A support not available, falling back to MCP Gateway")
        return _get_gateway_tools()

    agents = []
    configs = A2A_AGENT_CONFIGS

    # Filter by selected ARNs if provided
    if selected_arns:
        selected_set = set(selected_arns)
        configs = [c for c in configs if
                   c.get("agentRuntimeArn") in selected_set or
                   f"catalog:{c.get('agentCardId', '')}" in selected_set]

    for config in configs:
        endpoint = config.get("a2aEndpoint", "")
        name = config.get("agentName", "unknown")
        description = config.get("description", f"Agent: {name}")

        if not endpoint:
            print(f"WARNING: No A2A endpoint for agent {name}, skipping")
            continue

        try:
            # Build authenticated client factory for external agents
            client_factory = _build_a2a_client_factory(config)

            a2a_agent = A2AAgent(
                endpoint=endpoint,
                name=name,
                description=description,
                timeout=300,
                a2a_client_factory=client_factory,
            )
            agents.append(a2a_agent)
            auth_scheme = config.get("authScheme", "none")
            print(f"Initialized A2A agent: {name} -> {endpoint} (auth={auth_scheme})")
        except Exception as e:
            print(f"WARNING: Failed to initialize A2A agent {name}: {e}")

    if not selected_arns:
        _a2a_agents = agents

    print(f"A2A agents ready: {len(agents)}")
    return agents


def _build_a2a_client_factory(config: dict):
    """Build an A2A ClientFactory with authentication for external agents.

    Returns None for agents that don't need custom auth (sigv4 handled by AgentCore,
    no-auth agents use default httpx client).
    """
    auth_scheme = config.get("authScheme", "none")

    if auth_scheme in ("sigv4", "none"):
        # SigV4 is handled by AgentCore Runtime proxy, no custom client needed
        # No-auth agents use default httpx client
        return None

    try:
        import httpx
        from a2a.client import ClientConfig, ClientFactory

        headers = {}

        if auth_scheme == "bearer":
            # Static Bearer token (stored in config or fetched from Secrets Manager)
            token = config.get("bearerToken", "")
            header_name = config.get("authHeaderName", "Authorization")
            if token:
                if header_name == "Authorization":
                    headers[header_name] = f"Bearer {token}"
                else:
                    headers[header_name] = token

        elif auth_scheme == "oauth2":
            # OAuth2 Client Credentials flow: fetch token at runtime
            token = _fetch_oauth2_token(config)
            if token:
                headers["Authorization"] = f"Bearer {token}"

        elif auth_scheme == "api_key":
            # API Key authentication
            api_key = config.get("apiKey", "")
            header_name = config.get("authHeaderName", "X-API-Key")
            if api_key:
                headers[header_name] = api_key

        if not headers:
            return None

        # Create httpx client with auth headers baked in
        # Note: caller (A2AAgent) does NOT manage this client's lifecycle
        # when using custom factory, so we use a long-lived client
        httpx_client = httpx.AsyncClient(
            timeout=300,
            headers=headers,
        )
        client_config = ClientConfig(httpx_client=httpx_client, streaming=True)
        return ClientFactory(client_config)

    except ImportError:
        print("WARNING: a2a client library not available for custom auth")
        return None
    except Exception as e:
        print(f"WARNING: Failed to build A2A client factory: {e}")
        return None


def _fetch_oauth2_token(config: dict) -> str:
    """Fetch OAuth2 token using Client Credentials grant.

    Token endpoint and scopes come from the agent config baked into ZIP.
    Client credentials are fetched from AWS Secrets Manager.
    """
    token_endpoint = config.get("tokenEndpoint", "")
    scopes = config.get("scopes", [])

    if not token_endpoint:
        print("WARNING: No token endpoint for OAuth2 agent")
        return ""

    try:
        import httpx

        # Try to get client credentials from environment or Secrets Manager
        client_id = os.environ.get("A2A_OAUTH_CLIENT_ID", "")
        client_secret = os.environ.get("A2A_OAUTH_CLIENT_SECRET", "")

        if not client_id or not client_secret:
            # Try Secrets Manager
            secret_arn = os.environ.get("A2A_OAUTH_SECRET_ARN", "")
            if secret_arn:
                import boto3
                sm = boto3.client("secretsmanager", region_name="us-west-2")
                secret = sm.get_secret_value(SecretId=secret_arn)
                import json as _json
                creds = _json.loads(secret["SecretString"])
                client_id = creds.get("client_id", "")
                client_secret = creds.get("client_secret", "")

        if not client_id or not client_secret:
            print("WARNING: No OAuth2 client credentials available")
            return ""

        # Token request (Client Credentials grant)
        with httpx.Client(timeout=30) as client:
            response = client.post(
                token_endpoint,
                data={
                    "grant_type": "client_credentials",
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "scope": " ".join(scopes) if scopes else "",
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            token_data = response.json()
            token = token_data.get("access_token", "")
            print(f"OAuth2 token acquired (expires_in={token_data.get('expires_in', 'unknown')})")
            return token

    except Exception as e:
        print(f"WARNING: Failed to fetch OAuth2 token: {e}")
        return ""


# Custom system prompt (baked into ZIP at team creation)
_custom_prompt_path = os.path.join(os.path.dirname(__file__), "custom_system_prompt.txt")
CUSTOM_SYSTEM_PROMPT = None
if os.path.exists(_custom_prompt_path):
    with open(_custom_prompt_path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    if content:
        CUSTOM_SYSTEM_PROMPT = content
        print(f"Loaded custom system prompt ({len(content)} chars)")

mode_desc = "hybrid (MCP Gateway + A2A)" if HAS_EXTERNAL_AGENTS else "MCP Gateway only"
print(f"Supervisor initialized ({mode_desc}, tool discovery deferred)")


# ── Tool Name Helpers ────────────────────────────────────────

def _display_name(tool_name: str, use_prefix: bool = True) -> str:
    """Extract human-readable name from Gateway tool name.

    Gateway format: "target-name___tool_name"
    use_prefix=True  → "target-name" (for UI cards)
    use_prefix=False → "Tool Name" (for thinking messages)
    """
    if use_prefix:
        return tool_name.split("___")[0] if "___" in tool_name else tool_name
    raw = tool_name.split("___")[-1] if "___" in tool_name else tool_name
    return raw.replace("_", " ").replace("-", " ").title()


def _extract_base_agent_name(arn: str) -> Optional[str]:
    """Extract base agent name from AgentCore Runtime ARN.

    ARN: arn:aws:bedrock-agentcore:region:account:runtime/agent_name-runtimeId
    Returns: agent_name (underscored)
    """
    if not arn or "/" not in arn:
        return None
    full_name = arn.split("/")[-1]
    if "-" in full_name:
        parts = full_name.rsplit("-", 1)
        if len(parts) == 2 and len(parts[1]) <= 12:
            return parts[0].replace("-", "_")
    return full_name.replace("-", "_")


# ── Tool Filtering ───────────────────────────────────────────

def _filter_tools(selected_arns: List[str]) -> list:
    """Filter gateway tools to only include selected agents."""
    all_tools = _get_gateway_tools()
    if not selected_arns:
        return all_tools

    selected_names = set()
    for arn in selected_arns:
        name = _extract_base_agent_name(arn)
        if name:
            selected_names.add(name)

    print(f"Filtering for agents: {selected_names}")

    filtered = []
    for tool in all_tools:
        tool_name = tool.mcp_tool.name
        base = tool_name.split("___")[-1] if "___" in tool_name else tool_name
        if base.replace("-", "_") in selected_names:
            filtered.append(tool)

    print(f"Filtered {len(filtered)}/{len(all_tools)} tools")

    if not filtered:
        print("Warning: no tools matched, falling back to all tools")
        return all_tools
    return filtered


# ── System Prompt Builder ────────────────────────────────────

_DEFAULT_PROMPT_TEMPLATE = """You are a supervisor agent that orchestrates specialist agents.
Today's date is {today}.

## Workflow
1. **Plan**: Tell the user which agent(s) you will consult (1 sentence).
2. **Execute**: Call agent tool(s). For multiple agents, call ALL in parallel.
3. **Validate**: Only retry if the result is an explicit error (e.g., "오류", "error").
   Raw data (JSON, documents, calculations) is VALID — proceed to synthesis.
4. **Synthesize**: Combine results into a concise, well-formatted response.

## Rules
- Extract KEY FINDINGS only. Do NOT repeat specialist output verbatim.
- Mention which agents you consulted.
- Use Markdown. Keep responses concise.
- Maximum 1 retry per agent.
- When you receive raw data, synthesize it directly — do NOT call the same agent again.
"""


def _build_system_prompt(
    specialist_model_id: Optional[str],
    workspace_id: Optional[str],
) -> str:
    """Build system prompt with tool call instructions."""
    base = CUSTOM_SYSTEM_PROMPT or _DEFAULT_PROMPT_TEMPLATE.format(today=datetime.date.today())

    # Tool call parameter instructions
    params = ['"prompt": "user\'s question"']
    instructions = []

    if specialist_model_id and specialist_model_id != "agent_default":
        params.append(f'"modelId": "{specialist_model_id}"')
        instructions.append(
            f'When calling specialist tools, include modelId: "{specialist_model_id}".'
        )
    else:
        instructions.append("Do NOT include modelId — each specialist uses its own default model.")

    if workspace_id:
        params.append(f'"workspaceId": "{workspace_id}"')
        instructions.append(
            f'When calling specialist tools, include workspaceId: "{workspace_id}".'
        )

    tool_section = "\n## Tool Call Format\n" + "\n".join(f"- {i}" for i in instructions)
    tool_section += f"\n\nExample: {{{', '.join(params)}}}"

    return base + tool_section


# ── Model ID Resolution ──────────────────────────────────────

def _resolve_model_id(payload: dict) -> str:
    """Extract and normalize model ID from payload."""
    model_id = payload.get("modelId")
    if not model_id:
        provider = payload.get("provider")
        model_name = payload.get("modelName")
        if provider and model_name:
            model_id = f"{provider}.{model_name}"
    model_id = model_id or DEFAULT_MODEL

    # Normalize: bedrock.region.provider.model → us.provider.model
    if model_id and not model_id.startswith(("us.", "global.", "bedrock/")):
        if model_id.startswith("bedrock."):
            parts = model_id.split(".", 2)
            if len(parts) >= 3:
                model_id = f"us.{parts[2]}"
    return model_id


def _build_messages(conversation_history: list) -> Optional[list]:
    """Convert conversation history to Strands messages format."""
    if not conversation_history:
        return None
    messages = []
    for msg in conversation_history:
        content = msg.get("content", "")
        if content:
            messages.append({"role": msg.get("role", "user"), "content": [{"text": content}]})
    return messages or None


def _create_memory_session_manager(payload: dict):
    """Create AgentCore Memory session manager if memoryId is provided."""
    memory_id = payload.get("memoryId")
    if not memory_id:
        return None
    try:
        from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig
        from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager

        config = AgentCoreMemoryConfig(
            memory_id=memory_id,
            session_id=payload.get("session_id", "default"),
            actor_id=payload.get("user_id", "default_user"),
        )
        mgr = AgentCoreMemorySessionManager(agentcore_memory_config=config, region_name="us-west-2")
        print(f"AgentCore Memory: memory={memory_id}")
        return mgr
    except ImportError:
        print("WARNING: AgentCore Memory integration not available")
    except Exception as e:
        print(f"WARNING: Failed to create Memory session_manager: {e}")
    return None


# ── Streaming Event Processor ────────────────────────────────

_HEARTBEAT_INTERVAL = 10
_HEARTBEAT_MESSAGES = [
    "에이전트가 열심히 분석하고 있습니다...",
    "조금만 더 기다려 주세요, 정보를 수집하고 있습니다...",
    "데이터를 검색하고 검증하는 중입니다...",
    "복잡한 질문이네요, 심층 분석 중입니다...",
    "여러 소스를 교차 검증하고 있습니다...",
    "최적의 답변을 구성하고 있습니다...",
    "거의 다 되었습니다, 결과를 정리하고 있습니다...",
]


class StreamProcessor:
    """Processes Strands streaming events and yields client-facing events."""

    def __init__(self):
        self.active_tools: Dict[str, str] = {}  # tool_use_id → tool_name
        self.total_tool_calls = 0
        self.heartbeat_idx = 0
        self.last_heartbeat = time.monotonic()
        self.start_time = time.monotonic()
        self.initial_thinking_sent = False

    def _heartbeat_if_needed(self):
        """Return heartbeat event if tools are active and interval elapsed."""
        if not self.active_tools:
            return None
        now = time.monotonic()
        if now - self.last_heartbeat < _HEARTBEAT_INTERVAL:
            return None
        self.last_heartbeat = now
        msg = _HEARTBEAT_MESSAGES[self.heartbeat_idx % len(_HEARTBEAT_MESSAGES)]
        self.heartbeat_idx += 1
        names = [_display_name(n, use_prefix=False) for n in self.active_tools.values()]
        if len(names) == 1:
            return {"type": "thinking", "content": f"⏳ {names[0]}: {msg}"}
        return {"type": "thinking", "content": f"⏳ {len(names)}개 에이전트 작업 중: {msg}"}

    def _on_tool_start(self, tool_use_id: str, tool_name: str):
        """Handle tool call start. Returns list of events to yield."""
        if tool_use_id in self.active_tools:
            return []
        self.active_tools[tool_use_id] = tool_name
        self.total_tool_calls += 1
        self.last_heartbeat = time.monotonic()

        dn_card = _display_name(tool_name, use_prefix=True)
        dn_text = _display_name(tool_name, use_prefix=False)

        # Log tool call
        print(f"[TOOL #{self.total_tool_calls}] {tool_name} (id={tool_use_id})")

        events = [{"type": "tool_use", "data": {"tool": dn_card, "status": "start"}}]

        num_active = len(self.active_tools)
        if num_active >= 2:
            names = [_display_name(n, use_prefix=False) for n in self.active_tools.values()]
            events.append({"type": "thinking", "content": f"🚀 {num_active}개 에이전트에 동시에 요청 중: {', '.join(names)}"})
        elif self.total_tool_calls > 1:
            events.append({"type": "thinking", "content": f"🔄 {dn_text} 에이전트에게 추가 질문을 전달합니다... (총 {self.total_tool_calls}번째 호출)"})
        else:
            events.append({"type": "thinking", "content": f"🤖 {dn_text} 에이전트에게 질문을 전달하고 있습니다..."})

        return events

    def _on_tool_end(self, tool_use_id: str, status: str = "success"):
        """Handle tool call completion. Returns list of events to yield."""
        tool_name = self.active_tools.pop(tool_use_id, None)
        if not tool_name:
            return []
        self.last_heartbeat = time.monotonic()

        dn_card = _display_name(tool_name, use_prefix=True)
        dn_text = _display_name(tool_name, use_prefix=False)

        print(f"[TOOL_DONE] {tool_name} (id={tool_use_id}) status={status}")

        events = [{"type": "tool_use", "data": {"tool": dn_card, "status": "end", "result_status": status}}]

        if status == "error":
            events.append({"type": "thinking", "content": f"⚠️ {dn_text} 에이전트에서 오류가 발생했습니다."})
        elif self.active_tools:
            remaining = [_display_name(n, use_prefix=False) for n in self.active_tools.values()]
            events.append({"type": "thinking", "content": f"✅ {dn_text} 응답 수신 완료! 나머지 대기 중: {', '.join(remaining)}"})
        elif self.total_tool_calls > 1:
            events.append({"type": "thinking", "content": f"✅ 모든 에이전트 응답 수신 완료! ({self.total_tool_calls}개 호출) 결과를 종합하고 있습니다..."})
        else:
            events.append({"type": "thinking", "content": f"✅ {dn_text} 에이전트의 응답을 종합하고 있습니다..."})

        return events

    def process_event(self, event: dict):
        """Process a single Strands streaming event. Returns list of events to yield."""
        output = []

        # Initial thinking
        if not self.initial_thinking_sent:
            self.initial_thinking_sent = True
            output.append({"type": "thinking", "content": "🧠 질문을 분석하고 최적의 에이전트를 선택하고 있습니다..."})

        # Heartbeat
        hb = self._heartbeat_if_needed()
        if hb:
            output.append(hb)

        # Tool start: current_tool_use
        if "current_tool_use" in event:
            info = event["current_tool_use"]
            tid = info.get("toolUseId")
            tname = info.get("name")
            if tid and tname:
                output.extend(self._on_tool_start(tid, tname))

        # Tool results in message content blocks
        if "message" in event:
            msg = event.get("message", {})
            if isinstance(msg, dict):
                for block in msg.get("content", []):
                    if not isinstance(block, dict):
                        continue
                    if "toolUse" in block:
                        tu = block["toolUse"]
                        tid, tname = tu.get("toolUseId"), tu.get("name", "")
                        if tid and tname:
                            output.extend(self._on_tool_start(tid, tname))
                    if "toolResult" in block:
                        tr = block["toolResult"]
                        tid = tr.get("toolUseId")
                        if tid:
                            output.extend(self._on_tool_end(tid, tr.get("status", "success")))

        # Text streaming
        if "data" in event:
            data = event.get("data")
            if isinstance(data, str) and data.strip():
                output.append({"type": "content", "data": data})
                return output

        # Delta streaming
        if "delta" in event:
            delta = event.get("delta")
            if isinstance(delta, dict) and "text" in delta:
                text = delta["text"]
                if isinstance(text, str) and text.strip():
                    output.append({"type": "content", "data": text})
                    return output

        # Reasoning text
        if "reasoningText" in event:
            text = event.get("reasoningText")
            if isinstance(text, str) and text.strip():
                output.append({"type": "thinking", "content": text})
                return output

        # Final result
        if "result" in event:
            # Flush remaining active tools
            for tid in list(self.active_tools):
                output.extend(self._on_tool_end(tid))

            elapsed = round(time.monotonic() - self.start_time, 1)
            if self.total_tool_calls > 0:
                output.append({"type": "thinking", "content": f"📋 응답 작성 완료 (에이전트 {self.total_tool_calls}회 호출, 총 {elapsed}초 소요)"})
            else:
                output.append({"type": "thinking", "content": f"📋 응답 작성 완료 ({elapsed}초 소요)"})

            result = event["result"]
            text = self._extract_result_text(result)
            if text:
                output.append({"type": "result", "data": text})

        return output

    @staticmethod
    def _extract_result_text(result) -> Optional[str]:
        """Extract text from AgentResult."""
        if hasattr(result, "message") and isinstance(result.message, dict):
            parts = [
                b["text"]
                for b in result.message.get("content", [])
                if isinstance(b, dict) and "text" in b
            ]
            if parts:
                return "\n".join(parts)
        s = str(result)
        return s if s and len(s) > 10 else None


# ── AgentCore Entrypoint ─────────────────────────────────────

@app.entrypoint
async def invoke(payload: Dict[str, Any]) -> Dict[str, str]:
    """AgentCore entrypoint for supervisor agent.

    Payload:
        prompt (required): User query
        modelId: Supervisor model ID
        specialistModelId: Model for specialist agents ("agent_default" = each uses own)
        agentRuntimeArns: List of selected agent ARNs for tool filtering
        workspaceId: Workspace ID for RAG agents
        conversation_history: [{role, content}]
        memoryId: AgentCore Memory ID for session persistence
    """
    prompt = payload.get("prompt", "")
    if not prompt:
        yield {"result": "Error: No prompt provided."}
        return

    model_id = _resolve_model_id(payload)
    specialist_model_id = payload.get("specialistModelId") or model_id
    workspace_id = payload.get("workspaceId")

    print(f"Supervisor: model={model_id}, specialist={specialist_model_id}")

    # Build hybrid tool set: MCP Gateway (AgentCore agents) + A2A (external agents)
    selected_arns = payload.get("agentRuntimeArns", [])
    gateway_tools = _filter_tools(selected_arns)
    a2a_tools = _get_a2a_agents() if HAS_EXTERNAL_AGENTS else []
    tools = gateway_tools + a2a_tools

    # Build conversation history
    messages = _build_messages(payload.get("conversation_history", []))

    # AgentCore Memory integration
    session_manager = _create_memory_session_manager(payload)

    # Build system prompt
    system_prompt = _build_system_prompt(specialist_model_id, workspace_id)

    # Create agent with prompt caching
    bedrock_model = BedrockModel(
        model_id=model_id,
        region_name="us-west-2",
        cache_config=CacheConfig(strategy="auto"),
    )

    agent_kwargs = {
        "model": bedrock_model,
        "tools": tools,
        "system_prompt": system_prompt,
    }
    if messages:
        agent_kwargs["messages"] = messages
    if session_manager:
        agent_kwargs["session_manager"] = session_manager

    agent_kwargs["hooks"] = [ToolCallLimiter()]

    agent = Agent(**agent_kwargs)

    # Stream with event processing
    processor = StreamProcessor()

    with mcp_client:
        async for event in agent.stream_async(prompt):
            for out_event in processor.process_event(event):
                yield out_event


if __name__ == "__main__":
    try:
        app.run()
        print("Started supervisor agent")
    except Exception as e:
        print(f"Error starting supervisor agent: {e}")
        raise
