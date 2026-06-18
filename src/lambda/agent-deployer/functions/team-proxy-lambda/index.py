"""
Team Proxy Lambda — lightweight per-team proxy for AgentCore Gateway.

Unlike the shared Proxy Lambda (which does DynamoDB lookup every call),
this Lambda has agent name → Runtime ARN mappings baked into environment
variables at creation time. No DynamoDB dependency.

Environment variables:
  AGENT_MAPPINGS: JSON string of {agent_name: runtime_arn}
  AGENTCORE_REGION: Region where AgentCore Runtimes run (default: us-west-2)
"""

import boto3
from botocore.config import Config
import json
import os
import re
import time
import uuid
from typing import Dict, Any

# Agent mappings baked at Lambda creation time
_AGENT_MAPPINGS = json.loads(os.environ.get("AGENT_MAPPINGS", "{}"))
AGENTCORE_REGION = os.environ.get("AGENTCORE_REGION", "us-west-2")

agentcore_config = Config(region_name=AGENTCORE_REGION, read_timeout=590)
agentcore_client = boto3.client("bedrock-agentcore", config=agentcore_config)

# Guardrails
MAX_PROMPT_LENGTH = 100_000
MAX_RESPONSE_LENGTH = 500_000
MAX_CHAIN_DEPTH = 5
PII_PATTERNS = None

# Rate limit / circuit breaker (per Lambda instance)
_rate_counters: Dict[str, dict] = {}
_circuit_state: Dict[str, dict] = {}
RATE_LIMIT_PER_MIN = 100
CIRCUIT_FAILURE_THRESHOLD = 5
CIRCUIT_OPEN_DURATION = 60


def _scan_pii(text: str) -> str:
    global PII_PATTERNS
    if PII_PATTERNS is None:
        PII_PATTERNS = [
            (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"), "[EMAIL]"),
            (re.compile(r"\b\d{3}[-.]?\d{3,4}[-.]?\d{4}\b"), "[PHONE]"),
        ]
    for pattern, replacement in PII_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def _check_rate_limit(tool_name: str) -> None:
    now = time.time()
    counter = _rate_counters.get(tool_name)
    if not counter or (now - counter["window_start"]) > 60:
        _rate_counters[tool_name] = {"count": 1, "window_start": now}
        return
    counter["count"] += 1
    if counter["count"] > RATE_LIMIT_PER_MIN:
        raise ValueError(f"Rate limit exceeded for {tool_name} ({RATE_LIMIT_PER_MIN}/min)")


def _check_circuit_breaker(tool_name: str) -> None:
    state = _circuit_state.get(tool_name)
    if not state or state["state"] == "CLOSED":
        return
    if state["state"] == "OPEN":
        if time.time() - state["open_at"] > CIRCUIT_OPEN_DURATION:
            state["state"] = "HALF_OPEN"
            return
        raise ValueError(f"Circuit breaker OPEN for {tool_name}")


def _record_success(tool_name: str) -> None:
    _circuit_state[tool_name] = {"failures": 0, "state": "CLOSED", "open_at": 0}


def _record_failure(tool_name: str) -> None:
    state = _circuit_state.get(tool_name, {"failures": 0, "state": "CLOSED", "open_at": 0})
    state["failures"] += 1
    if state["failures"] >= CIRCUIT_FAILURE_THRESHOLD:
        state["state"] = "OPEN"
        state["open_at"] = time.time()
    _circuit_state[tool_name] = state


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Route Gateway tool invocations to the correct AgentCore Runtime."""
    tool_name = None
    try:
        # Extract tool name from Lambda context
        if context and hasattr(context, "client_context") and context.client_context:
            custom_data = getattr(context.client_context, "custom", {})
            if custom_data:
                full_tool_name = custom_data.get("bedrockAgentCoreToolName", "")
                if full_tool_name:
                    parts = full_tool_name.split("___")
                    tool_name = parts[1] if len(parts) == 2 else full_tool_name

        prompt = event.get("prompt", "")
        model_id = event.get("modelId")
        workspace_id = event.get("workspaceId")

        if not tool_name:
            return {"statusCode": 400, "body": json.dumps({"error": "Missing tool name"})}
        if not prompt:
            return {"statusCode": 400, "body": json.dumps({"error": "Missing prompt"})}

        # Guardrails
        if len(prompt) > MAX_PROMPT_LENGTH:
            return {"statusCode": 429, "body": json.dumps({"error": "Prompt too large"})}
        chain_depth = int(event.get("_chainDepth", 0))
        if chain_depth >= MAX_CHAIN_DEPTH:
            return {"statusCode": 429, "body": json.dumps({"error": "Chain depth exceeded"})}
        prompt = _scan_pii(prompt)
        _check_rate_limit(tool_name)
        _check_circuit_breaker(tool_name)

        # Resolve from baked-in mappings (no DynamoDB)
        mapping_value = _AGENT_MAPPINGS.get(tool_name)
        if not mapping_value:
            print(f"Agent {tool_name} not in mappings: {list(_AGENT_MAPPINGS.keys())}")
            return {"statusCode": 404, "body": json.dumps({"error": f"Agent {tool_name} not found"})}

        # Build payload
        payload_dict = {
            "prompt": prompt,
            "skip_summary": True,
            "_chainDepth": chain_depth + 1,
        }
        if model_id:
            payload_dict["modelId"] = model_id
        if workspace_id:
            payload_dict["workspaceId"] = workspace_id

        # External agent: HTTP POST
        if mapping_value.startswith("external:"):
            endpoint_url = mapping_value[9:]
            return _invoke_external_agent(endpoint_url, payload_dict, tool_name)

        # AgentCore Runtime agent
        runtime_arn = mapping_value
        session_id = f"team-{tool_name}-{uuid.uuid4()}"
        response = agentcore_client.invoke_agent_runtime(
            agentRuntimeArn=runtime_arn,
            runtimeSessionId=session_id,
            payload=json.dumps(payload_dict).encode("utf-8"),
        )

        # Parse response
        result_chunks = []
        content_type = response.get("contentType", "")
        if "text/event-stream" in content_type:
            for line in response["response"].iter_lines(chunk_size=10):
                if line:
                    decoded = line.decode("utf-8")
                    if decoded.startswith("data: "):
                        result_chunks.append(decoded[6:])
            result = "\n".join(result_chunks)
        elif content_type == "application/json":
            for chunk in response.get("response", []):
                result_chunks.append(chunk.decode("utf-8"))
            data = json.loads("".join(result_chunks))
            result = data.get("response", "")
        else:
            for chunk in response.get("response", []):
                if isinstance(chunk, bytes):
                    result_chunks.append(chunk.decode("utf-8"))
                elif isinstance(chunk, dict) and "bytes" in chunk:
                    result_chunks.append(chunk["bytes"].decode("utf-8"))
            result = "".join(result_chunks)

        # Response guardrails
        result = _scan_pii(result)
        if len(result) > MAX_RESPONSE_LENGTH:
            result = result[:MAX_RESPONSE_LENGTH] + "\n[TRUNCATED]"
        _record_success(tool_name)

        return {"statusCode": 200, "body": json.dumps({"result": result})}

    except ValueError as ve:
        return {"statusCode": 429, "body": json.dumps({"error": str(ve)})}
    except Exception as e:
        print(f"Error in team proxy lambda: {e}")
        import traceback
        traceback.print_exc()
        if tool_name:
            _record_failure(tool_name)
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}


def _invoke_external_agent(endpoint: str, payload: dict, tool_name: str) -> dict:
    """외부 agent에 HTTP POST로 호출."""
    import urllib.request
    import urllib.error
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint, data=data,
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
        _record_success(tool_name)
        return {"statusCode": 200, "body": json.dumps({"result": result})}
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8") if e.fp else str(e)
        _record_failure(tool_name)
        return {"statusCode": e.code, "body": json.dumps({"error": error_body})}
    except Exception as e:
        _record_failure(tool_name)
        return {"statusCode": 502, "body": json.dumps({"error": f"External agent error: {e}"})}
