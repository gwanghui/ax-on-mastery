import os
import re
import json
import uuid
import threading
import time
from datetime import datetime

from aws_lambda_powertools import Logger, Tracer
from botocore.exceptions import ClientError, BotoCoreError
from genai_core.langchain import DynamoDBChatMessageHistory
import genai_core.clients
from genai_core.utils.websocket import send_to_client
from genai_core.types import ChatbotAction

logger = Logger()
tracer = Tracer()

# ===== PERFORMANCE OPTIMIZATION: Pre-initialize clients at module load time =====
# This ensures Provisioned Concurrency pre-warms these heavy resources during init phase,
# not at first request time, significantly reducing cold start latency.

# Pre-cache environment variables (avoid repeated os.environ lookups)
SESSIONS_TABLE_NAME = os.environ.get("SESSIONS_TABLE_NAME", "")
SUPERVISOR_RUNTIME_ARN = os.environ.get("SUPERVISOR_RUNTIME_ARN", "")

# Pre-initialize bedrock-agentcore client at module load time
# genai_core.clients.get_agentcore_client() has internal caching,
# but we trigger it here to ensure it happens during Lambda init phase
_bedrock_agentcore_client = None

def _init_bedrock_client():
    """Initialize bedrock-agentcore client during module load (init phase)"""
    global _bedrock_agentcore_client
    try:
        logger.info("Pre-initializing bedrock-agentcore client during Lambda init phase...")
        _bedrock_agentcore_client = genai_core.clients.get_agentcore_client()
        logger.info(f"Bedrock-agentcore client pre-initialized: {_bedrock_agentcore_client}")
    except Exception as e:
        logger.warning(f"Failed to pre-initialize bedrock-agentcore client: {e}")
        _bedrock_agentcore_client = None

# Trigger initialization during module load
_init_bedrock_client()

def get_bedrock_agentcore_client():
    """Get pre-initialized bedrock-agentcore client with fallback"""
    global _bedrock_agentcore_client
    if _bedrock_agentcore_client is None:
        logger.warning("Bedrock client not pre-initialized, initializing now (fallback)")
        _bedrock_agentcore_client = genai_core.clients.get_agentcore_client()
    return _bedrock_agentcore_client

# ===== END PERFORMANCE OPTIMIZATION =====

HEARTBEAT_INTERVAL_SECONDS = 15
HEARTBEAT_MESSAGES = [
    "Agents are working on your request...",
    "Still processing, coordinating between agents...",
    "Gathering information from multiple agents...",
    "Agents are collaborating to build a response...",
    "Almost there, finalizing the response...",
]


class StreamingHeartbeat:
    """Sends periodic heartbeat messages to the client during long-running agent operations."""

    def __init__(self, user_id, session_id, interval=HEARTBEAT_INTERVAL_SECONDS):
        self._user_id = user_id
        self._session_id = session_id
        self._interval = interval
        self._stop_event = threading.Event()
        self._thread = None
        self._beat_count = 0

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _run(self):
        while not self._stop_event.wait(self._interval):
            msg = HEARTBEAT_MESSAGES[
                self._beat_count % len(HEARTBEAT_MESSAGES)
            ]
            self._beat_count += 1
            try:
                send_to_client(
                    {
                        "type": "text",
                        "action": ChatbotAction.THINKING_STEP.value,
                        "timestamp": str(int(round(datetime.now().timestamp()))),
                        "userId": self._user_id,
                        "data": {
                            "sessionId": self._session_id,
                            "content": msg,
                            "step": "heartbeat",
                        },
                    }
                )
            except Exception as e:
                logger.warning(f"Heartbeat send failed: {e}")

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.stop()


@tracer.capture_method
def validate_agent_id(agent_id: str) -> bool:
    """Validate agent ID format to prevent injection attacks"""
    if not agent_id or not isinstance(agent_id, str):
        return False

    # Only accept full ARN format
    arn_pattern = (
        r"^arn:aws:bedrock-agentcore:[a-z0-9-]+:\d{12}:runtime/[a-zA-Z0-9_-]+$"
    )
    return bool(re.match(arn_pattern, agent_id))


@tracer.capture_method
def get_conversation_history(session_id, user_id, max_messages=20):
    """Get conversation history from DynamoDB with message limit"""
    try:
        logger.info(f"Loading conversation history for session {session_id}")
        chat_history = DynamoDBChatMessageHistory(
            table_name=SESSIONS_TABLE_NAME,
            session_id=session_id,
            user_id=user_id,
        )

        # Get all messages and limit them
        messages = chat_history.messages
        if len(messages) > max_messages:
            # Keep the most recent messages
            recent_messages = messages[-max_messages:]
            logger.info(
                f"Found {len(messages)} total messages, "
                f"using {len(recent_messages)} recent messages"
            )
            messages = recent_messages
        else:
            logger.info(f"Found {len(messages)} messages (within limit)")

        # Convert langchain messages to JSON-serializable format
        history = []
        for msg in messages:
            if hasattr(msg, "type") and hasattr(msg, "content"):
                role = "user" if msg.type == "human" else "assistant"
                history.append({"role": role, "content": msg.content})

        logger.info(f"Converted {len(history)} messages for AgentCore")
        return history

    except Exception as e:
        logger.error(f"Error loading conversation history: {str(e)}")
        return []


@tracer.capture_method
def save_session_history(session_id, user_id, prompt, response_content):
    """Save conversation to session history with error recovery"""
    chat_history = None
    try:
        logger.info(f"Saving session history for session {session_id}")
        chat_history = DynamoDBChatMessageHistory(
            table_name=SESSIONS_TABLE_NAME,
            session_id=session_id,
            user_id=user_id,
        )

        # Add user message with metadata
        user_metadata = {
            "provider": "bedrock-agents",
            "sessionId": session_id,
        }
        chat_history.add_user_message(prompt)
        chat_history.add_metadata(user_metadata)

        # Add AI message with metadata
        ai_metadata = {
            "provider": "bedrock-agents",
            "sessionId": session_id,
        }
        chat_history.add_ai_message(response_content)
        chat_history.add_metadata(ai_metadata)

        logger.info("Session history saved successfully")
        return True

    except Exception as e:
        logger.error(f"Error saving session history: {str(e)}")

        # Attempt error recovery
        try:
            if chat_history:
                # Try to save at least the response
                chat_history.add_ai_message(f"Error occurred: {str(e)}")
                chat_history.add_metadata(
                    {
                        "provider": "bedrock-agents",
                        "sessionId": session_id,
                        "error_recovery": True,
                    }
                )
                logger.info("Saved error message to session history")
        except Exception as recovery_error:
            logger.error(f"Error recovery failed: {str(recovery_error)}")

        return False


def create_response_metadata(agent_id, session_id, response=None):
    """Create metadata for agent responses"""
    metadata = {
        "agentRuntimeArn": agent_id,
        "sessionId": session_id,
    }

    if response:
        if "runtimeSessionId" in response:
            metadata["runtimeSessionId"] = response["runtimeSessionId"]
        if "traceId" in response:
            metadata["traceId"] = response["traceId"]
        if "metrics" in response:
            metadata["metrics"] = response["metrics"]

    return metadata


def handle_heartbeat(record):
    """Handle heartbeat requests - no tracing to avoid excessive trace volume"""
    user_id = record["userId"]
    session_id = record["data"]["sessionId"]

    send_to_client(
        {
            "type": "text",
            "action": ChatbotAction.HEARTBEAT.value,
            "timestamp": str(int(round(datetime.now().timestamp()))),
            "userId": user_id,
            "data": {
                "sessionId": session_id,
            },
        }
    )


@tracer.capture_method
def handle_run(record, context):
    """Main handler function for processing agent requests

    Supports both single-agent and multi-agent modes:
    - Single agent: data["agentRuntimeArn"] contains one ARN
    - Multi-agent: data["agentRuntimeArns"] contains array of ARNs (routes to supervisor)
    """
    user_id = record["userId"]
    user_groups = record["userGroups"]
    data = record["data"]

    prompt = data["text"]
    session_id = data.get("sessionId")

    if not session_id:
        session_id = str(uuid.uuid4())

    # 성능 최적화: 즉각적인 피드백 (1-2ms 내)
    # 사용자에게 요청이 접수되었음을 즉시 알림 (agent 파싱 전)
    send_to_client(
        {
            "type": "text",
            "action": ChatbotAction.THINKING_STEP.value,
            "timestamp": str(int(round(datetime.now().timestamp()))),
            "userId": user_id,
            "data": {
                "sessionId": session_id,
                "content": "요청을 처리하고 있습니다...",
                "step": "received",
            },
        }
    )

    # Support both single and multi-agent modes
    # Single: data["agentRuntimeArn"] (backward compatible)
    # Multi: data["agentRuntimeArns"] (new array format)
    agent_arns = data.get("agentRuntimeArns", [])
    if not agent_arns:
        # Backward compatibility: single agent mode
        agent_id = data.get("agentRuntimeArn")
        if agent_id:
            agent_arns = [agent_id]
    
    # Determine mode
    if len(agent_arns) == 1:
        logger.info(f"Single-agent mode: {agent_arns[0]} for user {user_id}")
        agent_id = agent_arns[0]
    else:
        logger.info(f"Multi-agent mode: {len(agent_arns)} agents for user {user_id}")
        # Use team's supervisor ARN if provided, otherwise fall back to playground supervisor
        supervisor_arn = data.get("supervisorRuntimeArn") or SUPERVISOR_RUNTIME_ARN
        if not supervisor_arn:
            error_msg = "Multi-agent mode requested but no supervisor ARN available"
            logger.error(error_msg)
            raise ValueError(error_msg)
        agent_id = supervisor_arn
        logger.info(f"Routing to supervisor: {supervisor_arn}")

    try:
        # Validate agent ID (fast, regex only)
        if not validate_agent_id(agent_id):
            error_msg = f"Invalid agent ID format: {agent_id}"
            logger.error(error_msg)
            raise ValueError("Invalid agent ID format")

        logger.info(f"Using agent runtime ARN: {agent_id}")

        # 두 번째 피드백: Agent 초기화 중
        send_to_client(
            {
                "type": "text",
                "action": ChatbotAction.THINKING_STEP.value,
                "timestamp": str(int(round(datetime.now().timestamp()))),
                "userId": user_id,
                "data": {
                    "sessionId": session_id,
                    "content": "Agent를 초기화하고 있습니다...",
                    "step": "initialization",
                },
            }
        )

        # Load conversation history (slow, DynamoDB query)
        # Moved AFTER initial message to improve perceived latency
        conversation_history = get_conversation_history(session_id, user_id)
        logger.info(f"Loaded {len(conversation_history)} messages from history")

        # 세 번째 피드백: 컨텍스트 로딩 완료
        if len(conversation_history) > 0:
            send_to_client(
                {
                    "type": "text",
                    "action": ChatbotAction.THINKING_STEP.value,
                    "timestamp": str(int(round(datetime.now().timestamp()))),
                    "userId": user_id,
                    "data": {
                        "sessionId": session_id,
                        "content": f"대화 히스토리 {len(conversation_history)}개를 로드했습니다.",
                        "step": "context_loaded",
                    },
                }
            )

        # Build AWS Best Practice payload format: {"prompt": "user text"}
        # Include conversation history and metadata as optional fields
        agentcore_payload = {
            "prompt": prompt,
            "conversation_history": conversation_history,
            "session_id": session_id,
            "user_id": user_id,
        }
        
        # Add optional model information if provided
        model_name = data.get("modelName")
        provider = data.get("provider")
        if model_name and provider:
            # Construct modelId from provider and modelName
            # Format: provider.modelName (e.g., "anthropic.claude-3-sonnet")
            model_id = f"{provider}.{model_name}"
            agentcore_payload["modelId"] = model_id
            agentcore_payload["modelName"] = model_name
            agentcore_payload["provider"] = provider
            logger.info(f"Adding optional modelId to payload: {model_id}")
        
        # Add any additional metadata from the original request
        if "workspaceId" in data:
            agentcore_payload["workspaceId"] = data["workspaceId"]
        if "applicationId" in data:
            agentcore_payload["applicationId"] = data["applicationId"]
        if "applicationName" in data:
            agentcore_payload["applicationName"] = data["applicationName"]
        
        # Pass agentRuntimeArns for multi-agent tool filtering
        if agent_arns and len(agent_arns) > 1:
            agentcore_payload["agentRuntimeArns"] = agent_arns
            logger.info(f"Adding agentRuntimeArns to payload for multi-agent mode: {agent_arns}")
        
        # Pass specialistModelId for per-team specialist model override
        if "specialistModelId" in data:
            agentcore_payload["specialistModelId"] = data["specialistModelId"]
            logger.info(f"Adding specialistModelId to payload: {data['specialistModelId']}")
        
        payload = json.dumps(agentcore_payload, ensure_ascii=False)

        # Use pre-initialized client (already loaded during Lambda init phase)
        bedrock_agentcore = get_bedrock_agentcore_client()
        logger.info(f"Invoking bedrock-agentcore invoke_agent_runtime using client: {bedrock_agentcore}")
        logger.info(f"> Agent ID (ARN): {agent_id}")
        logger.info(f"> Session ID: {session_id}")
        logger.info(f"> Payload: {payload}")

        # 네 번째 피드백: Agent 호출 직전
        agent_type = "Multi-agent" if len(agent_arns) > 1 else "Agent"
        send_to_client(
            {
                "type": "text",
                "action": ChatbotAction.THINKING_STEP.value,
                "timestamp": str(int(round(datetime.now().timestamp()))),
                "userId": user_id,
                "data": {
                    "sessionId": session_id,
                    "content": f"{agent_type} Runtime을 호출하고 있습니다...",
                    "step": "invoking_agent",
                },
            }
        )

        # Retry on RuntimeClientError (cold start initialization timeout)
        max_retries = 3
        response = None
        for attempt in range(max_retries):
            try:
                response = bedrock_agentcore.invoke_agent_runtime(
                    agentRuntimeArn=agent_id,
                    runtimeSessionId=session_id,
                    payload=payload,
                )
                break
            except ClientError as retry_err:
                err_msg = str(retry_err)
                if "RuntimeClientError" in err_msg and "initialization time" in err_msg and attempt < max_retries - 1:
                    wait_secs = 10 * (attempt + 1)
                    logger.warning(f"Runtime cold start timeout (attempt {attempt+1}/{max_retries}), retrying in {wait_secs}s...")
                    send_to_client({
                        "type": "text",
                        "action": ChatbotAction.THINKING_STEP.value,
                        "timestamp": str(int(round(datetime.now().timestamp()))),
                        "userId": user_id,
                        "data": {"sessionId": session_id, "content": f"Agent initializing... (retry {attempt+2}/{max_retries})", "step": "cold_start_retry"},
                    })
                    time.sleep(wait_secs)
                else:
                    raise

        logger.info("Agent runtime invoked successfully with response: ")
        logger.info(response)

        # Handle streaming or standard response
        if "text/event-stream" in response.get("contentType", ""):
            # Handle streaming response with heartbeat for long-running multi-agent operations
            is_multi_agent = len(agent_arns) > 1
            sequence_number = 0
            accumulated_content = ""
            first_content_received = False

            def _send_content_token(text):
                """Send a content token to the client and accumulate it."""
                nonlocal sequence_number, accumulated_content, first_content_received
                if not text:
                    return
                sequence_number += 1
                accumulated_content += text
                if not first_content_received:
                    first_content_received = True
                    send_to_client(
                        {
                            "type": "text",
                            "action": ChatbotAction.THINKING_STEP.value,
                            "timestamp": str(int(round(datetime.now().timestamp()))),
                            "userId": user_id,
                            "data": {
                                "sessionId": session_id,
                                "content": "Generating response...",
                                "step": "responding",
                            },
                        }
                    )
                send_to_client(
                    {
                        "type": "text",
                        "action": ChatbotAction.LLM_NEW_TOKEN.value,
                        "timestamp": str(int(round(datetime.now().timestamp()))),
                        "userId": user_id,
                        "data": {
                            "sessionId": session_id,
                            "token": {
                                "runId": session_id,
                                "sequenceNumber": sequence_number,
                                "value": text,
                            },
                        },
                    }
                )

            def _insert_newline_separator():
                """Insert a newline separator between tool call phases.
                This prevents supervisor's planning text from running together
                across tool call boundaries (e.g., '수행하겠습니다.좋습니다.' → separate lines).
                """
                if accumulated_content and not accumulated_content.endswith("\n"):
                    _send_content_token("\n")

            logger.info("=== STREAMING RESPONSE DEBUG START ===")
            heartbeat = StreamingHeartbeat(user_id, session_id) if is_multi_agent else None
            if heartbeat:
                heartbeat.start()
                logger.info(f"Heartbeat started (interval={HEARTBEAT_INTERVAL_SECONDS}s)")
            try:
                for line in response["response"].iter_lines(chunk_size=10):
                    if line:
                        line = line.decode("utf-8")

                        if line.startswith("data: "):
                            line = line[6:]

                        try:
                            # Parse the outer JSON string
                            outer_data = json.loads(line)

                            # Parse the inner data string
                            if isinstance(outer_data, str) and outer_data.startswith(
                                "data: "
                            ):
                                inner_data = outer_data[6:].strip()
                                chunk_data = json.loads(inner_data)
                            else:
                                chunk_data = (
                                    outer_data
                                    if isinstance(outer_data, dict)
                                    else json.loads(outer_data)
                                )

                            # Handle Bedrock-style streaming events (from Strands agents)
                            if "event" in chunk_data:
                                event = chunk_data["event"]

                                # Handle contentBlockDelta - streaming text chunks
                                if "contentBlockDelta" in event:
                                    delta = event["contentBlockDelta"].get("delta", {})
                                    chunk_content = delta.get("text", "")

                                    if chunk_content:
                                        _send_content_token(chunk_content)

                                # Handle messageStart - beginning of response
                                elif "messageStart" in event:
                                    logger.info("Message start received")

                                # Handle messageStop - end of response
                                elif "messageStop" in event:
                                    logger.info(f"Message stop received: {event['messageStop']}")

                                # Handle metadata - usage and metrics
                                elif "metadata" in event:
                                    logger.info(f"Metadata received: {event['metadata']}")

                            # Handle final message with complete content
                            elif "message" in chunk_data:
                                message = chunk_data["message"]
                                content_items = message.get("content", [])
                                for item in content_items:
                                    if "text" in item:
                                        final_text = item["text"]
                                        # Only use final message if we haven't accumulated content
                                        if not accumulated_content:
                                            accumulated_content = final_text
                                            logger.info(f"Using final message content: {final_text[:100]}...")

                            # Handle legacy format: {"type": "thinking"}
                            elif chunk_data.get("type") == "thinking":
                                thinking_content = chunk_data.get("content") or chunk_data.get("data")
                                if thinking_content:
                                    send_to_client(
                                        {
                                            "type": "text",
                                            "action": ChatbotAction.THINKING_STEP.value,
                                            "timestamp": str(
                                                int(round(datetime.now().timestamp()))
                                            ),
                                            "userId": user_id,
                                            "data": {
                                                "sessionId": session_id,
                                                "content": thinking_content,
                                                "step": "thinking",
                                            },
                                        }
                                    )

                            # Handle legacy format: {"type": "content", "data": "text"}
                            elif chunk_data.get("type") == "content":
                                chunk_content = chunk_data.get("data") or chunk_data.get("content")

                                if chunk_content:
                                    _send_content_token(chunk_content)

                            # Handle legacy format: {"type": "result", "data": "text"}
                            elif chunk_data.get("type") == "result":
                                result_content = chunk_data.get("data")
                                if result_content:
                                    if not accumulated_content or len(result_content) > len(accumulated_content):
                                        logger.info(f"Using result content (length: {len(result_content)} vs accumulated: {len(accumulated_content)})")
                                        accumulated_content = result_content
                                    else:
                                        logger.info(f"Keeping accumulated content (length: {len(accumulated_content)} vs result: {len(result_content)})")

                            # Handle tool use events from supervisor agent
                            elif chunk_data.get("type") == "tool_use":
                                # Insert newline at tool call boundaries to prevent
                                # planning text from running together across phases
                                _insert_newline_separator()
                                tool_data = chunk_data.get("data", {})
                                tool_name = tool_data.get("tool", "unknown")
                                tool_status = tool_data.get("status", "start")
                                result_status = tool_data.get("result_status", "")
                                logger.info(f"Tool use event: {tool_name} ({tool_status})")
                                send_to_client(
                                    {
                                        "type": "text",
                                        "action": ChatbotAction.AGENT_TOOL_USE.value,
                                        "timestamp": str(
                                            int(round(datetime.now().timestamp()))
                                        ),
                                        "userId": user_id,
                                        "data": {
                                            "sessionId": session_id,
                                            "tool": tool_name,
                                            "status": tool_status,
                                            "resultStatus": result_status,
                                        },
                                    }
                                )
                                if tool_status == "start":
                                    send_to_client(
                                        {
                                            "type": "text",
                                            "action": ChatbotAction.THINKING_STEP.value,
                                            "timestamp": str(
                                                int(round(datetime.now().timestamp()))
                                            ),
                                            "userId": user_id,
                                            "data": {
                                                "sessionId": session_id,
                                                "content": f"🔧 {tool_name} 호출 중...",
                                                "step": "tool_call",
                                            },
                                        }
                                    )

                        except Exception as e:
                            logger.error(f"Unexpected error parsing line: {e}, line was: {line}")
                            continue
            finally:
                if heartbeat:
                    heartbeat.stop()
                    logger.info("Heartbeat stopped")

            # Send final response with accumulated content
            logger.info("=== STREAMING RESPONSE DEBUG END ===")
            logger.info(f"Total accumulated_content length: {len(accumulated_content)}")
            logger.info(f"Accumulated content preview: {accumulated_content[:200] if accumulated_content else 'EMPTY'}")
            logger.info("Sending final response to end streaming")

            # Send done thinking step if we had thinking steps
            if accumulated_content:
                send_to_client(
                    {
                        "type": "text",
                        "action": ChatbotAction.THINKING_STEP.value,
                        "timestamp": str(int(round(datetime.now().timestamp()))),
                        "userId": user_id,
                        "data": {
                            "sessionId": session_id,
                            "content": "Done",
                            "step": "completion",
                        },
                    }
                )

            send_to_client(
                {
                    "type": "text",
                    "action": ChatbotAction.FINAL_RESPONSE.value,
                    "timestamp": str(int(round(datetime.now().timestamp()))),
                    "userId": user_id,
                    "userGroups": user_groups,
                    "direction": "OUT",
                    "data": {
                        "sessionId": session_id,
                        "type": "text",
                        "content": accumulated_content,
                        "metadata": create_response_metadata(
                            agent_id, session_id, response
                        ),
                    },
                }
            )

            # Save session history
            save_session_history(session_id, user_id, prompt, accumulated_content)
        else:
            # Handle standard JSON response
            try:
                if "response" in response:
                    response_body = response["response"].read().decode("utf-8")
                    response_data = json.loads(response_body)

                    if (
                        "result" in response_data
                        and "content" in response_data["result"]
                    ):
                        content_items = response_data["result"]["content"]
                        content = ""
                        for item in content_items:
                            if "text" in item:
                                content += item["text"]
                    else:
                        content = response_body
                else:
                    content = str(response)
            except Exception as e:
                logger.error(f"Error parsing response: {e}")
                content = str(response)

            logger.info(f"Extracted content: {content}")

            send_to_client(
                {
                    "type": "text",
                    "action": ChatbotAction.FINAL_RESPONSE.value,
                    "timestamp": str(int(round(datetime.now().timestamp()))),
                    "userId": user_id,
                    "userGroups": user_groups,
                    "direction": "OUT",
                    "data": {
                        "sessionId": session_id,
                        "content": content,
                        "type": "text",
                        "metadata": create_response_metadata(
                            agent_id, session_id, response
                        ),
                    },
                }
            )

            # Save session history
            save_session_history(session_id, user_id, prompt, content)

        logger.info("Agent request processed successfully")

    except json.JSONDecodeError as e:
        # JSON parsing errors - must come before ValueError
        logger.error(
            f"JSON parsing error for agent {agent_id}: {str(e)}",
            extra={
                "agent_id": agent_id,
                "session_id": session_id,
                "error_type": "json_parse",
            },
        )
        send_to_client(
            {
                "type": "text",
                "action": "error",
                "direction": "OUT",
                "userId": user_id,
                "timestamp": str(int(round(datetime.now().timestamp()))),
                "data": {
                    "sessionId": session_id,
                    "content": "Unable to process response. Please try again.",
                    "type": "text",
                },
            }
        )
    except ValueError as e:
        # Input validation errors
        logger.error(
            f"Input validation error for agent {agent_id}: {str(e)}",
            extra={
                "agent_id": agent_id,
                "session_id": session_id,
                "error_type": "validation",
            },
        )
        send_to_client(
            {
                "type": "text",
                "action": "error",
                "direction": "OUT",
                "userId": user_id,
                "timestamp": str(int(round(datetime.now().timestamp()))),
                "data": {
                    "sessionId": session_id,
                    "content": "Invalid request parameters. Please check your input.",
                    "type": "text",
                },
            }
        )
    except (ClientError, BotoCoreError) as e:
        # AWS service errors - log details but send generic message
        logger.error(
            f"AWS service error invoking agent {agent_id}: {str(e)}",
            extra={
                "agent_id": agent_id,
                "session_id": session_id,
                "error_type": "aws_service",
            },
        )
        send_to_client(
            {
                "type": "text",
                "action": "error",
                "direction": "OUT",
                "userId": user_id,
                "timestamp": str(int(round(datetime.now().timestamp()))),
                "data": {
                    "sessionId": session_id,
                    "content": "Service temporarily unavailable. Please try again.",
                    "type": "text",
                },
            }
        )
    except Exception as e:
        # Catch-all for unexpected errors - log details but send generic message
        logger.error(
            f"Unexpected error invoking agent {agent_id}: {type(e).__name__}",
            extra={
                "agent_id": agent_id,
                "session_id": session_id,
                "error_type": "unexpected",
            },
            exc_info=True,
        )
        send_to_client(
            {
                "type": "text",
                "action": "error",
                "direction": "OUT",
                "userId": user_id,
                "timestamp": str(int(round(datetime.now().timestamp()))),
                "data": {
                    "sessionId": session_id,
                    "content": "An unexpected error occurred. Please try again.",
                    "type": "text",
                },
            }
        )
