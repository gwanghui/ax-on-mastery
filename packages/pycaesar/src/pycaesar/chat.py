"""Chat API: sendQuery mutation + WebSocket subscription for responses."""

import asyncio
import json
import logging
import threading
import uuid
from typing import Callable, Iterator, Optional

from pycaesar.exceptions import CaesarError
from pycaesar.graphql import GraphQLClient
from pycaesar.models import ChatRequest, ChatResponse
from pycaesar.websocket import AppSyncWebSocket

logger = logging.getLogger(__name__)


class ChatStream:
    """chat_stream()의 반환값. 토큰을 iterate하고, 완료 후 metadata에 접근할 수 있다.

    Example:
        >>> stream = client.chat_stream(text="안녕하세요", workspace_id="ws-123")
        >>> for token in stream:
        ...     print(token, end="", flush=True)
        >>> # 스트리밍 완료 후 메타데이터 접근
        >>> if stream.metadata and "documents" in stream.metadata:
        ...     for doc in stream.metadata["documents"]:
        ...         print(doc["metadata"]["path"])
    """

    def __init__(self, token_iter: Iterator[str], metadata_holder: dict):
        self._iter = token_iter
        self._metadata_holder = metadata_holder

    def __iter__(self):
        yield from self._iter

    @property
    def metadata(self) -> Optional[dict]:
        """스트리밍 완료 후 final_response의 메타데이터를 반환한다."""
        return self._metadata_holder.get("value")

SEND_QUERY_MUTATION = """
mutation SendQuery($data: String) {
    sendQuery(data: $data)
}
"""


class ChatAPI:
    """Provides chat functionality via AppSync GraphQL + WebSocket."""

    def __init__(self, graphql_client: GraphQLClient, auth_provider):
        self._gql = graphql_client
        self._auth = auth_provider

    def send_query(self, request: ChatRequest) -> str:
        """Send a chat query via the sendQuery mutation.

        Returns the session_id to subscribe to for responses.
        """
        if not request.session_id:
            request.session_id = str(uuid.uuid4())

        data_json = json.dumps(request.to_send_query_data())

        self._gql.execute(
            SEND_QUERY_MUTATION,
            variables={"data": data_json},
        )

        return request.session_id

    def chat(
        self,
        text: str,
        model: Optional[str] = None,
        provider: str = "bedrock",
        session_id: Optional[str] = None,
        workspace_id: Optional[str] = None,
        streaming: bool = True,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        top_p: float = 0.9,
        timeout: float = 120,
        **kwargs,
    ) -> ChatResponse:
        """Send a chat message and wait for the complete response.

        Args:
            text: The message text
            model: Model name (default: Claude Sonnet 4.5)
            provider: Model provider (default: bedrock)
            session_id: Reuse existing session (auto-generated if None)
            workspace_id: Optional workspace for RAG mode
            streaming: Enable streaming (default: True)
            max_tokens: Max output tokens
            temperature: Sampling temperature
            top_p: Top-p sampling
            timeout: WebSocket timeout in seconds

        Returns:
            ChatResponse with the complete response content
        """
        request = ChatRequest(
            text=text,
            session_id=session_id,
            workspace_id=workspace_id,
            streaming=streaming,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            **({"model_name": model} if model else {}),
            provider=provider,
            **kwargs,
        )

        if not request.session_id:
            request.session_id = str(uuid.uuid4())
        sid = request.session_id

        ws = AppSyncWebSocket(
            realtime_endpoint=self._gql.realtime_endpoint,
            api_host=self._gql.api_host,
            auth_provider=self._auth,
        )

        # 구독 활성화 후 쿼리를 전송하여 토큰 유실 방지
        def _do_send():
            data_json = json.dumps(request.to_send_query_data())
            self._gql.execute(
                SEND_QUERY_MUTATION, variables={"data": data_json}
            )

        result = _collect_response(ws, sid, timeout, send_query_fn=_do_send)
        return result

    def chat_stream(
        self,
        text: str,
        model: Optional[str] = None,
        provider: str = "bedrock",
        session_id: Optional[str] = None,
        workspace_id: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        top_p: float = 0.9,
        timeout: float = 120,
        **kwargs,
    ) -> Iterator[str]:
        """Send a chat message and yield response tokens as they arrive.

        Args:
            text: The message text
            model: Model name
            provider: Model provider
            session_id: Reuse existing session
            workspace_id: Optional workspace for RAG mode
            max_tokens: Max output tokens
            temperature: Sampling temperature
            top_p: Top-p sampling
            timeout: WebSocket timeout in seconds

        Yields:
            String tokens as they are generated
        """
        request = ChatRequest(
            text=text,
            session_id=session_id,
            workspace_id=workspace_id,
            streaming=True,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            **({"model_name": model} if model else {}),
            provider=provider,
            **kwargs,
        )

        if not request.session_id:
            request.session_id = str(uuid.uuid4())
        sid = request.session_id

        ws = AppSyncWebSocket(
            realtime_endpoint=self._gql.realtime_endpoint,
            api_host=self._gql.api_host,
            auth_provider=self._auth,
        )

        # 구독 활성화 후 쿼리를 전송하여 토큰 유실 방지
        def _do_send():
            data_json = json.dumps(request.to_send_query_data())
            self._gql.execute(
                SEND_QUERY_MUTATION, variables={"data": data_json}
            )

        metadata_holder: dict = {}
        tokens = _stream_tokens(
            ws, sid, timeout,
            send_query_fn=_do_send,
            result_metadata=metadata_holder,
        )
        return ChatStream(tokens, metadata_holder)


def _collect_response(
    ws: AppSyncWebSocket,
    session_id: str,
    timeout: float,
    send_query_fn: Optional[Callable[[], None]] = None,
) -> ChatResponse:
    """Subscribe and assemble the full response (sequenceNumber 기반 정렬).

    send_query_fn이 지정되면 구독 활성화(start_ack) 후에 호출하여
    토큰이 구독 전에 발행되는 경쟁 조건을 방지한다.
    """
    # sequenceNumber → value 맵으로 수집하여 순서 보장
    token_map: dict[int, str] = {}
    final_data = {}

    async def _run():
        nonlocal final_data
        async for msg in ws.subscribe(
            session_id,
            timeout=timeout,
            on_subscribed=send_query_fn,
        ):
            action = msg.get("action", "")
            if action == "llm_new_token":
                token_data = msg.get("data", {}).get("token", {})
                seq = token_data.get("sequenceNumber")
                value = token_data.get("value", "")
                if seq is not None:
                    token_map[seq] = value
                elif value:
                    fallback_seq = max(token_map.keys(), default=0) + 1
                    token_map[fallback_seq] = value
            elif action == "final_response":
                final_data = msg.get("data", {})
            elif action == "error":
                error_content = msg.get("data", {}).get("content", "Unknown error")
                raise CaesarError(f"Chat error: {error_content}")

    asyncio.run(_run())

    # sequenceNumber 순서대로 조립
    ordered_tokens = "".join(
        token_map[seq] for seq in sorted(token_map.keys())
    )
    content = final_data.get("content", ordered_tokens)
    return ChatResponse(
        session_id=session_id,
        content=content,
        metadata=final_data.get("metadata"),
    )


def _stream_tokens(
    ws: AppSyncWebSocket,
    session_id: str,
    timeout: float,
    send_query_fn: Optional[Callable[[], None]] = None,
    result_metadata: Optional[dict] = None,
) -> Iterator[str]:
    """Subscribe and yield tokens in sequence-number order.

    백엔드는 각 토큰에 sequenceNumber를 부여하지만 WebSocket(SQS → AppSync) 경유 시
    순서가 보장되지 않는다. 프론트엔드와 동일한 방식으로 sequenceNumber 기반 버퍼링을
    적용하여 올바른 순서로 yield한다.

    final_response가 일부 토큰보다 먼저 도착할 수 있으므로(WebSocket 구독은
    final_response 수신 시 종료됨), 미도착 토큰은 final_response.content에서
    보충하여 응답이 잘리지 않도록 한다.

    send_query_fn이 지정되면 구독 활성화(start_ack) 후에 호출하여
    토큰이 구독 전에 발행되는 경쟁 조건을 방지한다.
    """
    # 도착한 토큰을 버퍼에 저장 (sequenceNumber → value)
    buffer: dict[int, str] = {}
    # 다음으로 yield해야 할 sequenceNumber (첫 토큰 도착 시 결정)
    # 백엔드 Lambda의 sequence_number가 글로벌 변수이므로
    # 컨테이너 재사용 시 1이 아닌 임의의 값부터 시작할 수 있다.
    next_seq: int | None = None
    done = False
    error_msg = None
    # final_response의 content (완전한 응답 텍스트)
    final_content = None
    # final_response의 전체 데이터 (metadata 포함)
    final_data: dict = {}
    # 지금까지 순차적으로 yield된 텍스트 (final_content 대비 잔여 계산용)
    yielded_so_far = ""
    # 구독 활성화 이벤트 (send_query_fn 동기화용)
    subscribed = threading.Event()

    async def _run():
        nonlocal done, error_msg, final_content, final_data
        async for msg in ws.subscribe(
            session_id,
            timeout=timeout,
            on_subscribed=lambda: subscribed.set(),
        ):
            action = msg.get("action", "")
            if action == "llm_new_token":
                token_data = msg.get("data", {}).get("token", {})
                seq = token_data.get("sequenceNumber")
                value = token_data.get("value", "")
                if seq is not None and value:
                    buffer[seq] = value
                elif value:
                    # sequenceNumber가 없는 경우 도착 순서대로 처리
                    fallback_seq = max(buffer.keys(), default=0) + 1
                    buffer[fallback_seq] = value
            elif action == "final_response":
                final_data = msg.get("data", {})
                content = final_data.get("content")
                if content:
                    final_content = content
                done = True
            elif action == "error":
                error_msg = msg.get("data", {}).get("content", "Unknown error")
                done = True

    thread = threading.Thread(target=lambda: asyncio.run(_run()), daemon=True)
    thread.start()

    # 구독 활성화 대기 후 쿼리 전송 (경쟁 조건 방지)
    if send_query_fn:
        if not subscribed.wait(timeout=15):
            raise CaesarError("WebSocket 구독 타임아웃 (15초)")
        send_query_fn()

    def _flush_remaining():
        """스트리밍 완료 후 미출력 잔여 텍스트를 yield하는 헬퍼.

        final_content가 있으면: yielded_so_far 끝부분과 final_content 시작부분의
        겹침(overlap)을 찾아서 나머지를 yield한다.
        백엔드 상태 메시지(예: "💬 모델을 호출하고 있습니다...")가 토큰 스트림에
        포함되지만 final_content에는 포함되지 않으므로, 단순 길이 비교 대신
        overlap 기반으로 잔여 부분을 계산한다.
        """
        nonlocal yielded_so_far

        # 버퍼에서 연속 가능한 토큰을 먼저 flush
        nonlocal next_seq
        while next_seq is not None and next_seq in buffer:
            token = buffer.pop(next_seq)
            yielded_so_far += token
            yield token
            next_seq += 1

        if final_content:
            # yielded_so_far 끝부분과 final_content 시작부분의 최대 겹침 길이 찾기
            overlap = 0
            max_check = min(len(yielded_so_far), len(final_content))
            for length in range(max_check, 0, -1):
                if yielded_so_far.endswith(final_content[:length]):
                    overlap = length
                    break
            remaining = final_content[overlap:]
            if remaining:
                yield remaining
        else:
            # final_content가 없으면 버퍼의 남은 토큰을 순서대로 yield (폴백)
            for seq in sorted(buffer.keys()):
                yield buffer[seq]
            buffer.clear()

        if error_msg:
            raise CaesarError(f"Chat error: {error_msg}")

    while True:
        # 첫 토큰 도착 시 시작 시퀀스 번호 결정
        if next_seq is None and buffer:
            next_seq = min(buffer.keys())

        # 연속된 시퀀스의 토큰을 순서대로 yield
        yielded = False
        while next_seq is not None and next_seq in buffer:
            token = buffer.pop(next_seq)
            yield token
            yielded_so_far += token
            next_seq += 1
            yielded = True

        if done:
            yield from _flush_remaining()
            # 스트리밍 완료 후 메타데이터 저장
            if result_metadata is not None:
                result_metadata["value"] = final_data.get("metadata")
            break

        if not yielded:
            thread.join(timeout=0.05)
            if not thread.is_alive():
                yield from _flush_remaining()
                if result_metadata is not None:
                    result_metadata["value"] = final_data.get("metadata")
                break
