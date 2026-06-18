"""
Math Agent 로컬 테스트 스크립트

사용법:
  cd book/notebooks/agents/math_agent
  pip install strands-agents strands-agents-bedrock sympy
  python test_local.py
"""
import os
import json

os.environ["AWS_DEFAULT_REGION"] = "us-west-2"

from strands import Agent, tool
from strands.models.bedrock import BedrockModel
from strands.models.model import CacheConfig

# agent.py에서 tool과 prompt를 직접 import
from agent import calculator, equation_solver, STANDALONE_PROMPT, SUBAGENT_PROMPT, ToolCallLimiter

MODEL_ID = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"


def create_agent(mode="standalone"):
    model = BedrockModel(
        model_id=MODEL_ID,
        region_name="us-west-2",
        max_tokens=2000 if mode == "subagent" else 4096,
        temperature=0.0 if mode == "subagent" else 0.3,
        cache_config=CacheConfig(strategy="auto"),
    )
    return Agent(
        model=model,
        tools=[calculator, equation_solver],
        system_prompt=SUBAGENT_PROMPT if mode == "subagent" else STANDALONE_PROMPT,
        hooks=[ToolCallLimiter()],
    )


def test_standalone():
    print("=" * 60)
    print("TEST 1: Standalone 모드 — 간단한 계산")
    print("=" * 60)
    agent = create_agent("standalone")
    result = agent("2 + 2는?")
    print(f"Result: {result}\n")

    print("=" * 60)
    print("TEST 2: Standalone 모드 — 방정식 풀이")
    print("=" * 60)
    agent = create_agent("standalone")
    result = agent("x^2 - 5x + 6 = 0을 풀어주세요")
    print(f"Result: {result}\n")

    print("=" * 60)
    print("TEST 3: Standalone 모드 — 복합 계산")
    print("=" * 60)
    agent = create_agent("standalone")
    result = agent("123456789 * 987654321 = ?")
    print(f"Result: {result}\n")


def test_subagent():
    print("=" * 60)
    print("TEST 4: Subagent 모드 — 간단한 계산")
    print("=" * 60)
    agent = create_agent("subagent")
    result = agent("(23467319000000 / 66192960000000) * 100")
    print(f"Result: {result}\n")

    print("=" * 60)
    print("TEST 5: Subagent 모드 — 방정식")
    print("=" * 60)
    agent = create_agent("subagent")
    result = agent("x^3 - 6x^2 + 11x - 6 = 0의 모든 해를 구해줘")
    print(f"Result: {result}\n")


if __name__ == "__main__":
    print("\n🧮 Math Agent 로컬 테스트\n")

    test_standalone()
    test_subagent()

    print("=" * 60)
    print("✅ 모든 테스트 완료")
    print("=" * 60)
