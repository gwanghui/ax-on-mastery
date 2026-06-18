import os
import json
import uuid
from datetime import datetime
from genai_core.registry import registry
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities import parameters
from aws_lambda_powertools.utilities.batch import BatchProcessor, EventType
from aws_lambda_powertools.utilities.batch.exceptions import BatchProcessingError
from aws_lambda_powertools.utilities.data_classes.sqs_event import SQSRecord
from aws_lambda_powertools.utilities.typing import LambdaContext

import adapters  # noqa: F401 Needed to register the adapters
from genai_core.utils.websocket import send_to_client
from genai_core.types import ChatbotAction
from genai_core.workspaces import get_workspace

processor = BatchProcessor(event_type=EventType.SQS)
tracer = Tracer()
logger = Logger(__name__)

AWS_REGION = os.environ["AWS_REGION"]
API_KEYS_SECRETS_ARN = os.environ["API_KEYS_SECRETS_ARN"]

sequence_number = 0


def on_llm_new_token(
        user_id, session_id, self, token, run_id, chunk, parent_run_id, *args, **kwargs
):
    if self.disable_streaming:
        logger.debug("Streaming is disabled, ignoring token")
        return
    if isinstance(token, list):
        # When using the newer Chat objects from Langchain.
        # Token is not a string
        text = ""
        for t in token:
            if "text" in t:
                text = text + t.get("text")
    else:
        text = token
    if text is None or len(text) == 0:
        return
    global sequence_number
    sequence_number += 1
    run_id = str(run_id)

    send_to_client(
        {
            "type": "text",
            "action": ChatbotAction.LLM_NEW_TOKEN.value,
            "userId": user_id,
            "timestamp": str(int(round(datetime.now().timestamp()))),
            "data": {
                "sessionId": session_id,
                "token": {
                    "runId": run_id,
                    "sequenceNumber": sequence_number,
                    "value": text,
                },
            },
        }
    )


def handle_heartbeat(record):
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


def handle_run(record):
    # (2025-09-10) KSH: For troubleshooting
    # 🚨 TODO: Remove this log after verification
    # logger.info(f"handle_run record: {record}")
    user_id = record["userId"]
    user_groups = record["userGroups"]
    data = record["data"]
    provider = data["provider"]
    model_id = data["modelName"]
    mode = data["mode"]
    prompt = data["text"]
    workspace_id = data.get("workspaceId", None)
    # (2025-05-23) KSH: 의미론적 검색 사용 지정을 위한 파라미터
    use_semantic_search: bool = bool(data.get("useSemanticSearch", True))
    apply_guardrails_if_configured: bool = bool(data.get("applyGuardrailsIfConfigured", False))
    expand_context: bool = bool(data.get("expandContextIfSupported", False))
    expand_context_max_chars: int = int(data.get("expandContextMaxChars", 0)) or None
    logger.info(f"use_semantic_search: {use_semantic_search}, apply_guardrails_if_configured: {apply_guardrails_if_configured}, expand_context: {expand_context}, expand_context_max_chars: {expand_context_max_chars}")
    context_document_limit = data.get("contextDocumentLimit", 3)
    session_id = data.get("sessionId")
    images = data.get("images", [])
    documents = data.get("documents", [])
    videos = data.get("videos", [])
    system_prompts = record.get("systemPrompts", {})
    advanced_rag = False
    application_id = data.get("applicationId", None)
    application_name = data.get("applicationName", None)
    if workspace_id:
        workspace = get_workspace(workspace_id)
        if workspace:
            advanced_rag = workspace.get("advanced_rag", False)
    if not session_id:
        session_id = str(uuid.uuid4())

    if application_id:
        logger.info(f"Application ID: {application_id}")
    if application_name:
        logger.info(f"Application Name: {application_name}")

    adapter = None
    if application_id and application_name:
        try:
            adapter = registry.get_adapter(f"application.{application_name}")
        except Exception as e:
            logger.info(f"Application adapter for {application_name} not found and fallback to model adapter: {str(e)}")

    if not adapter:
        adapter = registry.get_adapter(f"{provider}.{model_id}")

    adapter.on_llm_new_token = lambda *args, **kwargs: on_llm_new_token(
        user_id, session_id, *args, **kwargs
    )

    # For gateway adapter, use full model_id including provider prefix
    # For other adapters, use model_id as-is for backward compatibility
    full_model_id = f"{provider}.{model_id}" if provider == "gateway" else model_id

    model = adapter(
        model_id=full_model_id,
        mode=mode,
        session_id=session_id,
        user_id=user_id,
        model_kwargs=data.get("modelKwargs", {}),
        apply_guardrails_if_configured=apply_guardrails_if_configured
    )

    response = model.run(
        prompt=prompt,
        workspace_id=workspace_id,
        user_groups=user_groups,
        images=images,
        documents=documents,
        videos=videos,
        system_prompts=system_prompts,
        advanced_rag=advanced_rag,
        use_semantic_search=use_semantic_search,
        context_document_limit=context_document_limit,
        expand_context=expand_context,
        expand_context_max_chars=expand_context_max_chars
    )

    logger.info(f"Model adapter response: {response}")
    send_to_client(
        {
            "type": "text",
            "action": ChatbotAction.FINAL_RESPONSE.value,
            "timestamp": str(int(round(datetime.now().timestamp()))),
            "userId": user_id,
            "userGroups": user_groups,
            "data": response,
        }
    )


@tracer.capture_method
def record_handler(record: SQSRecord):
    try:
        payload: str = record.body
        message: dict = json.loads(payload)
        detail: dict = json.loads(message["Message"])
        logger.debug(detail)
        logger.info("details", detail=detail)

        if detail["action"] == ChatbotAction.RUN.value:
            handle_run(detail)
        elif detail["action"] == ChatbotAction.HEARTBEAT.value:
            handle_heartbeat(detail)
    except Exception as e:
        logger.error(f"Error processing record: {str(e)}")
        # Send error message to client in same format as normal response
        try:
            payload: str = record.body
            message: dict = json.loads(payload)
            detail: dict = json.loads(message["Message"])
            user_id = detail.get("userId")
            user_groups = detail.get("userGroups", [])
            data = detail.get("data", {})
            session_id = data.get("sessionId", "")

            if user_id and session_id:
                # Gateway 예외의 경우 사용자 친화적인 메시지를 전달
                # 그 외의 경우 일반 에러 메시지 사용
                error_message = "⚠️ *Something went wrong*"

                # Gateway 예외 타입 확인 (예외 클래스명으로 판단)
                exception_class_name = type(e).__name__
                if "Gateway" in exception_class_name:
                    # Gateway 관련 예외는 메시지를 그대로 전달
                    error_message = f"⚠️ {str(e)}"
                    logger.info(f"Gateway error message sent to client: {error_message}")

                # Send error message with same structure as FINAL_RESPONSE
                send_to_client({
                    "type": "text",
                    "action": ChatbotAction.FINAL_RESPONSE.value,
                    "timestamp": str(int(round(datetime.now().timestamp()))),
                    "userId": user_id,
                    "userGroups": user_groups,
                    "data": {
                        "sessionId": session_id,
                        "type": "text",
                        "content": error_message,
                        "metadata": {}
                    },
                })
        except Exception as inner_e:
            logger.error(f"Failed to send error message: {str(inner_e)}")
        # Re-raise to let PowerTools know this record failed
        raise


def handle_failed_records(records):
    for triplet in records:
        status, error, record = triplet
        payload: str = record.body
        message: dict = json.loads(payload)
        detail: dict = json.loads(message["Message"])
        user_id = detail["userId"]
        data = detail.get("data", {})
        session_id = data.get("sessionId", "")

        message = "⚠️ *Something went wrong*"
        if (
                "An error occurred (ValidationException)" in error
                and "The provided image must have dimensions in set [1280x720]" in error
        ):
            # At this time only one input size is supported by the Nova reel model.
            message = "⚠️ *The provided image must have dimensions of 1280x720.*"
        elif (
                "An error occurred (ValidationException)" in error
                and "The width of the provided image must be within range [320, 4096]"
                in error
        ):
            # At this time only this size is supported by the Nova canvas model.
            message = "⚠️ *The width of the provided image must be within range 320 and 4096 pixels.*"  # noqa
        elif (
                "An error occurred (AccessDeniedException)" in error
                and "You don't have access to the model with the specified model ID"
                in error
        ):
            message = (
                "*This model is not enabled. "
                "Please try again later or contact "
                "an administrator*"
            )
        else:
            logger.error("Unable to process request", error=error)

        send_to_client(
            {
                "type": "text",
                "action": "error",
                "direction": "OUT",
                "userId": user_id,
                "timestamp": str(int(round(datetime.now().timestamp()))),
                "data": {
                    "sessionId": session_id,
                    # Log a vague message because the error can contain
                    # internal information
                    "content": message,
                    "type": "text",
                },
            }
        )


@logger.inject_lambda_context(log_event=False)
@tracer.capture_lambda_handler
def handler(event, context: LambdaContext):
    batch = event["Records"]

    api_keys = parameters.get_secret(API_KEYS_SECRETS_ARN, transform="json")
    for key in api_keys:
        os.environ[key] = api_keys[key]

    try:
        with processor(records=batch, handler=record_handler):
            processor.process()
    except BatchProcessingError as e:
        logger.error(f"Batch processing completed with some failures: {str(e)}")

    return processor.response()
