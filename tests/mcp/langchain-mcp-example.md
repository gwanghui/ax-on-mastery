LangChain을 사용하여 MCP (Model Context Protocol) 클라이언트를 구현하는 예시 코드를 보여드리겠습니다.

1. 기본 MCP 클라이언트 구현

import asyncio
from typing import Optional
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_core.tools import Tool
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate

class MCPClient:
    def __init__(self):
        self.session: Optional[ClientSession] = None
        self.tools: list[Tool] = []
    
    async def connect_to_server(self, server_script_path: str):
        """MCP 서버에 연결"""
        server_params = StdioServerParameters(
            command="python",
            args=[server_script_path],
        )
        
        stdio_transport = await stdio_client(server_params)
        self.stdio, self.write = stdio_transport
        self.session = ClientSession(self.stdio, self.write)
        
        await self.session.initialize()
        
        # 사용 가능한 도구 목록 가져오기
        response = await self.session.list_tools()
        
        # MCP 도구를 LangChain 도구로 변환
        self.tools = [
            self._convert_to_langchain_tool(tool)
            for tool in response.tools
        ]
        
        return self.tools
    
    def _convert_to_langchain_tool(self, mcp_tool) -> Tool:
        """MCP 도구를 LangChain Tool로 변환"""
        async def tool_func(**kwargs):
            result = await self.session.call_tool(mcp_tool.name, kwargs)
            return result.content[0].text if result.content else ""
        
        return Tool(
            name=mcp_tool.name,
            description=mcp_tool.description or f"Tool: {mcp_tool.name}",
            func=lambda **kwargs: asyncio.run(tool_func(**kwargs)),
            coroutine=tool_func
        )
    
    async def close(self):
        """연결 종료"""
        if self.session:
            await self.session.close()

async def main():
    # MCP 클라이언트 초기화
    client = MCPClient()
    
    try:
        # MCP 서버에 연결 (예: filesystem 서버)
        tools = await client.connect_to_server("path/to/mcp_server.py")
        
        print(f"Connected to MCP server. Available tools: {[t.name for t in tools]}")
        
        # LangChain Agent 설정
        llm = ChatAnthropic(model="claude-3-5-sonnet-20241022")
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful assistant with access to tools."),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ])
        
        agent = create_tool_calling_agent(llm, tools, prompt)
        agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)
        
        # Agent 실행
        result = await agent_executor.ainvoke({
            "input": "Read the contents of README.md file"
        })
        
        print(f"\nResult: {result['output']}")
        
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(main())
2. 실용적인 MCP 파일시스템 클라이언트 예시

import asyncio
from contextlib import asynccontextmanager
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_core.tools import StructuredTool
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

class FileReadInput(BaseModel):
    """파일 읽기 입력 스키마"""
    path: str = Field(description="읽을 파일의 경로")

class FileWriteInput(BaseModel):
    """파일 쓰기 입력 스키마"""
    path: str = Field(description="쓸 파일의 경로")
    content: str = Field(description="파일에 쓸 내용")

@asynccontextmanager
async def create_mcp_client(server_script: str):
    """MCP 클라이언트 컨텍스트 매니저"""
    server_params = StdioServerParameters(
        command="python",
        args=[server_script],
    )
    
    async with stdio_client(server_params) as (stdio, write):
        async with ClientSession(stdio, write) as session:
            await session.initialize()
            yield session

async def create_filesystem_tools(session: ClientSession):
    """MCP 파일시스템 도구 생성"""
    
    async def read_file(path: str) -> str:
        """파일 읽기"""
        result = await session.call_tool("read_file", {"path": path})
        return result.content[0].text if result.content else ""
    
    async def write_file(path: str, content: str) -> str:
        """파일 쓰기"""
        result = await session.call_tool("write_file", {
            "path": path,
            "content": content
        })
        return "File written successfully"
    
    async def list_directory(path: str = ".") -> str:
        """디렉토리 목록 조회"""
        result = await session.call_tool("list_directory", {"path": path})
        return result.content[0].text if result.content else ""
    
    # LangChain StructuredTool로 변환
    tools = [
        StructuredTool.from_function(
            coroutine=read_file,
            name="read_file",
            description="Read contents of a file at the specified path",
            args_schema=FileReadInput,
        ),
        StructuredTool.from_function(
            coroutine=write_file,
            name="write_file",
            description="Write content to a file at the specified path",
            args_schema=FileWriteInput,
        ),
        StructuredTool.from_function(
            coroutine=list_directory,
            name="list_directory",
            description="List files and directories in the specified path",
        ),
    ]
    
    return tools

async def run_agent_with_mcp():
    """MCP를 사용하는 Agent 실행"""
    
    async with create_mcp_client("mcp_filesystem_server.py") as session:
        # MCP 도구 생성
        tools = await create_filesystem_tools(session)
        
        # LLM 및 Agent 설정
        llm = ChatAnthropic(
            model="claude-3-5-sonnet-20241022",
            temperature=0,
        )
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a helpful file management assistant.
            You can read, write, and list files using the available tools.
            Always provide clear feedback about your actions."""),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ])
        
        agent = create_tool_calling_agent(llm, tools, prompt)
        agent_executor = AgentExecutor(
            agent=agent,
            tools=tools,
            verbose=True,
            max_iterations=10,
        )
        
        # 여러 작업 실행
        tasks = [
            "List all files in the current directory",
            "Read the contents of config.json if it exists",
            "Create a new file called test.txt with the content 'Hello MCP!'",
        ]
        
        for task in tasks:
            print(f"\n{'='*60}")
            print(f"Task: {task}")
            print('='*60)
            
            result = await agent_executor.ainvoke({"input": task})
            print(f"\nResult: {result['output']}")

if __name__ == "__main__":
    asyncio.run(run_agent_with_mcp())

3. 고급 예시: 여러 MCP 서버 통합

import asyncio
from typing import List, Dict
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_core.tools import Tool
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate

class MultiMCPClient:
    """여러 MCP 서버를 관리하는 클라이언트"""
    
    def __init__(self):
        self.sessions: Dict[str, ClientSession] = {}
        self.tools: List[Tool] = []
    
    async def add_server(self, name: str, server_script: str):
        """MCP 서버 추가"""
        server_params = StdioServerParameters(
            command="python",
            args=[server_script],
        )
        
        stdio_transport = await stdio_client(server_params)
        stdio, write = stdio_transport
        session = ClientSession(stdio, write)
        await session.initialize()
        
        self.sessions[name] = session
        
        # 서버의 도구 가져오기
        response = await session.list_tools()
        
        # 도구를 LangChain 도구로 변환 (서버 이름을 prefix로 추가)
        for tool in response.tools:
            langchain_tool = await self._create_tool(name, session, tool)
            self.tools.append(langchain_tool)
        
        print(f"Added server '{name}' with {len(response.tools)} tools")
    
    async def _create_tool(self, server_name: str, session: ClientSession, mcp_tool):
        """MCP 도구를 LangChain 도구로 변환"""
        
        async def tool_func(**kwargs):
            result = await session.call_tool(mcp_tool.name, kwargs)
            return result.content[0].text if result.content else ""
        
        return Tool(
            name=f"{server_name}_{mcp_tool.name}",
            description=f"[{server_name}] {mcp_tool.description or mcp_tool.name}",
            coroutine=tool_func,
            func=lambda **kwargs: asyncio.run(tool_func(**kwargs)),
        )
    
    async def close_all(self):
        """모든 세션 종료"""
        for session in self.sessions.values():
            await session.close()

async def main_multi_server():
    """여러 MCP 서버를 사용하는 예시"""
    
    client = MultiMCPClient()
    
    try:
        # 여러 MCP 서버 추가
        await client.add_server("filesystem", "mcp_filesystem_server.py")
        await client.add_server("database", "mcp_database_server.py")
        await client.add_server("web", "mcp_web_scraper_server.py")
        
        # LangChain Agent 설정
        llm = ChatAnthropic(
            model="claude-3-5-sonnet-20241022",
            temperature=0,
        )
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a powerful assistant with access to multiple services:
            - Filesystem operations
            - Database queries
            - Web scraping
            
            Use the appropriate tools to complete tasks efficiently."""),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ])
        
        agent = create_tool_calling_agent(llm, client.tools, prompt)
        agent_executor = AgentExecutor(
            agent=agent,
            tools=client.tools,
            verbose=True,
            max_iterations=15,
        )
        
        # 복잡한 작업 실행
        result = await agent_executor.ainvoke({
            "input": """Please do the following:
            1. List files in the current directory
            2. Query the database for user statistics
            3. Scrape the latest news from example.com
            4. Save a summary to summary.txt
            """
        })
        
        print(f"\n{'='*60}")
        print("Final Result:")
        print('='*60)
        print(result['output'])
        
    finally:
        await client.close_all()

if __name__ == "__main__":
    asyncio.run(main_multi_server())

4. 이 프로젝트에 통합하는 예시
현재 AX on Mastery 프로젝트의 LangChain 어댑터 패턴에 MCP를 통합하는 방법:


# src/lambda/model-interfaces/langchain/functions/request-handler/adapters/mcp_adapter/adapter.py

import asyncio
from typing import Optional, List, Dict, Any
from mcp import ClientSession
from langchain_core.tools import Tool
from genai_core.adapters.base import BaseAdapter
from genai_core.types import ChatBotHistoryItem, ChatBotMessageType

class MCPAdapter(BaseAdapter):
    """MCP 서버와 통합된 어댑터"""
    
    def __init__(self, model_id: str, *args, **kwargs):
        super().__init__(model_id, *args, **kwargs)
        self.mcp_tools: List[Tool] = []
        self.mcp_session: Optional[ClientSession] = None
    
    async def initialize_mcp(self, server_config: Dict[str, Any]):
        """MCP 서버 초기화"""
        # MCP 클라이언트 설정 및 도구 로드
        # (위의 예시 코드 참고)
        pass
    
    def get_additional_tools(self) -> List[Tool]:
        """MCP 도구를 포함한 추가 도구 반환"""
        return self.mcp_tools
    
    async def handle_run(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        chat_history: Optional[List[ChatBotHistoryItem]] = None,
        **kwargs
    ):
        """MCP 도구를 사용한 요청 처리"""
        # 기존 어댑터 패턴 + MCP 도구 통합
        tools = self.get_tools() + self.get_additional_tools()
        
        # Agent 실행
        # (구현 로직)
        pass
이 예시들을 통해 LangChain과 MCP를 통합하여 확장 가능한 AI 애플리케이션을 구축할 수 있습니다. 핵심은 MCP 서버의 도구를 LangChain의 Tool 인터페이스로 변환하고 Agent에서 사용하는 것입니다.