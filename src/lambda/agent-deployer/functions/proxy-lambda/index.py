"""
Proxy Lambda for AgentCore Gateway.

This Lambda function receives tool invocations from the Gateway, looks up the
corresponding Runtime ARN in DynamoDB, invokes the AgentCore Runtime, and
returns the response in Gateway-compatible format.

Event structure from Gateway:
{
    "toolName": "agent_name",
    "toolInput": {
        "prompt": "user query",
        "modelId": "optional-model-id"
    }
}
"""

# 성능 최적화: 모든 모듈을 최상단에서 import (Lambda init 단계에서 실행)
# 첫 실행 시 지연 로딩으로 인한 10-50ms 레이턴시 방지
import boto3
from botocore.config import Config
import json
import os
import uuid
import time
import urllib.request
import urllib.error
import re
from typing import Dict, Any

# AWS 클라이언트 초기화 (Lambda init 단계에서 실행)
# 중요: Runtime은 us-west-2에 있지만 Lambda는 ap-northeast-2에 배포
# bedrock-agentcore 클라이언트는 명시적으로 region 지정 필요
# read timeout은 590초로 설정 (Lambda timeout이 600초)
agentcore_config = Config(
    region_name='us-west-2',
    read_timeout=590
)
agentcore_client = boto3.client('bedrock-agentcore', config=agentcore_config)
dynamodb = boto3.resource('dynamodb')

# Agent용 DynamoDB 테이블
AGENTS_TABLE_NAME = os.environ.get('AGENTS_TABLE_NAME')
agents_table = dynamodb.Table(AGENTS_TABLE_NAME)

# Agent name → runtime ARN 매핑 캐시 (Lambda warm 인스턴스 재사용)
_agent_cache = {}  # {agent_name: {"arn": str, "type": str, "endpoint": str, "expires": float}}
_CACHE_TTL = 300  # 5분

# Agent Catalog 테이블 (외부 agent 조회용)
CATALOG_TABLE_NAME = os.environ.get('CATALOG_TABLE_NAME', '')
catalog_table = dynamodb.Table(CATALOG_TABLE_NAME) if CATALOG_TABLE_NAME else None

# Rate limit / circuit breaker 상태 (Lambda warm 인스턴스)
_rate_counters = {}  # {tool_name: {"count": int, "window_start": float}}
_circuit_state = {}  # {tool_name: {"failures": int, "state": str, "open_at": float}}
RATE_LIMIT_PER_MIN = 100
CIRCUIT_FAILURE_THRESHOLD = 5
CIRCUIT_OPEN_DURATION = 60  # 초

# ========================================================================
# Guardrails 설정
# ========================================================================
MAX_PROMPT_LENGTH = 100000  # 100KB
MAX_RESPONSE_LENGTH = 500000  # 500KB
MAX_CHAIN_DEPTH = 5

# 성능 최적화: PII 패턴을 init 단계에서 컴파일 (첫 실행 시 5-10ms 절감)
# 지연 로딩 대신 미리 컴파일하여 첫 요청 레이턴시 감소
PII_PATTERNS = [
    (re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'), '[EMAIL]'),
    (re.compile(r'\b\d{3}[-.]?\d{3,4}[-.]?\d{4}\b'), '[PHONE]'),
]

def _check_payload_size(prompt: str) -> str:
    """페이로드 크기 제한."""
    if len(prompt) > MAX_PROMPT_LENGTH:
        raise ValueError(f"Prompt exceeds maximum size ({MAX_PROMPT_LENGTH} chars)")
    return prompt

def _check_chain_depth(event: dict) -> int:
    """X-Chain-Depth 헤더로 호출 깊이 추적. 초과 시 거부."""
    depth = int(event.get("_chainDepth", 0))
    if depth >= MAX_CHAIN_DEPTH:
        raise ValueError(f"Chain depth limit exceeded ({MAX_CHAIN_DEPTH})")
    return depth + 1

def _scan_pii(text: str) -> str:
    """간단한 PII 패턴 스캔 (이메일, 전화번호). 탐지 시 마스킹."""
    # PII_PATTERNS는 이미 init 단계에서 컴파일됨 (성능 최적화)
    for pattern, replacement in PII_PATTERNS:
        text = pattern.sub(replacement, text)
    return text

def _truncate_response(text: str) -> str:
    """응답 크기 제한."""
    if len(text) > MAX_RESPONSE_LENGTH:
        return text[:MAX_RESPONSE_LENGTH] + "\n[TRUNCATED: response exceeded size limit]"
    return text

def _check_rate_limit(tool_name: str) -> None:
    """토큰 버킷 기반 레이트 리밋 (Lambda 인스턴스 단위)."""
    now = time.time()
    counter = _rate_counters.get(tool_name)
    if not counter or (now - counter["window_start"]) > 60:
        _rate_counters[tool_name] = {"count": 1, "window_start": now}
        return
    counter["count"] += 1
    if counter["count"] > RATE_LIMIT_PER_MIN:
        raise ValueError(f"Rate limit exceeded for {tool_name} ({RATE_LIMIT_PER_MIN}/min)")

def _check_circuit_breaker(tool_name: str) -> None:
    """서킷 브레이커 확인. OPEN 상태면 호출 거부."""
    state = _circuit_state.get(tool_name)
    if not state or state["state"] == "CLOSED":
        return
    if state["state"] == "OPEN":
        if time.time() - state["open_at"] > CIRCUIT_OPEN_DURATION:
            state["state"] = "HALF_OPEN"
            print(f"Circuit breaker HALF_OPEN for {tool_name}")
            return
        raise ValueError(f"Circuit breaker OPEN for {tool_name}")

def _record_success(tool_name: str) -> None:
    """호출 성공 기록. 서킷 닫힘."""
    _circuit_state[tool_name] = {"failures": 0, "state": "CLOSED", "open_at": 0}

def _record_failure(tool_name: str) -> None:
    """호출 실패 기록. 임계값 초과 시 서킷 오픈."""
    state = _circuit_state.get(tool_name, {"failures": 0, "state": "CLOSED", "open_at": 0})
    state["failures"] += 1
    if state["failures"] >= CIRCUIT_FAILURE_THRESHOLD:
        state["state"] = "OPEN"
        state["open_at"] = time.time()
        print(f"Circuit breaker OPEN for {tool_name} ({state['failures']} failures)")
    _circuit_state[tool_name] = state


def _resolve_agent(tool_name: str) -> tuple:
    """
    Resolve agent tool_name to (runtime_arn, agent_type, external_endpoint).

    Checks local cache first, then AgentsTable, then CatalogTable.
    Raises LookupError if not found in any table.
    """
    cached = _agent_cache.get(tool_name)
    if cached and cached["expires"] > time.time():
        print(f"[RESOLVE] Cache hit: {tool_name} -> {cached['arn']} (type={cached.get('type')})")
        return cached["arn"], cached.get("type", "agentcore"), cached.get("endpoint", "")

    print(f"[RESOLVE] Cache miss, querying DynamoDB for: {tool_name}")
    agent_type = "agentcore"
    external_endpoint = ""
    runtime_arn = None

    # 1차: AgentsTable
    response = agents_table.query(
        IndexName='byAgentName',
        KeyConditionExpression='agentName = :name',
        ExpressionAttributeValues={':name': tool_name}
    )
    if response.get('Items'):
        agent_item = response['Items'][0]
        runtime_arn = agent_item.get('agentRuntimeArn') or agent_item.get('runtimeArn')

    # 2차: CatalogTable (외부 agent)
    # 성능 최적화: Scan 대신 byStatus GSI를 사용한 Query로 변경 (500-2000ms → 50-200ms)
    # GSI: status (PK) + name (SK) - ACTIVE 상태인 agent만 조회 후 name으로 필터링
    if not runtime_arn and catalog_table:
        print(f"[RESOLVE] Not in AgentsTable, checking CatalogTable")
        cat_resp = catalog_table.query(
            IndexName='byStatus',
            KeyConditionExpression='#s = :active AND #n = :name',
            ExpressionAttributeNames={"#s": "status", "#n": "name"},
            ExpressionAttributeValues={":active": "ACTIVE", ":name": tool_name},
            Limit=1,
        )
        cat_items = cat_resp.get("Items", [])
        if cat_items:
            cat_item = cat_items[0]
            agent_type = cat_item.get("deploymentType", "external")
            ep = cat_item.get("endpoint", {})
            if isinstance(ep, str):
                ep = json.loads(ep)
            if agent_type == "external":
                external_endpoint = ep.get("url", "")
                runtime_arn = external_endpoint
            else:
                runtime_arn = ep.get("url", "")

    if not runtime_arn:
        raise LookupError(f"Agent {tool_name} not found in any table")

    _agent_cache[tool_name] = {
        "arn": runtime_arn, "type": agent_type,
        "endpoint": external_endpoint,
        "expires": time.time() + _CACHE_TTL,
    }
    print(f"[RESOLVE] Cached: {tool_name} -> {runtime_arn} (type={agent_type})")
    return runtime_arn, agent_type, external_endpoint


def _build_payload(prompt: str, model_id: str, workspace_id: str, chain_depth: int) -> dict:
    """Build the payload dict sent to sub-agents."""
    payload_dict = {'prompt': prompt}

    if model_id:
        payload_dict['modelId'] = model_id

    if workspace_id:
        payload_dict['workspaceId'] = workspace_id

    # Subagent protocol flags
    payload_dict['skip_summary'] = True      # Legacy (OpenDART 하위 호환)
    payload_dict['mode'] = 'subagent'        # Supervisor → subagent 모드
    # 실험적 - 서브 에이전트는 레이턴시를 줄이기 위해 Haiku 모델을 사용
    payload_dict['modelId'] = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
    payload_dict['_chainDepth'] = chain_depth

    return payload_dict


def _parse_sse_stream(response_stream, tool_name: str) -> str:
    """
    Parse SSE event stream from AgentCore Runtime and return the final result text.

    Handles double-encoding, multiple event types (result, content, documents,
    bedrock-style, message), and logs every event for diagnostics.

    Returns:
        Extracted result string (may be empty if no content found).
    """
    TAG = f"[SSE:{tool_name}]"
    result_content = []   # accumulated content chunks
    final_result = None   # explicit "result" or "documents" event data
    line_count = 0
    event_types = {}      # {type: count}
    skipped_types = {}    # {type: count} — events intentionally ignored
    parse_errors = 0
    double_encoded = 0
    plain_strings = 0

    for raw_line in response_stream.iter_lines(chunk_size=10):
        if not raw_line:
            continue

        line = raw_line.decode("utf-8")
        if line.startswith("data: "):
            line = line[6:]

        line_count += 1

        # Log first 5 and every 50th line for sampling
        if line_count <= 5 or line_count % 50 == 0:
            print(f"{TAG} line#{line_count}: {line[:300]}")

        # --- Parse (handle double-encoding) ---
        try:
            outer = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            parse_errors += 1
            if line.strip():
                result_content.append(line)
            continue

        # Double-encoded: outer is a string like "data: {...}"
        if isinstance(outer, str):
            double_encoded += 1
            inner = outer
            if inner.startswith("data: "):
                inner = inner[6:]
            try:
                event = json.loads(inner)
            except (json.JSONDecodeError, TypeError):
                if inner.strip():
                    plain_strings += 1
                    result_content.append(inner)
                continue
        elif isinstance(outer, dict):
            event = outer
        else:
            if line.strip():
                result_content.append(line)
            continue

        # --- Route by event type ---
        if not isinstance(event, dict):
            if str(event).strip():
                result_content.append(str(event))
            continue

        evt_type = event.get("type", "") or ("bedrock" if "event" in event else ("message" if "message" in event else "unknown"))
        event_types[evt_type] = event_types.get(evt_type, 0) + 1

        if evt_type == "result":
            final_result = event.get("data", "")
            print(f"{TAG} ✅ result event received ({len(final_result)} chars)")

        elif evt_type == "content":
            chunk = event.get("data", "")
            if chunk:
                result_content.append(chunk)

        elif evt_type == "documents":
            doc_data = event.get("data", {})
            if isinstance(doc_data, dict):
                final_result = json.dumps(doc_data, ensure_ascii=False)
            elif isinstance(doc_data, str):
                final_result = doc_data
            else:
                final_result = str(doc_data)
            print(f"{TAG} ✅ documents event received ({len(final_result)} chars)")

        elif "event" in event:
            # Bedrock-style events (from Strands agents)
            bedrock_evt = event["event"]
            if "contentBlockDelta" in bedrock_evt:
                delta = bedrock_evt["contentBlockDelta"].get("delta", {})
                text = delta.get("text", "")
                if text:
                    result_content.append(text)

        elif "message" in event:
            # Final message with complete content
            for item in event["message"].get("content", []):
                if isinstance(item, dict) and "text" in item:
                    if not final_result:
                        final_result = item["text"]
                        print(f"{TAG} ✅ message event → final_result ({len(final_result)} chars)")

        else:
            # thinking, metadata, error, etc. — skip but count
            skipped_types[evt_type] = skipped_types.get(evt_type, 0) + 1

    # --- Summary log ---
    print(f"{TAG} === SSE PARSE SUMMARY ===")
    print(f"{TAG}   total lines:      {line_count}")
    print(f"{TAG}   event types:      {json.dumps(event_types, ensure_ascii=False)}")
    print(f"{TAG}   skipped types:    {json.dumps(skipped_types, ensure_ascii=False)}")
    print(f"{TAG}   double-encoded:   {double_encoded}")
    print(f"{TAG}   plain strings:    {plain_strings}")
    print(f"{TAG}   parse errors:     {parse_errors}")
    print(f"{TAG}   content chunks:   {len(result_content)} (total {sum(len(c) for c in result_content)} chars)")
    print(f"{TAG}   final_result set: {'YES' if final_result is not None else 'NO'}"
          f" ({len(final_result)} chars)" if final_result else "")

    # --- Assemble result ---
    if final_result:
        result = final_result
        print(f"{TAG} → Using final_result ({len(result)} chars)")
    elif result_content:
        result = "".join(result_content)
        print(f"{TAG} → Using accumulated content ({len(result)} chars from {len(result_content)} chunks)")
    else:
        result = ""
        print(f"{TAG} ⚠️ WARNING: No content extracted from stream!")

    if result:
        print(f"{TAG}   result preview: {result[:500]}")

    return result


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Proxy Gateway requests to AgentCore Runtimes.

    Gateway sends tool invocations with:
    - Event: Contains inputSchema fields (prompt, modelId, etc.)
    - Context: Contains tool name in client_context.custom['bedrockAgentCoreToolName']

    Returns:
        Gateway-compatible response with statusCode and body
    """
    request_start = time.time()
    tool_name = None

    try:
        # ── 1. Extract tool name ──
        if context and hasattr(context, 'client_context') and context.client_context:
            custom_data = getattr(context.client_context, 'custom', {})
            if custom_data:
                full_tool_name = custom_data.get('bedrockAgentCoreToolName', '')
                if full_tool_name:
                    parts = full_tool_name.split('___')
                    tool_name = parts[1] if len(parts) == 2 else full_tool_name

        TAG = f"[PROXY:{tool_name or 'unknown'}]"

        # ── 2. Extract & validate inputs ──
        prompt = event.get('prompt', '')
        model_id = event.get('modelId')
        workspace_id = event.get('workspaceId')

        print(f"{TAG} ── REQUEST ──")
        print(f"{TAG}   tool_name:    {tool_name}")
        print(f"{TAG}   prompt:       {prompt[:200]}{'…' if len(prompt) > 200 else ''} ({len(prompt)} chars)")
        print(f"{TAG}   modelId:      {model_id}")
        print(f"{TAG}   workspaceId:  {workspace_id}")

        if not tool_name:
            print(f"{TAG} ❌ Missing tool name in Lambda context")
            return {'statusCode': 400, 'body': json.dumps({'error': 'Missing tool name in Lambda context'})}

        if not prompt:
            print(f"{TAG} ❌ Missing prompt in event")
            return {'statusCode': 400, 'body': json.dumps({'error': 'Missing prompt in request'})}

        # ── 3. Guardrails ──
        try:
            _check_payload_size(prompt)
            chain_depth = _check_chain_depth(event)
            prompt = _scan_pii(prompt)
            _check_rate_limit(tool_name)
            _check_circuit_breaker(tool_name)
        except ValueError as guard_err:
            print(f"{TAG} 🛡️ Guardrail rejected: {guard_err}")
            return {'statusCode': 429, 'body': json.dumps({'error': str(guard_err)})}

        # ── 4. Resolve agent ──
        try:
            runtime_arn, agent_type, external_endpoint = _resolve_agent(tool_name)
        except LookupError as e:
            print(f"{TAG} ❌ {e}")
            return {'statusCode': 404, 'body': json.dumps({'error': str(e)})}

        # ── 5. Build payload ──
        payload_dict = _build_payload(prompt, model_id, workspace_id, chain_depth)
        print(f"{TAG} ── PAYLOAD ──")
        print(f"{TAG}   keys:     {list(payload_dict.keys())}")
        print(f"{TAG}   mode:     {payload_dict.get('mode')}")
        print(f"{TAG}   modelId:  {payload_dict.get('modelId')}")
        print(f"{TAG}   depth:    {payload_dict.get('_chainDepth')}")

        payload = json.dumps(payload_dict).encode('utf-8')

        # ── 6a. External agent → HTTP ──
        if agent_type == "external" and external_endpoint:
            print(f"{TAG} → Routing to external endpoint")
            return _invoke_external_agent(external_endpoint, payload_dict, tool_name)

        # ── 6b. AgentCore Runtime invocation ──
        session_id = f"gateway-{tool_name}-{str(uuid.uuid4())}"
        invoke_params = {
            'agentRuntimeArn': runtime_arn,
            'runtimeSessionId': session_id,
            'payload': payload
        }
        print(f"{TAG} ── INVOKE ──")
        print(f"{TAG}   session:  {session_id}")
        print(f"{TAG}   arn:      {runtime_arn}")

        invoke_start = time.time()
        runtime_response = agentcore_client.invoke_agent_runtime(**invoke_params)
        invoke_latency = round(time.time() - invoke_start, 2)

        content_type = runtime_response.get("contentType", "")
        print(f"{TAG} ── RESPONSE ──")
        print(f"{TAG}   contentType:    {content_type}")
        print(f"{TAG}   invoke latency: {invoke_latency}s")

        # ── 7. Parse response ──
        if "text/event-stream" in content_type:
            result = _parse_sse_stream(runtime_response["response"], tool_name)

        elif content_type == "application/json":
            print(f"{TAG} Processing JSON response")
            chunks = []
            for chunk in runtime_response.get("response", []):
                chunks.append(chunk.decode('utf-8'))
            response_data = json.loads(''.join(chunks))
            result = response_data.get('response', '')
            print(f"{TAG}   JSON result: {len(result)} chars")

        else:
            print(f"{TAG} ⚠️ Unknown content type: {content_type}")
            result = str(runtime_response)

        # ── 8. Post-processing & return ──
        result = _scan_pii(result)
        result = _truncate_response(result)
        _record_success(tool_name)

        total_latency = round(time.time() - request_start, 2)
        print(f"{TAG} ── DONE ──")
        print(f"{TAG}   result length:  {len(result)} chars")
        print(f"{TAG}   total latency:  {total_latency}s")
        print(f"{TAG}   result preview: {result[:500] if result else 'EMPTY'}")

        return {
            'statusCode': 200,
            'body': json.dumps({'result': result})
        }

    except Exception as e:
        total_latency = round(time.time() - request_start, 2)
        tag = f"[PROXY:{tool_name or 'unknown'}]"
        print(f"{tag} ❌ EXCEPTION after {total_latency}s: {e}")
        import traceback
        traceback.print_exc()
        if tool_name:
            _record_failure(tool_name)

        return {
            'statusCode': 500,
            'body': json.dumps({'error': 'Internal server error', 'message': str(e)})
        }


def _invoke_external_agent(endpoint: str, payload: dict, tool_name: str) -> dict:
    """외부 agent 엔드포인트에 HTTP POST로 호출."""
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=120) as resp:
            body = resp.read().decode("utf-8")
            try:
                result_data = json.loads(body)
                result = result_data.get("result") or result_data.get("response") or body
            except json.JSONDecodeError:
                result = body

        print(f"External agent {tool_name} responded successfully")
        return {
            "statusCode": 200,
            "body": json.dumps({"result": result}),
        }

    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8") if e.fp else str(e)
        print(f"External agent {tool_name} HTTP error {e.code}: {error_body}")
        return {
            "statusCode": e.code,
            "body": json.dumps({"error": f"External agent error: {error_body}"}),
        }
    except Exception as e:
        print(f"External agent {tool_name} error: {e}")
        return {
            "statusCode": 502,
            "body": json.dumps({"error": f"Failed to reach external agent: {str(e)}"}),
        }
