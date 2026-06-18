import { AgentTemplate } from "./types";

export const AGENT_TEMPLATES: AgentTemplate[] = [
  {
    id: "strands",
    name: "Strands Agent (Recommended)",
    description:
      "Single-agent with tools pattern using Strands Agents framework. Best for production RAG agents with tool-calling capabilities.",
    files: [
      {
        path: "agent.py",
        content: `"""
Strands Agent - AgentCore Runtime Entry Point
"""
import os
import json
import asyncio
from typing import Any, Dict

from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

# --- Tool Definitions ---

@app.tool
def search_workspace(query: str, workspace_id: str = "") -> str:
    """Search documents in the RAG workspace.

    Args:
        query: The search query
        workspace_id: Optional workspace ID to search in
    """
    # TODO: Implement your search logic here
    return json.dumps({
        "results": [
            {"title": "Example Document", "content": f"Search result for: {query}"}
        ]
    })


@app.tool
def search_web(query: str) -> str:
    """Search the web for information not found in workspace documents.

    Args:
        query: The web search query
    """
    # TODO: Implement web search (e.g., DuckDuckGo, Tavily)
    return json.dumps({
        "results": [
            {"title": "Web Result", "snippet": f"Web search result for: {query}"}
        ]
    })


# --- System Prompt ---

SYSTEM_PROMPT = """You are a helpful AI assistant with access to tools.

When answering questions:
1. First search the workspace for relevant documents
2. If workspace results are insufficient, search the web
3. Always cite your sources
4. Be concise and accurate
"""


# --- Entrypoint ---

@app.entrypoint
async def invoke(payload: Dict[str, Any], context: Any = None):
    """Main agent entrypoint for AgentCore Runtime."""
    prompt = payload.get("prompt", "")
    model_id = payload.get("modelId", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")

    yield {"type": "metadata", "data": json.dumps({"model": model_id})}

    try:
        # Create agent with tools
        agent = app.create_agent(
            model_id=model_id,
            system_prompt=SYSTEM_PROMPT,
            tools=[search_workspace, search_web],
        )

        # Run the agent
        async for event in agent.stream(prompt):
            if event.get("type") == "thinking":
                yield {"type": "thinking", "data": event["data"]}
            else:
                yield {"type": "content", "data": event.get("data", "")}

    except Exception as e:
        yield {"type": "error", "data": str(e)}


if __name__ == "__main__":
    app.run()
`,
        language: "py",
      },
      {
        path: "requirements.txt",
        content: `bedrock-agentcore>=0.1.0
boto3>=1.35.0
`,
        language: "txt",
      },
    ],
  },
  {
    id: "crewai",
    name: "CrewAI Multi-Agent",
    description:
      "Multi-agent crew with specialized roles using CrewAI framework. Best for complex workflows requiring multiple reasoning steps and verification.",
    files: [
      {
        path: "agentcore_wrapper.py",
        content: `"""
CrewAI Agent - AgentCore Runtime Wrapper
"""
import os
import json
import asyncio
from typing import Any, Dict

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from src.crew import create_crew

app = BedrockAgentCoreApp()


@app.entrypoint
async def invoke(payload: Dict[str, Any], context: Any = None):
    """Main entrypoint that wraps CrewAI crew execution."""
    prompt = payload.get("prompt", "")
    model_id = payload.get("modelId", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")

    yield {"type": "metadata", "data": json.dumps({"model": model_id, "framework": "crewai"})}

    try:
        crew = create_crew(model_id=model_id)

        # Run crew with streaming
        result = await asyncio.to_thread(
            crew.kickoff, inputs={"query": prompt}
        )

        yield {"type": "content", "data": str(result)}

    except Exception as e:
        yield {"type": "error", "data": str(e)}


if __name__ == "__main__":
    app.run()
`,
        language: "py",
      },
      {
        path: "src/__init__.py",
        content: "",
        language: "py",
      },
      {
        path: "src/crew.py",
        content: `"""
CrewAI Crew Definition
"""
from crewai import Agent, Task, Crew, Process


def create_crew(model_id: str = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"):
    """Create and return a CrewAI crew with agents and tasks."""

    # --- Agent Definitions ---

    researcher = Agent(
        role="Research Analyst",
        goal="Find accurate and comprehensive information about the given topic",
        backstory="You are an expert researcher with deep analytical skills.",
        verbose=True,
        llm=model_id,
    )

    writer = Agent(
        role="Content Writer",
        goal="Create clear, well-structured responses based on research findings",
        backstory="You are a skilled technical writer who excels at explaining complex topics.",
        verbose=True,
        llm=model_id,
    )

    reviewer = Agent(
        role="Quality Reviewer",
        goal="Verify accuracy and completeness of the final output",
        backstory="You are a meticulous reviewer who ensures quality and accuracy.",
        verbose=True,
        llm=model_id,
    )

    # --- Task Definitions ---

    research_task = Task(
        description="Research the following query thoroughly: {query}",
        expected_output="Comprehensive research findings with key facts and sources",
        agent=researcher,
    )

    writing_task = Task(
        description="Write a clear, well-structured response based on the research findings",
        expected_output="A polished, accurate response ready for the user",
        agent=writer,
    )

    review_task = Task(
        description="Review the response for accuracy, completeness, and clarity",
        expected_output="Final verified response with any corrections applied",
        agent=reviewer,
    )

    # --- Crew Assembly ---

    return Crew(
        agents=[researcher, writer, reviewer],
        tasks=[research_task, writing_task, review_task],
        process=Process.sequential,
        verbose=True,
    )
`,
        language: "py",
      },
      {
        path: "requirements.txt",
        content: `bedrock-agentcore>=0.1.0
crewai>=0.80.0
boto3>=1.35.0
`,
        language: "txt",
      },
    ],
  },
  {
    id: "langgraph",
    name: "LangGraph Workflow",
    description:
      "Stateful graph-based workflow using LangGraph. Best for structured data pipelines, conditional branching, and complex orchestration patterns.",
    files: [
      {
        path: "agent.py",
        content: `"""
LangGraph Agent - AgentCore Runtime Entry Point
"""
import os
import json
from typing import Any, Dict

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from workflow import create_workflow

app = BedrockAgentCoreApp()


@app.entrypoint
async def invoke(payload: Dict[str, Any], context: Any = None):
    """Main entrypoint that runs the LangGraph workflow."""
    prompt = payload.get("prompt", "")
    model_id = payload.get("modelId", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")

    yield {"type": "metadata", "data": json.dumps({"model": model_id, "framework": "langgraph"})}

    try:
        workflow = create_workflow(model_id=model_id)

        # Run workflow
        initial_state = {"query": prompt, "messages": [], "result": ""}

        async for event in workflow.astream(initial_state):
            for node_name, node_output in event.items():
                if "result" in node_output and node_output["result"]:
                    yield {"type": "content", "data": node_output["result"]}
                elif "messages" in node_output:
                    for msg in node_output.get("messages", []):
                        yield {"type": "thinking", "data": f"[{node_name}] {msg}"}

    except Exception as e:
        yield {"type": "error", "data": str(e)}


if __name__ == "__main__":
    app.run()
`,
        language: "py",
      },
      {
        path: "workflow.py",
        content: `"""
LangGraph Workflow Definition
"""
from typing import TypedDict, List, Literal
from langgraph.graph import StateGraph, END


class AgentState(TypedDict):
    query: str
    messages: List[str]
    result: str
    category: str


def classify_query(state: AgentState) -> AgentState:
    """Classify the incoming query to determine routing."""
    query = state["query"].lower()

    # Simple classification logic - replace with LLM-based classification
    if any(word in query for word in ["search", "find", "document"]):
        category = "search"
    elif any(word in query for word in ["summarize", "summary", "explain"]):
        category = "summarize"
    else:
        category = "general"

    return {
        **state,
        "category": category,
        "messages": state["messages"] + [f"Query classified as: {category}"],
    }


def route_query(state: AgentState) -> Literal["search_node", "summarize_node", "general_node"]:
    """Route to the appropriate processing node."""
    category = state.get("category", "general")
    if category == "search":
        return "search_node"
    elif category == "summarize":
        return "summarize_node"
    return "general_node"


def search_node(state: AgentState) -> AgentState:
    """Handle search queries."""
    # TODO: Implement actual search logic
    return {
        **state,
        "result": f"Search results for: {state['query']}",
        "messages": state["messages"] + ["Executed search"],
    }


def summarize_node(state: AgentState) -> AgentState:
    """Handle summarization queries."""
    # TODO: Implement actual summarization logic
    return {
        **state,
        "result": f"Summary for: {state['query']}",
        "messages": state["messages"] + ["Executed summarization"],
    }


def general_node(state: AgentState) -> AgentState:
    """Handle general queries."""
    # TODO: Implement general response logic
    return {
        **state,
        "result": f"Response for: {state['query']}",
        "messages": state["messages"] + ["Executed general response"],
    }


def create_workflow(model_id: str = ""):
    """Create and compile the LangGraph workflow."""
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("classify", classify_query)
    graph.add_node("search_node", search_node)
    graph.add_node("summarize_node", summarize_node)
    graph.add_node("general_node", general_node)

    # Add edges
    graph.set_entry_point("classify")
    graph.add_conditional_edges("classify", route_query)
    graph.add_edge("search_node", END)
    graph.add_edge("summarize_node", END)
    graph.add_edge("general_node", END)

    return graph.compile()
`,
        language: "py",
      },
      {
        path: "requirements.txt",
        content: `bedrock-agentcore>=0.1.0
langgraph>=0.2.0
langchain-aws>=0.2.0
boto3>=1.35.0
`,
        language: "txt",
      },
    ],
  },
];
