"""Unified CaesarClient - main entry point for pycaesar."""

import json
import logging
import urllib.request
from typing import Iterator, Optional

from pycaesar.auth import CognitoAuth, resolve_stack_config
from pycaesar.chat import ChatAPI
from pycaesar.graphql import GraphQLClient
from pycaesar.models import (
    Application,
    ChatResponse,
    Document,
    EmbeddingModel,
    Model,
    RagEngine,
    SemanticSearchResult,
    Workspace,
)
from pycaesar.rag import RagAPI

logger = logging.getLogger(__name__)


class CaesarClient:
    """Python client for AX on Mastery platform.

    Provides chat (with streaming), RAG operations, and workspace management
    via the AppSync GraphQL API.

    Example:
        >>> # 방법 1: 프론트엔드 UI URL에서 자동 조회
        >>> client = CaesarClient(
        ...     username="user@example.com",
        ...     password="secret",
        ...     user_interface_url="https://d2ot...cloudfront.net",
        ... )

        >>> # 방법 2: GraphQL 엔드포인트 직접 지정
        >>> client = CaesarClient(
        ...     username="user@example.com",
        ...     password="secret",
        ...     graphql_endpoint="https://xxx.appsync-api...",
        ...     user_pool_id="ap-northeast-2_XxxXxx",
        ...     client_id="1a2b3c4d5e",
        ... )

        >>> # 방법 3: CloudFormation 스택 조회 (기본)
        >>> client = CaesarClient(
        ...     username="user@example.com",
        ...     password="secret",
        ...     aws_profile="genai-general",
        ... )
    """

    def __init__(
        self,
        username: str,
        password: str,
        stack_name: str = "AxOnMasteryStack",
        region: str = "ap-northeast-2",
        aws_profile: Optional[str] = None,
        prefix: str = "",
        # 방법 1: 프론트엔드 UI URL에서 aws-exports.json 자동 조회
        user_interface_url: Optional[str] = None,
        # 방법 2: 엔드포인트 직접 지정 (CloudFormation 조회 생략)
        graphql_endpoint: Optional[str] = None,
        user_pool_id: Optional[str] = None,
        client_id: Optional[str] = None,
    ):
        # 우선순위 1: 프론트엔드 UI URL에서 aws-exports.json 자동 조회
        if user_interface_url and not all([graphql_endpoint, user_pool_id, client_id]):
            exports = self._fetch_aws_exports(user_interface_url)
            graphql_endpoint = graphql_endpoint or exports["graphql_endpoint"]
            user_pool_id = user_pool_id or exports["user_pool_id"]
            client_id = client_id or exports["client_id"]
            region = exports.get("region", region)

        # 우선순위 2/3: 직접 지정 또는 CloudFormation 조회
        if not all([graphql_endpoint, user_pool_id, client_id]):
            config = resolve_stack_config(
                stack_name=stack_name,
                region=region,
                aws_profile=aws_profile,
                prefix=prefix,
            )
            graphql_endpoint = graphql_endpoint or config["graphql_endpoint"]
            user_pool_id = user_pool_id or config["user_pool_id"]
            client_id = client_id or config["client_id"]

        # Initialize authentication
        self._auth = CognitoAuth(
            username=username,
            password=password,
            user_pool_id=user_pool_id,
            client_id=client_id,
            region=region,
            aws_profile=aws_profile,
        )

        # Initialize GraphQL client
        self._gql = GraphQLClient(
            endpoint=graphql_endpoint,
            auth_provider=self._auth,
        )

        # Initialize sub-APIs
        self._chat_api = ChatAPI(self._gql, self._auth)
        self._rag_api = RagAPI(self._gql)

        self._region = region
        self._graphql_endpoint = graphql_endpoint

        logger.info("CaesarClient initialized (endpoint: %s)", graphql_endpoint)

    # ── Internal helpers ─────────────────────────────────────────

    @staticmethod
    def _fetch_aws_exports(ui_url: str) -> dict:
        """프론트엔드 UI URL에서 aws-exports.json을 가져와 연결 정보를 반환한다.

        Args:
            ui_url: 프론트엔드 도메인 URL (예: https://d2ot...cloudfront.net)

        Returns:
            dict with keys: graphql_endpoint, user_pool_id, client_id, region
        """
        url = ui_url.rstrip("/")
        if not url.startswith("http"):
            url = f"https://{url}"
        exports_url = f"{url}/aws-exports.json"

        logger.info("Fetching aws-exports.json from %s", exports_url)
        req = urllib.request.Request(
            exports_url,
            headers={"Cache-Control": "no-cache", "Pragma": "no-cache"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())

        graphql_endpoint = data.get("aws_appsync_graphqlEndpoint")
        user_pool_id = data.get("aws_user_pools_id")
        client_id = data.get("aws_user_pools_web_client_id")
        region = data.get("aws_appsync_region") or data.get("aws_project_region")

        if not all([graphql_endpoint, user_pool_id, client_id]):
            raise ValueError(
                f"aws-exports.json에 필수 필드가 누락되었습니다: "
                f"graphqlEndpoint={graphql_endpoint}, "
                f"userPoolId={user_pool_id}, "
                f"clientId={client_id}"
            )

        return {
            "graphql_endpoint": graphql_endpoint,
            "user_pool_id": user_pool_id,
            "client_id": client_id,
            "region": region,
        }

    # ── Properties ──────────────────────────────────────────────

    @property
    def graphql_endpoint(self) -> str:
        return self._graphql_endpoint

    @property
    def graphql_client(self) -> GraphQLClient:
        """Access the underlying GraphQL client for custom queries."""
        return self._gql

    @property
    def auth(self) -> CognitoAuth:
        """Access the auth provider (e.g., to get the current JWT token)."""
        return self._auth

    # ── Chat ────────────────────────────────────────────────────

    def chat(
        self,
        text: str,
        model: Optional[str] = None,
        session_id: Optional[str] = None,
        workspace_id: Optional[str] = None,
        streaming: bool = True,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        top_p: float = 0.9,
        timeout: float = 120,
        **kwargs,
    ) -> ChatResponse:
        """Send a chat message and get the complete response.

        Args:
            text: The message to send
            model: Model name (default: Claude Sonnet 4.5)
            session_id: Reuse an existing session
            workspace_id: Enable RAG mode with a workspace
            streaming: Use streaming (default: True)
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            top_p: Top-p sampling parameter
            timeout: Response timeout in seconds

        Returns:
            ChatResponse with the complete content
        """
        return self._chat_api.chat(
            text=text,
            model=model,
            session_id=session_id,
            workspace_id=workspace_id,
            streaming=streaming,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            timeout=timeout,
            **kwargs,
        )

    def chat_stream(
        self,
        text: str,
        model: Optional[str] = None,
        session_id: Optional[str] = None,
        workspace_id: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        top_p: float = 0.9,
        timeout: float = 120,
        **kwargs,
    ):
        """Send a chat message and return a ChatStream (iterable + metadata).

        Args:
            text: The message to send
            model: Model name (default: Claude Sonnet 4.5)
            session_id: Reuse an existing session
            workspace_id: Enable RAG mode with a workspace
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            top_p: Top-p sampling parameter
            timeout: Response timeout in seconds

        Returns:
            ChatStream: 토큰을 iterate하고 완료 후 .metadata에 접근 가능
        """
        return self._chat_api.chat_stream(
            text=text,
            model=model,
            session_id=session_id,
            workspace_id=workspace_id,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            timeout=timeout,
            **kwargs,
        )

    # ── Models ──────────────────────────────────────────────────

    def list_models(self) -> list[Model]:
        """List available LLM models."""
        return self._rag_api.list_models()

    def list_embedding_models(self) -> list[EmbeddingModel]:
        """List available embedding models."""
        return self._rag_api.list_embedding_models()

    # ── RAG Engines ─────────────────────────────────────────────

    def list_rag_engines(self) -> list[RagEngine]:
        """List available RAG engines."""
        return self._rag_api.list_rag_engines()

    # ── Workspaces ──────────────────────────────────────────────

    def list_workspaces(self) -> list[Workspace]:
        """List all workspaces."""
        return self._rag_api.list_workspaces()

    def get_workspace(self, workspace_id: str) -> Optional[Workspace]:
        """Get a workspace by ID."""
        return self._rag_api.get_workspace(workspace_id)

    def delete_workspace(self, workspace_id: str) -> bool:
        """Delete a workspace."""
        return self._rag_api.delete_workspace(workspace_id)

    def create_aurora_workspace(self, **kwargs) -> Workspace:
        """Create an Aurora PGVector workspace."""
        return self._rag_api.create_aurora_workspace(**kwargs)

    def create_opensearch_workspace(self, **kwargs) -> Workspace:
        """Create an OpenSearch workspace."""
        return self._rag_api.create_opensearch_workspace(**kwargs)

    # ── Documents ───────────────────────────────────────────────

    def list_documents(
        self,
        workspace_id: str,
        document_type: str = "document",
    ) -> list[Document]:
        """List documents in a workspace."""
        return self._rag_api.list_documents(workspace_id, document_type)

    def add_text_document(
        self, workspace_id: str, title: str, content: str
    ) -> dict:
        """Add a text document to a workspace."""
        return self._rag_api.add_text_document(workspace_id, title, content)

    def add_qna_document(
        self, workspace_id: str, question: str, answer: str
    ) -> dict:
        """Add a Q&A document to a workspace."""
        return self._rag_api.add_qna_document(workspace_id, question, answer)

    def delete_document(self, workspace_id: str, document_id: str) -> bool:
        """Delete a document from a workspace."""
        return self._rag_api.delete_document(workspace_id, document_id)

    def add_website(
        self,
        workspace_id: str,
        address: str,
        follow_links: bool = True,
        limit: int = 25,
        content_types: Optional[list[str]] = None,
        sitemap: bool = False,
    ) -> dict:
        """Add a website to a workspace for crawling."""
        return self._rag_api.add_website(
            workspace_id, address, follow_links, limit, content_types, sitemap
        )

    # ── Semantic Search ─────────────────────────────────────────

    def semantic_search(
        self, workspace_id: str, query: str
    ) -> SemanticSearchResult:
        """Perform semantic search on a workspace."""
        return self._rag_api.semantic_search(workspace_id, query)

    # ── Sessions ────────────────────────────────────────────────

    def list_sessions(self) -> list[dict]:
        """List chat sessions."""
        return self._rag_api.list_sessions()

    def get_session(self, session_id: str) -> Optional[dict]:
        """Get a chat session with history."""
        return self._rag_api.get_session(session_id)

    def delete_session(self, session_id: str) -> bool:
        """Delete a chat session."""
        return self._rag_api.delete_session(session_id)

    # ── Applications ────────────────────────────────────────────

    def list_applications(self) -> list[Application]:
        """List configured applications."""
        return self._rag_api.list_applications()

    def get_application(self, application_id: str) -> Optional[Application]:
        """Get an application by ID."""
        return self._rag_api.get_application(application_id)

    # ── Raw GraphQL ─────────────────────────────────────────────

    def execute_graphql(
        self, query: str, variables: Optional[dict] = None
    ) -> dict:
        """Execute a raw GraphQL query/mutation.

        Use this for operations not yet wrapped by the client.
        """
        return self._gql.execute(query, variables)
