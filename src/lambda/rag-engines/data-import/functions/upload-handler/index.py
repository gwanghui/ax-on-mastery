import os
import json
import boto3
import urllib.parse
import genai_core.documents
import genai_core.workspaces
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.data_classes import SQSEvent, event_source
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger()
tracer = Tracer()

sfn_client = boto3.client("stepfunctions")
s3 = boto3.client("s3")

FILE_IMPORT_WORKFLOW_ARN = os.environ.get("FILE_IMPORT_WORKFLOW_ARN")
PROCESSING_BUCKET_NAME = os.environ.get("PROCESSING_BUCKET_NAME")
DEFAULT_KENDRA_S3_DATA_SOURCE_BUCKET_NAME = os.environ.get(
    "DEFAULT_KENDRA_S3_DATA_SOURCE_BUCKET_NAME"
)


@tracer.capture_lambda_handler
@logger.inject_lambda_context(log_event=True)
@event_source(data_class=SQSEvent)
def lambda_handler(event: SQSEvent, context: LambdaContext):
    for sqs_record in event.records:
        records = get_records_from_sqs_record(sqs_record)

        for record in records:
            process_record(record)


def process_record(record):
    bucket_name = record["s3"]["bucket"]["name"]
    object_key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
    object_size = record["s3"]["object"]["size"]

    logger.debug(f"bucket_name: {bucket_name}")
    logger.debug(f"object_key: {object_key}")
    logger.debug(f"object_size: {object_size}")

    key_split = object_key.split("/")
    workspace_id = key_split[0]
    file_name = object_key.replace(f"{workspace_id}/", "")

    logger.debug(f"workspace_id: {workspace_id}")
    logger.debug(f"file_name: {file_name}")

    workspace = genai_core.workspaces.get_workspace(workspace_id=workspace_id)
    if not workspace:
        raise genai_core.types.CommonError("Workspace not found")

    # Check if document already exists
    # This happens when frontend pre-created the document with override_use_gpu or skip_ingestion_pipeline.
    logger.info(f"Checking for existing document: {file_name} in workspace {workspace_id}")
    existing_document = genai_core.documents.get_document_by_path(
        workspace_id=workspace_id,
        document_type="file",
        path=file_name
    )
    logger.info(f"Existing document: {existing_document}")

    override_use_gpu = None
    skip_ingestion_pipeline = False
    if existing_document:   # (2026-01-25) KSH: "pending_upload" 상태는 현재는 검사하지 않음 -> 추후 필요 시 추가 가능
        logger.info(f"Found existing document: {existing_document}")
        # Read override_use_gpu and skip_ingestion_pipeline from existing document (regardless of status)
        override_use_gpu = existing_document.get("override_use_gpu")
        skip_ingestion_pipeline = existing_document.get("skip_ingestion_pipeline", False)
        logger.info(f"Found document with override_use_gpu={override_use_gpu}, skip_ingestion_pipeline={skip_ingestion_pipeline}")

    # Create or update document (create_document handles both cases)
    result = genai_core.documents.create_document(
        workspace_id=workspace_id,
        document_type="file",
        path=file_name,
        title=file_name,
        size_in_bytes=object_size,
    )
    document_id = result["document_id"]
    if workspace["engine"] == "kendra":
        kendra_object_key = f"documents/{object_key}"
        kendra_metadata_key = f"metadata/documents/{object_key}.metadata.json"

        metadata = {
            "DocumentId": document_id,
            "Attributes": {
                "workspace_id": workspace_id,
                "document_type": "file",
            },
        }

        title = workspace.get("title")
        if title:
            metadata["Title"] = title

        s3.copy_object(
            CopySource={"Bucket": bucket_name, "Key": object_key},
            Bucket=DEFAULT_KENDRA_S3_DATA_SOURCE_BUCKET_NAME,
            Key=kendra_object_key,
        )

        s3.put_object(
            Body=json.dumps(metadata),
            Bucket=DEFAULT_KENDRA_S3_DATA_SOURCE_BUCKET_NAME,
            Key=kendra_metadata_key,
            ContentType="application/json",
        )

        # Kendra용 문서는 바로 처리 완료 상태로 설정
        genai_core.documents.set_status(
            workspace_id=workspace_id, document_id=document_id, status="processed"
        )
    else:
        # Check if ingestion pipeline should be skipped (for local testing)
        if skip_ingestion_pipeline:
            logger.info(f"Skipping ingestion pipeline for document {document_id} as requested (skip_ingestion_pipeline=True)")
            # 백엔드 인제스천 파이프라인이 Skip일 경우에는 상태 업데이트를 하지 않음
            # => 파일 임포트를 처리하는 다른 프로세스가 상태를 업데이트하여야 함 (예: 로컬 테스트용)
            # genai_core.documents.set_status(
            #     workspace_id=workspace_id, document_id=document_id, status="skipped"
            # )
        else:
            def to_bool(value):
                """boolean으로 변환"""
                if isinstance(value, bool):
                    return value
                if isinstance(value, str):
                    return value.lower() in ("true", "1", "yes", "y", "on")
                return bool(value)

            # (2025-12-28) 파싱 전략에 따라 AWS Batch 컴퓨팅 분리 필요
            parsing_strategy = workspace.get("parsing_strategy", "default")

            # Compute effective GPU setting
            ragx_use_gpu_workspace = to_bool(workspace.get("ragx_use_gpu", False))

            # Check if document has override (from pending document)
            if override_use_gpu is not None:
                effective_use_gpu = to_bool(override_use_gpu)
                logger.info(f"Using override_use_gpu={effective_use_gpu} (workspace default={ragx_use_gpu_workspace})")
            else:
                effective_use_gpu = ragx_use_gpu_workspace

            ragx_use_gpu = "true" if effective_use_gpu else "false"
            processing_object_key = f"{workspace_id}/{document_id}/content.txt"
            complement_chunks_with_metadata = "true" if to_bool(workspace.get("extract_metadata", False)) else "false"
            response = sfn_client.start_execution(
                stateMachineArn=FILE_IMPORT_WORKFLOW_ARN,
                input=json.dumps(
                    {
                        "workspace_id": workspace_id,
                        "document_id": document_id,
                        "input_bucket_name": bucket_name,
                        "input_object_key": object_key,
                        "processing_bucket_name": PROCESSING_BUCKET_NAME,
                        "processing_object_key": processing_object_key,
                        "complement_chunks_with_metadata": complement_chunks_with_metadata,
                        "parsing_strategy": parsing_strategy,
                        "ragx_use_gpu": ragx_use_gpu
                    }
                ),
            )

            logger.info(response)


def get_records_from_sqs_record(record):
    logger.debug(f"Getting records from SQS record: {record}")

    body = json.loads(record.body)
    logger.debug(f"body: {body}")

    records = body.get("Records", [])
    logger.debug(f"input records: {records}")

    ret_value = []

    for record in records:
        event_name = record["eventName"]
        if not event_name.startswith("ObjectCreated"):
            logger.info(f"Skipping event {event_name} for {record}")
            continue

        ret_value.append(record)

    logger.debug(f"output records: {ret_value}")

    return ret_value
