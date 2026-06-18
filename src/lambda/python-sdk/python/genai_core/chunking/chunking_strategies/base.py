"""
Base interface for chunking strategies.
"""
import os

import boto3
import uuid
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass

import genai_core.aurora.chunks
import genai_core.opensearch.chunks
import genai_core.documents
import genai_core.embeddings
from genai_core.types import CommonError, EmbeddingsModel, Task

PROCESSING_BUCKET_NAME = os.environ.get("PROCESSING_BUCKET_NAME", "")
s3 = boto3.resource("s3")

def store_chunks_on_s3(
        workspace_id: str,
        document_id: str,
        document_sub_id: Optional[str],
        chunk_ids: List[str],
        chunks: List[str],
):
    for chunk_id, chunk in zip(chunk_ids, chunks):
        path = f"{workspace_id}/{document_id}/chunks/{chunk_id}.txt"
        if document_sub_id:
            path = (
                f"{workspace_id}/{document_id}/{document_sub_id}/chunks/{chunk_id}.txt"
            )

        s3.Object(PROCESSING_BUCKET_NAME, path).put(Body=chunk)

def store_structured_chunks_on_s3(
        workspace_id: str,
        document_id: str,
        document_sub_id: Optional[str],
        chunk_ids: List[str],
        chunks: List[Any],
):
    """
    Store structured Chunk objects (with text and metadata) on S3 in JSON format.

    Args:
        workspace_id: Workspace identifier
        document_id: Document identifier
        document_sub_id: Optional sub-document identifier
        chunk_ids: List of chunk UUIDs
        chunks: List of Chunk objects containing text and metadata
    """
    import json

    for chunk_id, chunk in zip(chunk_ids, chunks):
        path = f"{workspace_id}/{document_id}/chunks/{chunk_id}.json"
        if document_sub_id:
            path = (
                f"{workspace_id}/{document_id}/{document_sub_id}/chunks/{chunk_id}.json"
            )

        # Serialize Chunk object to JSON
        chunk_data = {
            "text": chunk.text,
            "metadata": chunk.metadata
        }

        s3.Object(PROCESSING_BUCKET_NAME, path).put(
            Body=json.dumps(chunk_data, ensure_ascii=False),
            ContentType='application/json'
        )

def upload_images_to_s3(
    image_paths: List[str],
    workspace_id: str,
    document_id: str,
) -> Dict[str, str]:
    """
    Upload images from local disk to S3 and return path mapping.

    Args:
        image_paths: List of local file paths (e.g., /tmp/.../image.jpg)
        workspace_id: Workspace ID for S3 path organization
        document_id: Document ID for S3 path organization

    Returns:
        Dictionary mapping original paths to S3 URLs
        Example: {"/tmp/.../image.jpg": "s3://bucket/workspace/doc/images/image.jpg"}
    """
    from aws_lambda_powertools import Logger
    logger = Logger(__name__)

    if not PROCESSING_BUCKET_NAME:
        logger.warning("PROCESSING_BUCKET_NAME not set, skipping image upload")
        return {}

    s3_client = boto3.client("s3")
    path_mapping = {}

    for local_path in image_paths:
        try:
            # Extract filename from path
            # Example: /tmp/tmpl8gaa84u/output/.../f677c1b8.jpg -> f677c1b8.jpg
            filename = os.path.basename(local_path)

            # Construct S3 key
            s3_key = f"{workspace_id}/{document_id}/images/{filename}"

            # Upload file
            with open(local_path, 'rb') as f:
                s3_client.put_object(
                    Bucket=PROCESSING_BUCKET_NAME,
                    Key=s3_key,
                    Body=f.read(),
                    ContentType="image/jpeg",  # Backend converts all to JPEG
                )

            # Create S3 URL (path-style for consistency)
            s3_url = f"s3://{PROCESSING_BUCKET_NAME}/{s3_key}"
            path_mapping[local_path] = s3_url

            logger.debug(f"Uploaded {filename} to {s3_url}")

        except FileNotFoundError:
            logger.warning(f"Image file not found: {local_path}")
            # Keep original path if upload fails
            path_mapping[local_path] = local_path
        except Exception as e:
            logger.error(f"Failed to upload {local_path}: {str(e)}")
            # Keep original path if upload fails
            path_mapping[local_path] = local_path

    logger.info(f"📤 Uploaded {len(path_mapping)} images to S3")
    return path_mapping

@dataclass
class StoreContext:
    workspace_id: str
    engine: str
    embeddings_model: EmbeddingsModel
    document_id: str
    document_type: str
    document_sub_type: str
    path: str
    title: str
    parsing_strategy: str
    chunking_strategy: str
    extract_metadata: bool = False
    embed_summary: bool = False

    @classmethod
    def from_workspace_and_document(cls, workspace, document, path=None):
        embeddings_model = genai_core.embeddings.get_embeddings_model(
            workspace["embeddings_model_provider"],
            workspace["embeddings_model_name"]
        )

        if embeddings_model is None:
            raise CommonError("Embeddings model not found")

        parsing_strategy = workspace.get("parsing_strategy", "default")
        # "RAG-X" 파싱 전략일 경우에만 요약 임베딩 생성
        embed_summary = parsing_strategy in ["ragx"]

        return cls(
            workspace_id=workspace["workspace_id"],
            engine=workspace["engine"],
            embeddings_model=embeddings_model,
            document_id=document["document_id"],
            document_type=document["document_type"],
            document_sub_type=document["document_sub_type"],
            path=path if path else document["path"],
            title=document["title"],
            chunking_strategy=workspace["chunking_strategy"],
            parsing_strategy=workspace.get("parsing_strategy", "default"),
            extract_metadata=workspace.get("extract_metadata", False),
            embed_summary=embed_summary,
        )

class ChunkingStrategy(ABC):
    """Base chunking strategy interface that all strategies must implement."""

    @classmethod
    @abstractmethod
    def get_strategy_name(cls) -> str:
        """Return the name of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        """Return the display name of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        """Return the description of the strategy."""
        pass

    @classmethod
    @abstractmethod
    def get_priority(cls) -> int:
        """Return the display priority of the strategy (lower number = higher priority)."""
        pass

    @classmethod
    @abstractmethod
    def get_target_parsing_strategies(cls) -> List[str]:
        """
        Return the list of target parsing strategies that this chunking strategy supports.

        Returns:
            List of target parsing strategy names
        """
        pass

    @classmethod
    @abstractmethod
    def get_parameters_spec(cls, locale: str = "ko") -> List[Dict[str, Any]]:
        """
        Return the specification of parameters that this strategy accepts.

        Returns:
            List of parameter specifications, each containing:
            - name: Parameter name
            - type: Parameter type (int, float, string, boolean)
            - description: Parameter description
            - required: Whether the parameter is required
            - default: Default value (if any)
            - min: Minimum value (for numeric types)
            - max: Maximum value (for numeric types)
        """
        pass

    @staticmethod
    @abstractmethod
    def split_text(content: Union[str, Any], **kwargs) -> List[str] | Dict[str, Any] | List[Any]:
        """
        Split text content using this chunking strategy.

        Args:
            content: The content to split. Can be:
                    - str: Plain text content from traditional parsers
                    - RagXParseResult: Rich multimodal content from ragx parser
                    - Any other custom type from future parsers
            **kwargs: Strategy-specific parameters

        Returns:
            List[str]: List of text chunks - Recursive, Semantic chunking strategy
            Dict[str, Any]: Dictionary of additional information - Hierarchical chunking strategy
            List[Any]: List of Chunk objects - RAG-X chunking strategy or others

        Note:
            Implementations should handle different content types appropriately:
            - For str: split directly
            - For RagXParseResult: extract markdown_content or documents
            - For unknown types: convert to str or raise appropriate error
        """
        pass

    @classmethod
    def store_chunks(
        cls,
        replace: bool,
        workspace: dict,
        document: dict,
        document_sub_id: Optional[str],
        chunks: List[str] | Dict[str, Any] | List[Any],
        chunk_complements: List[str],
        path: Optional[str] = None
    ):
        """
        Default implementation to store the generated chunks in the S3 bucket and vector store.

        Args:
            (TODO) Parameters are borrowed from genai_core.chunks.store_chunks, and perhaps should be refactored to use a common interface.
            replace: Whether to replace existing chunks
            workspace: Workspace information
            document: Document information
            document_sub_id: Optional sub-document ID
            chunks: List of text chunks or structured data
            chunk_complements: Additional information for each chunk
            path: Document path, if not specified in the document["path"]
        """
        store_context = StoreContext.from_workspace_and_document(
            workspace=workspace,
            document=document,
            path=path
        )

        # Extract metadata if needed
        final_chunk_complements = None
        if store_context.extract_metadata:
            # (2026-01-02) KSH: OpenAI 의존성은 더 이상 필요없음 -> 기본 모델을 Bedrock로 변경 (langextract-bedrock 사용)
            # TODO: 아래 주석은 제거 예정
            # from genai_core.models import is_openai_api_key_valid
            # if is_openai_api_key_valid():
            from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor
            print("🔍 Extracting metadata for chunks...")
            extractor = ChunkMetadataExtractor()

            # 아래는 기존의 chunk_complements가 있을 때 이를 메타데이터에 Spread하는 로직이었으나,
            # 추출된 메타데이터의 크기와 기존 chunk_complements의 크기가 다를 수 있어 문제가 발생할 소지가 있음.
            # TODO: 검증 후 주석을 삭제할 것
            # if chunk_complements is None:
            #     # Extract metadata from chunks
            #     final_chunk_complements = extractor.extract_chunk_metadata(chunks)
            # else:
            #     # Add original_input to existing chunk_complements
            #     extracted_complements = extractor.extract_chunk_metadata(chunks)
            #     final_chunk_complements = []
            #     for i, complement in enumerate(extracted_complements):
            #         import json
            #         complement_dict = json.loads(complement)
            #         complement_dict["original_input"] = chunk_complements[i] if i < len(chunk_complements) else ""
            #         final_chunk_complements.append(json.dumps(complement_dict))

            import json
            final_chunk_complements = extractor.extract_chunk_metadata(chunks)
            # 수정된 코드: 원본 chunk_complements 정보도 메타데이터에 추가
            if chunk_complements is not None:
                final_chunk_complements.append(json.dumps({"original_chunk_complements": chunk_complements}))

            print(f"✅ Extracted metadata for {len(final_chunk_complements)} chunks")
            # else:
            #     print("⚠️ WARNING: Skipping metadata extraction because OPENAI_API_KEY is not set or valid.")
            #     final_chunk_complements = chunk_complements

            # "path"와 "title" 정보도 메타데이터에 추가
            for i in range(len(final_chunk_complements)):
                complement_dict = json.loads(final_chunk_complements[i])
                complement_dict["document_path"] = store_context.path
                complement_dict["document_title"] = store_context.title
                final_chunk_complements[i] = json.dumps(complement_dict, ensure_ascii=False)

        chunk_embeddings = genai_core.embeddings.generate_embeddings(
            store_context.embeddings_model, chunks, Task.STORE.value,
        )
        print(f"✅ Generated embeddings for {len(chunk_embeddings)} chunks")

        # Generate chunk complement embeddings if available
        chunk_complement_embeddings = None
        if final_chunk_complements:
            chunk_complement_embeddings = genai_core.embeddings.generate_embeddings(
                store_context.embeddings_model, final_chunk_complements, Task.STORE.value,
            )
            print(f"✅ Generated embeddings for {len(chunk_complement_embeddings)} chunk complements")

        chunk_ids = [uuid.uuid4() for _ in chunks]

        store_chunks_on_s3(
            store_context.workspace_id, store_context.document_id, document_sub_id, chunk_ids, chunks
        )
        print(f"✅ Stored {len(chunks)} chunks on S3")

        if store_context.engine == "aurora":
            result = genai_core.aurora.chunks.add_chunks_aurora(
                workspace_id=store_context.workspace_id,
                document_id=store_context.document_id,
                document_sub_id=document_sub_id,
                document_type=store_context.document_type,
                document_sub_type=store_context.document_sub_type,
                path=store_context.path,
                title=store_context.title,
                chunk_ids=chunk_ids,
                chunk_embeddings=chunk_embeddings,
                chunks=chunks,
                chunk_complements=final_chunk_complements if final_chunk_complements else chunk_complements,
                replace=replace,
            )
        elif store_context.engine == "opensearch":
            result = genai_core.opensearch.chunks.add_chunks_open_search(
                workspace_id=store_context.workspace_id,
                document_id=store_context.document_id,
                document_sub_id=document_sub_id,
                document_type=store_context.document_type,
                document_sub_type=store_context.document_sub_type,
                path=store_context.path,
                title=store_context.title,
                chunk_ids=chunk_ids,
                # TODO Aurora에도 추가
                embeddings_model_provider=store_context.embeddings_model.provider,
                embeddings_model_name=store_context.embeddings_model.name,
                embeddings_model_dimensions=store_context.embeddings_model.dimensions,
                chunk_embeddings=chunk_embeddings,
                chunks=chunks,
                chunk_complements=final_chunk_complements if final_chunk_complements else chunk_complements,
                chunk_complement_embeddings=chunk_complement_embeddings,
                replace=replace,
            )
        else:
            raise CommonError(f"Unsupported engine: {store_context.engine}")

        print(f"✅ Stored {len(chunk_ids)} chunks in {store_context.engine} vector store")

        added_vectors = result.get("added_vectors", 0)
        genai_core.documents.set_document_vectors(
            store_context.workspace_id,
            store_context.document_id,
            added_vectors,
            replace=replace
        )
