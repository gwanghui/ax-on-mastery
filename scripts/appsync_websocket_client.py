import asyncio
import websockets
import json
import uuid
import os

# 현재 동작하지 않음
# appsync-connect-websocket.sh 및 appsync-send-query.sh 스크립트 참조

async def connect_appsync():
    uri = "wss://hlvwmpd4n5gpzftvr3irzu7oz4.appsync-realtime-api.ap-northeast-2.amazonaws.com/graphql"
    
    # 아래에서 Authorization 토큰을 환경변수에서 얻어오기
    
    # 연결 초기화
    connection_init = {
        "type": "connection_init",
        "payload": {
            "Authorization": os.getenv("APPSYNC_AUTH_TOKEN"),
        }
    }
    
    # 구독 시작
    subscription_start = {
        "id": str(uuid.uuid4()),
        "type": "start",
        "payload": {
            "query": """
                subscription ReceiveMessages($sessionId: String!) {
                    receiveMessages(sessionId: $sessionId) {
                        data
                    }
                }
            """,
            "variables": {
                "sessionId": "session-1234"
            }
        }
    }
    
    async with websockets.connect(uri, subprotocols=["graphql-ws"]) as websocket:
        # 연결 초기화 전송
        await websocket.send(json.dumps(connection_init))
        
        # 응답 대기
        response = await websocket.recv()
        print(f"Connection response: {response}")
        
        # 구독 시작
        await websocket.send(json.dumps(subscription_start))
        
        # 메시지 수신 대기
        while True:
            message = await websocket.recv()
            print(f"Received: {message}")

# 실행
asyncio.run(connect_appsync())