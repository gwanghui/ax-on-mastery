"""AppSync WebSocket subscription client for real-time message streaming."""

import asyncio
import base64
import json
import logging
import ssl
import uuid
from typing import AsyncIterator, Callable, Optional, Union

import certifi
import websockets

from pycaesar.exceptions import WebSocketError

logger = logging.getLogger(__name__)

# AppSync WebSocket sub-protocol
GRAPHQL_WS = "graphql-ws"

SUBSCRIPTION_QUERY = """
subscription ReceiveMessages($sessionId: String) {
    receiveMessages(sessionId: $sessionId) {
        data
        sessionId
        userId
    }
}
"""


class AppSyncWebSocket:
    """Manages an AppSync WebSocket subscription for receiving chat responses."""

    def __init__(
        self,
        realtime_endpoint: str,
        api_host: str,
        auth_provider,
    ):
        self.realtime_endpoint = realtime_endpoint
        self.api_host = api_host
        self._auth = auth_provider
        self._ws = None

    async def subscribe(
        self,
        session_id: str,
        timeout: float = 120,
        on_subscribed: Optional[Callable[[], None]] = None,
    ) -> AsyncIterator[dict]:
        """Subscribe to messages for a session and yield parsed message dicts.

        Each yielded dict has structure:
        - For streaming tokens: {"action": "llm_new_token", "data": {"sessionId": ..., "token": {"value": ...}}}
        - For final response: {"action": "final_response", "data": {...}}
        - For errors: {"action": "error", "data": {"content": ...}}

        The iterator completes when a final_response or error is received.

        Args:
            session_id: 구독할 세션 ID
            timeout: 메시지 수신 타임아웃 (초)
            on_subscribed: 구독 활성화(start_ack) 후 호출되는 콜백.
                query 전송을 구독 이후로 지연시켜 토큰 유실을 방지하는 데 사용.
        """
        subscription_id = str(uuid.uuid4())

        try:
            ssl_context = ssl.create_default_context(cafile=certifi.where())

            # AppSync realtime requires auth as base64-encoded JSON in URL query params
            header_json = json.dumps({
                "Authorization": self._auth.id_token,
                "host": self.api_host,
            })
            header_b64 = base64.b64encode(header_json.encode()).decode()
            payload_b64 = base64.b64encode(b"{}").decode()
            ws_url = f"{self.realtime_endpoint}?header={header_b64}&payload={payload_b64}"

            async with websockets.connect(
                ws_url,
                subprotocols=[GRAPHQL_WS],
                close_timeout=5,
                ssl=ssl_context,
            ) as ws:
                # Step 1: connection_init
                await ws.send(json.dumps({"type": "connection_init"}))
                while True:
                    init_response = await asyncio.wait_for(ws.recv(), timeout=10)
                    init_msg = json.loads(init_response)
                    logger.debug("connection_init response: %s", init_msg)
                    if init_msg.get("type") == "ka":
                        continue
                    if init_msg.get("type") == "connection_ack":
                        break
                    raise WebSocketError(
                        f"Expected connection_ack, got: {init_msg.get('type')}"
                    )

                # Step 2: start subscription
                subscribe_payload = {
                    "id": subscription_id,
                    "type": "start",
                    "payload": {
                        "data": json.dumps({
                            "query": SUBSCRIPTION_QUERY,
                            "variables": {"sessionId": session_id},
                        }),
                        "extensions": {
                            "authorization": {
                                "Authorization": self._auth.id_token,
                                "host": self.api_host,
                            }
                        },
                    },
                }
                await ws.send(json.dumps(subscribe_payload))

                # Wait for start_ack (skip keep-alive messages)
                while True:
                    ack_response = await asyncio.wait_for(ws.recv(), timeout=10)
                    ack_msg = json.loads(ack_response)
                    logger.debug("waiting for start_ack, got: %s", ack_msg)
                    if ack_msg.get("type") == "ka":
                        continue
                    if ack_msg.get("type") == "start_ack":
                        break
                    raise WebSocketError(
                        f"Expected start_ack, got: {ack_msg}"
                    )

                # 구독 활성화 콜백: query 전송을 이 시점 이후로 지연시켜
                # 토큰이 구독 전에 발행되는 경쟁 조건을 방지
                if on_subscribed:
                    on_subscribed()

                # Step 3: receive messages until final_response or error
                while True:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=timeout)
                    except asyncio.TimeoutError:
                        raise WebSocketError(
                            f"No message received within {timeout}s timeout"
                        )

                    msg = json.loads(raw)
                    msg_type = msg.get("type")

                    if msg_type == "ka":
                        # Keep-alive, ignore
                        continue

                    if msg_type == "data":
                        payload = msg.get("payload", {})
                        data = payload.get("data", {})
                        receive_messages = data.get("receiveMessages", {})
                        raw_data = receive_messages.get("data", "{}")

                        # data field is a JSON string
                        try:
                            parsed = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
                        except (json.JSONDecodeError, TypeError):
                            parsed = {"action": "unknown", "data": raw_data}

                        yield parsed

                        action = parsed.get("action", "")
                        if action in ("final_response", "error"):
                            return

                    elif msg_type == "error":
                        raise WebSocketError(f"Subscription error: {msg}")

                    elif msg_type == "complete":
                        return

        except websockets.ConnectionClosed as e:
            raise WebSocketError(f"WebSocket connection closed: {e}")


def run_subscription_sync(
    realtime_endpoint: str,
    api_host: str,
    auth_provider,
    session_id: str,
    on_message: Callable[[dict], None],
    timeout: float = 120,
) -> None:
    """Synchronous wrapper to subscribe and process messages via callback."""
    ws_client = AppSyncWebSocket(realtime_endpoint, api_host, auth_provider)

    async def _run():
        async for message in ws_client.subscribe(session_id, timeout=timeout):
            on_message(message)

    asyncio.run(_run())


def collect_response_sync(
    realtime_endpoint: str,
    api_host: str,
    auth_provider,
    session_id: str,
    timeout: float = 120,
) -> dict:
    """Subscribe and collect the full final response synchronously.

    Returns the final_response message dict.
    """
    ws_client = AppSyncWebSocket(realtime_endpoint, api_host, auth_provider)
    result = {}

    async def _run():
        nonlocal result
        async for message in ws_client.subscribe(session_id, timeout=timeout):
            action = message.get("action", "")
            if action == "final_response":
                result = message
            elif action == "error":
                result = message

    asyncio.run(_run())
    return result
