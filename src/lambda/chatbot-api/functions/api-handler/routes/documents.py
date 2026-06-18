import os
import socket
import ipaddress
from common.constant import (
    ID_FIELD_VALIDATION,
    ID_FIELD_VALIDATION_OPTIONAL,
    SAFE_STR_REGEX,
    MAX_STR_INPUT_LENGTH,
    SAFE_SHORT_STR_VALIDATION,
    UserRole,
)
import genai_core.types
import genai_core.presign
import genai_core.documents
import genai_core.auth
from pydantic import BaseModel, Field, HttpUrl, IPvAnyAddress
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler.appsync import Router
from typing import Annotated, List, Optional
from genai_core.auth import UserPermissions

tracer = Tracer()
router = Router()
logger = Logger()
permissions = UserPermissions(router)

CONTENT_TYPE_VALDIATION = Field(
    min_length=1, max_length=100, pattern=r"^[A-Za-z0-9-_./]*$"
)


class FileUploadRequest(BaseModel):
    workspaceId: Optional[str] = ID_FIELD_VALIDATION_OPTIONAL
    fileName: str = Field(min_length=1, max_length=500, pattern=SAFE_STR_REGEX)


class PendingDocumentRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    fileName: str = Field(min_length=1, max_length=500, pattern=SAFE_STR_REGEX)
    fileSize: int = Field(gt=0, le=100*1000*1000)  # Max 100MB
    overrideUseGpu: Optional[bool] = None


class TextDocumentRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    title: str = Field(min_length=1, max_length=500, pattern=SAFE_STR_REGEX)
    content: str = Field(min_length=1, max_length=500)


class QnADocumentRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    question: str = Field(min_length=1, max_length=MAX_STR_INPUT_LENGTH)
    answer: str = Field(min_length=1, max_length=MAX_STR_INPUT_LENGTH)


class WebsiteDocumentRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    sitemap: bool
    address: HttpUrl
    followLinks: bool
    limit: int = Field(gt=-1)
    contentTypes: Optional[List[Annotated[str, CONTENT_TYPE_VALDIATION]]] = Field(
        default=None, max_length=10
    )


class RssFeedDocumentRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    documentId: Optional[str] = Field(
        default=None, min_length=1, max_length=100, pattern=SAFE_STR_REGEX
    )
    address: Optional[HttpUrl] = Field(default=None)
    limit: int = Field(gt=-1)
    title: Optional[str] = Field(
        default=None, min_length=1, max_length=100, pattern=SAFE_STR_REGEX
    )
    followLinks: bool
    contentTypes: Optional[List[Annotated[str, CONTENT_TYPE_VALDIATION]]] = Field(
        default=None, max_length=10
    )


class RssFeedCrawlerUpdateRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    documentId: str = ID_FIELD_VALIDATION
    followLinks: bool
    limit: int = Field(lt=500)
    contentTypes: Optional[List[Annotated[str, CONTENT_TYPE_VALDIATION]]] = Field(
        default=None, max_length=10
    )


class ListDocumentsRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    documentType: str = SAFE_SHORT_STR_VALIDATION
    lastDocumentId: Optional[str] = Field(
        default=None, min_length=1, max_length=100, pattern=SAFE_STR_REGEX
    )


class GetDocumentRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    documentId: str = ID_FIELD_VALIDATION


class DeleteDocumentRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    documentId: str = ID_FIELD_VALIDATION


class GetRssPostsRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    documentId: str = ID_FIELD_VALIDATION
    lastDocumentId: Optional[str] = Field(
        default=None, min_length=1, max_length=100, pattern=SAFE_STR_REGEX
    )


class GetPresignedImageUrlRequest(BaseModel):
    s3Uri: str = Field(min_length=1, max_length=1000, pattern=r"^s3://[a-zA-Z0-9.\-_]+/.+$")


class GetProcessingFileURLRequest(BaseModel):
    workspaceId: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9\-]+$")
    documentId: str = Field(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9\-]+$")
    fileName: str = Field(min_length=1, max_length=500)


class DocumentSubscriptionStatusRequest(BaseModel):
    workspaceId: str = ID_FIELD_VALIDATION
    documentId: str = ID_FIELD_VALIDATION
    status: str = Field(
        default=None, min_length=1, max_length=100, pattern=SAFE_STR_REGEX
    )


allowed_workspace_extensions = set(
    [
        ".csv",
        ".doc",
        ".docx",
        ".epub",
        ".odt",
        ".pdf",
        ".ppt",
        ".pptx",
        ".tsv",
        ".xlsx",
        ".eml",
        ".html",
        ".json",
        ".md",
        ".msg",
        ".rst",
        ".rtf",
        ".txt",
        ".xml",
    ]
)

allowed_session_extensions = set(
    [
        ".jpg",
        ".jpeg",
        ".png",
        ".pdf",
        ".csv",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".html",
        ".txt",
        ".md",
        ".mp4",
    ]
)


@router.resolver(field_name="createPendingDocument")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def create_pending_document(input: dict):
    import os
    import unicodedata

    request = PendingDocumentRequest(**input)

    # Sanitize file name (same logic as presigned POST)
    file_name = unicodedata.normalize("NFC", request.fileName)
    file_name = os.path.basename(file_name)

    # Validate workspace exists
    import genai_core.workspaces
    workspace = genai_core.workspaces.get_workspace(request.workspaceId)
    if not workspace:
        raise genai_core.types.CommonError("Workspace not found")

    # Create pending document
    result = genai_core.documents.create_document(
        workspace_id=request.workspaceId,
        document_type="file",
        title=file_name,
        path=file_name,
        size_in_bytes=request.fileSize,
        override_use_gpu=request.overrideUseGpu,
        status="pending_upload",
    )

    logger.info(f"Created pending document {result['document_id']} with override_use_gpu={request.overrideUseGpu}")
    return {"documentId": result["document_id"], "workspaceId": result["workspace_id"]}


@router.resolver(field_name="getUploadFileURL")
@tracer.capture_method
def file_upload(input: dict):
    request = FileUploadRequest(**input)
    _, extension = os.path.splitext(request.fileName)

    user_roles = genai_core.auth.get_user_roles(router)
    if user_roles is None:
        raise genai_core.types.CommonError("User does not have any roles")

    if "workspaceId" in input:
        if (
                UserRole.ADMIN.value not in user_roles
                and UserRole.WORKSPACE_MANAGER.value not in user_roles
        ):
            raise genai_core.types.CommonError("Unauthorized")

        if extension not in allowed_workspace_extensions:
            raise genai_core.types.CommonError(
                f"""Invalid file extension {extension}.
                Allowed extensions: {allowed_workspace_extensions}."""
            )

        result = genai_core.presign.generate_workspace_presigned_post(
            request.workspaceId, request.fileName
        )
    else:
        if extension not in allowed_session_extensions:
            raise genai_core.types.CommonError(
                f"""Invalid file extension {extension}.
                Allowed extensions: {allowed_session_extensions}."""
            )

        user_id = genai_core.auth.get_user_id(router)
        result = genai_core.presign.generate_user_presigned_post(
            user_id, request.fileName
        )

    logger.info("Generated pre-signed for " + request.fileName)
    return result


@router.resolver(field_name="listDocuments")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_documents(input: dict):
    request = ListDocumentsRequest(**input)
    result = genai_core.documents.list_documents(
        request.workspaceId, request.documentType, request.lastDocumentId
    )

    return {
        "items": [_convert_document(item) for item in result["items"]],
        "lastDocumentId": result["last_document_id"],
    }


@router.resolver(field_name="deleteDocument")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def delete_document(input: dict):
    request = DeleteDocumentRequest(**input)
    result = genai_core.documents.delete_document(
        request.workspaceId, request.documentId
    )
    return result


@router.resolver(field_name="getDocument")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_document_details(input: dict):
    request = GetDocumentRequest(**input)

    result = genai_core.documents.get_document(request.workspaceId, request.documentId)

    if not result:
        return None

    return _convert_document(result)


@router.resolver(field_name="getRSSPosts")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_rss_posts(input: dict):
    request = GetRssPostsRequest(**input)

    result = genai_core.documents.list_documents(
        workspace_id=request.workspaceId,
        document_type="rsspost",
        last_document_id=request.lastDocumentId,
        parent_document_id=request.documentId,
    )

    return {
        "items": [_convert_document(item) for item in result["items"]],
        "lastDocumentId": result["last_document_id"],
    }


@router.resolver(field_name="setDocumentSubscriptionStatus")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def enable_document(input: dict):
    request = DocumentSubscriptionStatusRequest(**input)

    if request.status not in ["enabled", "disabled"]:
        raise genai_core.types.CommonError("Invalid status")
    if request.status == "enabled":
        result = genai_core.documents.enable_document_subscription(
            request.workspaceId, request.documentId
        )
    else:
        result = genai_core.documents.disable_document_subscription(
            request.workspaceId, request.documentId
        )

    return {
        "workspaceId": request.workspaceId,
        "documentId": request.documentId,
        "status": result,
    }


@router.resolver(field_name="addTextDocument")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def add_text_document(input: dict):
    request = TextDocumentRequest(**input)
    title = request.title.strip()[:1000]
    content = request.content.strip()[:10000]
    result = genai_core.documents.create_document(
        workspace_id=request.workspaceId,
        document_type="text",
        title=title,
        content=content,
    )

    return {
        "workspaceId": result["workspace_id"],
        "documentId": result["document_id"],
    }


@router.resolver(field_name="addQnADocument")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def add_qna_document(input: dict):
    request = QnADocumentRequest(**input)
    question = request.question.strip()[:1000]
    answer = request.answer.strip()[:1000]
    result = genai_core.documents.create_document(
        workspace_id=request.workspaceId,
        document_type="qna",
        title=question,
        content=question,
        content_complement=answer,
    )

    return {
        "workspaceId": result["workspace_id"],
        "documentId": result["document_id"],
    }


@router.resolver(field_name="addWebsite")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def add_website(input: dict):
    request = WebsiteDocumentRequest(**input)

    if _is_ip_address(request.address.host):
        raise genai_core.types.CommonError("URLs containing IPs are not allowed.")
    if _is_hostname_internal(request.address.host):
        raise genai_core.types.CommonError("Invalid URL.")

    path = str(request.address)
    document_sub_type = "sitemap" if request.sitemap else None
    limit = min(max(request.limit, 1), 10000)

    result = genai_core.documents.create_document(
        workspace_id=request.workspaceId,
        document_type="website",
        document_sub_type=document_sub_type,
        path=path,
        crawler_properties={
            "follow_links": request.followLinks,
            "limit": limit,
            "content_types": request.contentTypes,
        },
    )

    return {
        "workspaceId": result["workspace_id"],
        "documentId": result["document_id"],
    }


@router.resolver(field_name="addRssFeed")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def add_rss_feed(
        input: dict,
):
    request = RssFeedDocumentRequest(**input)
    if request.address == None:
        raise genai_core.types.CommonError("address is not set")
    path = str(request.address)
    if _is_ip_address(request.address.host):
        raise genai_core.types.CommonError("URLs containing IPs are not allowed.")
    if _is_hostname_internal(request.address.host):
        raise genai_core.types.CommonError("Invalid URL.")

    limit = min(max(request.limit, 1), 10000)

    result = genai_core.documents.create_document(
        workspace_id=request.workspaceId,
        document_type="rssfeed",
        path=path,
        title=request.title,
        crawler_properties={
            "follow_links": request.followLinks,
            "limit": limit,
            "content_types": request.contentTypes,
        },
    )

    return {
        "workspaceId": result["workspace_id"],
        "documentId": result["document_id"],
    }


@router.resolver(field_name="updateRssFeed")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def update_rss_feed(input: dict):
    request = RssFeedCrawlerUpdateRequest(**input)
    if request.documentId == None:
        raise genai_core.types.CommonError("documentId is not set")
    if request.limit == None:
        raise genai_core.types.CommonError("limit is not set")

    limit = min(max(request.limit, 1), 10000)
    genai_core.documents.update_document(
        workspace_id=request.workspaceId,
        document_id=request.documentId,
        document_type="rssfeed",
        follow_links=request.followLinks,
        limit=limit,
        content_types=request.contentTypes,
    )
    return {
        "workspaceId": request.workspaceId,
        "documentId": request.documentId,
        "status": "updated",
    }


def _convert_document(document: dict):
    converted_document = {
        "id": document["document_id"],
        "workspaceId": document["workspace_id"],
        "type": document["document_type"],
        "subType": document.get("document_sub_type", None),
        "status": document["status"],
        "title": document["title"],
        "path": document["path"],
        "sizeInBytes": document.get("size_in_bytes", None),
        "vectors": document.get("vectors", None),
        "subDocuments": document.get("sub_documents", None),
        "errors": document.get("errors", None),
        "createdAt": document["created_at"],
        "updatedAt": document.get("updated_at", None),
        "rssFeedId": document.get("rss_feed_id", None),
        "rssLastCheckedAt": document.get("rss_last_checked", None),
        "processingTime": document.get("processing_time", None),
        "processingTimeSeconds": document.get("processing_time_seconds", None)
    }
    if "crawler_properties" in document:
        converted_document["crawlerProperties"] = {
            "followLinks": document.get("crawler_properties").get("follow_links", None),
            "limit": document.get("crawler_properties").get("limit", None),
            "contentTypes": document.get("crawler_properties").get(
                "content_types", None
            ),
        }

    return converted_document


def _is_ip_address(host):
    try:
        IPvAnyAddress(host)
        return True
    except ValueError as e:
        logger.debug(e)
        return False


def _is_hostname_internal(host):
    try:
        ip = socket.gethostbyname(host)
        return ipaddress.ip_address(ip).is_private
    except socket.gaierror as e:
        logger.debug(e)
        return False


@router.resolver(field_name="getPresignedImageUrl")
@tracer.capture_method
def get_presigned_image_url(input: dict):
    """
    Generate presigned URL for S3 image from RAG chunks.

    Args:
        input: Dictionary containing s3Uri (S3 URI like s3://bucket/key)

    Returns:
        Presigned HTTPS URL string
    
    Notes: 307 Redirect 시 브라우저 CORS 문제를 방지하기 위하여 Virtual Hosted-Style URL (https://bucket.s3.amazonaws.com/key)로 반환합니다.
    """
    request = GetPresignedImageUrlRequest(**input)
    logger.info(f"Generating presigned URL for {request.s3Uri}")

    try:
        presigned_url = genai_core.presign.generate_presigned_url_from_s3_uri(
            request.s3Uri, expiration=3600  # 1 hour expiration
        )
        logger.info(f"Successfully generated presigned URL for {request.s3Uri} -> {presigned_url}")
        return presigned_url
    except genai_core.types.CommonError as e:
        logger.error(f"Failed to generate presigned URL: {str(e)}")
        raise e
    except Exception as e:
        logger.exception(f"Unexpected error generating presigned URL: {str(e)}")
        raise genai_core.types.CommonError(f"Failed to generate presigned URL: {str(e)}")


@router.resolver(field_name="getProcessingFileURL")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_processing_file_url(input: dict):
    """
    Processing S3 Bucket 내 파일의 presigned URL을 생성합니다.
    파일 경로: {workspaceId}/{documentId}/{fileName}

    ResponseContentDisposition=inline 을 설정하여
    브라우저가 파일을 다운로드하지 않고 바로 렌더링하도록 합니다.
    """
    import mimetypes
    import boto3
    import botocore

    request = GetProcessingFileURLRequest(**input)

    processing_bucket = os.environ.get("PROCESSING_BUCKET_NAME")
    if not processing_bucket:
        raise genai_core.types.CommonError("Processing bucket not configured")

    object_key = f"{request.workspaceId}/{request.documentId}/{request.fileName}"
    logger.info(f"Generating inline presigned URL for s3://{processing_bucket}/{object_key}")

    aws_region = os.environ.get("AWS_REGION", "ap-northeast-2")
    regional_s3_client = boto3.client(
        "s3",
        region_name=aws_region,
        config=botocore.config.Config(
            signature_version="s3v4",
            s3={"addressing_style": "virtual"},
        ),
    )

    # 파일 존재 여부 확인
    try:
        regional_s3_client.head_object(Bucket=processing_bucket, Key=object_key)
    except botocore.exceptions.ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "404":
            raise genai_core.types.CommonError(f"Processing file not found: {object_key}")
        elif error_code == "403":
            raise genai_core.types.CommonError(f"Access denied: {object_key}")
        else:
            raise genai_core.types.CommonError(f"Failed to access object: {str(e)}")

    # Content-Type 추정 (브라우저 렌더링용)
    content_type, _ = mimetypes.guess_type(request.fileName)
    if not content_type:
        content_type = "application/octet-stream"

    try:
        presigned_url = regional_s3_client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": processing_bucket,
                "Key": object_key,
                "ResponseContentDisposition": "inline",
                "ResponseContentType": content_type,
            },
            ExpiresIn=3600,
        )
        return presigned_url
    except Exception as e:
        logger.exception(f"Failed to generate processing file URL: {str(e)}")
        raise genai_core.types.CommonError(f"Failed to generate processing file URL: {str(e)}")
