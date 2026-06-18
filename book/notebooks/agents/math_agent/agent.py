"""
Math Agent — Strands + Bedrock AgentCore Runtime

Solves mathematical problems using Strands Agent with calculator and
equation solver tools. Supports standalone and subagent modes for
multi-agent latency optimization.
"""
import os
import sys
import math
import re
import logging

from strands import Agent, tool
from strands.models.bedrock import BedrockModel
from strands.models.model import CacheConfig
from strands.hooks import BeforeInvocationEvent, BeforeToolCallEvent, HookProvider, HookRegistry
from bedrock_agentcore import BedrockAgentCoreApp
from sympy import symbols, solve
from sympy.parsing.sympy_parser import parse_expr
from sympy.core.sympify import SympifyError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("math_agent")
logging.getLogger("botocore").setLevel(logging.WARNING)

app = BedrockAgentCoreApp()

os.environ["AWS_DEFAULT_REGION"] = os.environ.get("AWS_REGION", "us-west-2")

DEFAULT_MODEL_ID = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"

MAX_TOOL_CALLS = 15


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


# ── Tools ────────────────────────────────────────────────────

_SAFE_NS = {
    "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos,
    "tan": math.tan, "log": math.log, "log10": math.log10,
    "exp": math.exp, "abs": abs, "pow": pow, "round": round,
    "pi": math.pi, "e": math.e, "__builtins__": {},
}


@tool
def calculator(expression: str) -> str:
    """Perform arithmetic calculations with high precision.

    Supports basic operations (+, -, *, /, **) and math functions
    (sqrt, sin, cos, tan, log, log10, exp, abs, pow, round)
    and constants (pi, e).

    Args:
        expression: Mathematical expression to evaluate.
                   Examples: "2 + 2", "sqrt(16)", "(3.14 * 5**2) / 2"

    Returns:
        Calculation result or error message.
    """
    try:
        expression = expression.strip()
        if not re.match(r"^[0-9+\-*/().,\s\w]+$", expression):
            return "Error: Expression contains invalid characters."
        result = eval(expression, {"__builtins__": {}}, _SAFE_NS)
        logger.info(f"calc: {expression} = {result}")
        return f"Result: {result}"
    except ZeroDivisionError:
        return "Error: Division by zero"
    except Exception as exc:
        return f"Error: {type(exc).__name__} - {exc}"


@tool
def equation_solver(equation: str, variable: str = "x") -> str:
    """Solve algebraic equations symbolically using SymPy.

    Handles linear, quadratic, polynomial, and transcendental equations.

    Args:
        equation: Equation to solve. Use "expr = value" or just "expr" (assumes = 0).
                 Examples: "x**2 - 4 = 0", "2*x + 3 = 7", "x**3 - 6*x**2 + 11*x - 6"
        variable: Variable to solve for. Default: "x".

    Returns:
        Solutions or error message.
    """
    try:
        equation = equation.replace("^", "**")
        var = symbols(variable)
        if "=" in equation:
            left, right = equation.split("=", 1)
            expr = parse_expr(left.strip()) - parse_expr(right.strip())
        else:
            expr = parse_expr(equation.strip())
        solutions = solve(expr, var)
        if not solutions:
            return "No solution found"
        sols_str = ", ".join(f"{variable} = {s}" for s in solutions)
        result = f"Solutions: {sols_str}" if len(solutions) > 1 else f"Solution: {sols_str}"
        logger.info(f"equation: {equation} → {result}")
        return result
    except SympifyError as exc:
        return f"Error: Cannot parse equation - {exc}"
    except Exception as exc:
        return f"Error: {type(exc).__name__} - {exc}"


# ── System Prompts ───────────────────────────────────────────

STANDALONE_PROMPT = """\
You are an expert mathematics assistant.

WORKFLOW:
1. ANALYZE — Identify the problem type and required tools.
2. SOLVE — Use calculator for arithmetic, equation_solver for equations. Show steps.
3. VERIFY — Substitute solutions back and verify with calculator.
4. EXPLAIN — Provide a clear, educational explanation.

RULES:
- ALWAYS use tools for calculations. Never estimate or guess.
- Verify every solution with calculator.
- Use Markdown with sections: Problem, Solution, Verification, Explanation.
"""

SUBAGENT_PROMPT = """\
You are a precise math calculator acting as a subagent.

RULES:
- Use calculator for arithmetic, equation_solver for equations.
- Return ONLY numerical results. No educational explanations.
- Format: list each calculation and its result.
- Be concise and fast.
"""


# ── Helpers ──────────────────────────────────────────────────

def _resolve_model_id(payload: dict) -> str:
    """Extract and normalize model ID from payload."""
    model_id = payload.get("modelId")
    if not model_id:
        provider = payload.get("provider")
        model_name = payload.get("modelName")
        if provider and model_name:
            model_id = f"{provider}.{model_name}"
    model_id = model_id or DEFAULT_MODEL_ID
    # CAESAR format: "bedrock.us.anthropic.claude-..." → "us.anthropic.claude-..."
    if model_id.startswith("bedrock."):
        model_id = model_id[len("bedrock."):]
    return model_id


def _build_messages(conversation_history: list) -> list:
    """Convert conversation history to Strands messages format."""
    messages = []
    for msg in conversation_history or []:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": [{"text": content}]})
    return messages


# ── AgentCore Entrypoint ─────────────────────────────────────

@app.entrypoint
async def invoke(payload, context):
    """AgentCore Runtime entrypoint with streaming support."""
    logger.info(f"Invocation started — session: {context.session_id}")

    is_subagent = False

    try:
        user_message = payload.get("prompt", "")
        if not user_message:
            yield {"type": "error", "data": "No prompt provided.", "metadata": {"status": "error"}}
            return

        mode = payload.get("mode", "standalone").strip().lower()
        is_subagent = mode == "subagent"
        model_id = _resolve_model_id(payload)
        history = payload.get("conversation_history", [])

        logger.info(f"mode={mode}, model={model_id}")

        bedrock_model = BedrockModel(
            model_id=model_id,
            region_name="us-west-2",
            max_tokens=2000 if is_subagent else 4096,
            temperature=0.0 if is_subagent else 0.3,
            cache_config=CacheConfig(strategy="auto"),
        )

        agent = Agent(
            model=bedrock_model,
            tools=[calculator, equation_solver],
            system_prompt=SUBAGENT_PROMPT if is_subagent else STANDALONE_PROMPT,
            messages=_build_messages(history),
            hooks=[ToolCallLimiter()],
        )

        if not is_subagent:
            yield {"type": "thinking", "data": "Analyzing math problem..."}

        result = agent(user_message)
        solution = str(result)

        logger.info(f"Solved ({mode}): {len(solution)} chars")

        yield {
            "type": "result",
            "data": solution,
            "metadata": {
                "problem": user_message,
                "status": "success",
                "session_id": context.session_id,
                "model_used": model_id,
                "mode": mode,
            },
        }

    except Exception as exc:
        import traceback
        logger.error(f"Error: {exc}\n{traceback.format_exc()}")

        error_payload = {
            "status": "error",
            "error_type": type(exc).__name__,
            "error_message": str(exc),
            "agent": "math_agent",
            "retryable": isinstance(exc, (TimeoutError, ConnectionError)),
        }

        if is_subagent:
            import json as _json
            yield {
                "type": "result",
                "data": _json.dumps(error_payload, ensure_ascii=False),
                "metadata": {"status": "error", "mode": "subagent"},
            }
        else:
            yield {
                "type": "error",
                "data": f"Error solving problem: {exc}",
                "metadata": error_payload,
            }


if __name__ == "__main__":
    logger.info("Starting Math Agent (Strands + AgentCore Runtime)")
    app.run()
