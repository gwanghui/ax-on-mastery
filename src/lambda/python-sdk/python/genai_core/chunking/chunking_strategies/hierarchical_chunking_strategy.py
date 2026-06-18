"""
계층적 청킹 전략 구현
계층적 청킹은 정보를 자식과 부모 청크의 중첩 구조로 구성하는 것을 포함합니다. 데이터 소스를 생성할 때, 부모 청크 크기, 자식 청크 크기, 그리고 각 청크 간의 중첩되는 토큰 수를 정의할 수 있습니다. 검색 과정에서 시스템은 처음에 자식 청크들을 검색하지만, 모델에 더 포괄적인 문맥을 제공하기 위해 이를 더 넓은 부모 청크로 대체합니다.
작은 텍스트 임베딩이 더 정확하지만, 검색은 포괄적인 문맥을 목표로 합니다. 계층적 청킹 시스템은 적절한 때에 검색된 자식 청크들을 해당 부모 청크로 대체함으로써 이러한 요구사항들의 균형을 맞춥니다.
계층적 청킹을 위해, Amazon Bedrock 지식 베이스는 다음과 같은 두 단계 또는 깊이의 청킹을 지정할 수 있도록 지원합니다:

부모: 최대 부모 청크 크기 및 중첩 크기를 설정합니다.
자식: 최대 자식 청크 크기 및 중첩 크기를 설정합니다.

참조: https://docs.aws.amazon.com/bedrock/latest/userguide/kb-chunking.html#kb-hiearchical-chunking

---

Hierarchical chunking strategy implementation.
Hierarchical chunking involves organizing information into nested structures of child and parent chunks. When creating a data source, you are able to define the parent chunk size, child chunk size and the number of tokens overlapping between each chunk. During retrieval, the system initially retrieves child chunks, but replaces them with broader parent chunks so as to provide the model with more comprehensive context.
Small text embeddings are more precise, but retrieval aims for comprehensive context. A hierarchical chunking system balances these needs by replacing retrieved child chunks with their parent chunks when appropriate.
For hierarchical chunking, Amazon Bedrock knowledge bases supports specifying two levels or the following depth for chunking:

Parent: You set the maximum parent chunk size.
Child: You set the maximum child chunk size.

See https://docs.aws.amazon.com/bedrock/latest/userguide/kb-chunking.html#kb-hiearchical-chunking
"""
import uuid
from typing import List, Dict, Any, Optional, Union

import genai_core.embeddings
import genai_core.documents
import genai_core.opensearch.chunks
from genai_core.types import Task, CommonError
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .base import ChunkingStrategy, StoreContext, store_chunks_on_s3


class HierarchicalChunkingStrategy(ChunkingStrategy):
    """
    Implements hierarchical (parent-child) chunking strategy.
    """

    @classmethod
    def get_strategy_name(cls) -> str:
        return "hierarchical"

    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        """
        TODO: Implement localization support for strategy display names.
        Return the display name of the strategy based on locale.
        """
        return "계층적 청킹" if locale == "ko" else "Hierarchical Chunking"

    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        return (
            "계층적 청킹 전략은 정보를 부모와 자식 청크의 중첩 구조로 구성함으로써, 검색 질의에 대해 보다 관련있는 정보가 검색되도록 하면서 동시에 좀 더 포괄적인 문맥을 모델에 제공할 수 있도록 합니다."
            if locale == "ko"
            else "Hierarchical chunking strategy organizes information into a nested structure of parent and child chunks, enabling more relevant information retrieval for search queries while providing broader context to the model."
        )

    @classmethod
    def get_priority(cls) -> int:
        """Return the display priority of the strategy (lower number = higher priority)."""
        return 3

    @classmethod
    def get_target_parsing_strategies(cls) -> List[str]:
        """
        Return the list of target parsing strategies that this chunking strategy supports.

        Returns:
            List of target parsing strategy names
        """
        return ["default", "custom_pdf"]

    @classmethod
    def get_parameters_spec(cls, locale: str = "ko") -> list:
        """
        Return the specification of parameters that this strategy accepts.

        Returns:
            List of parameter specifications, each containing:
            - name: Parameter name
            - display_name: Display name of the parameter (localized)
            - type: Parameter type (int)
            - description: Parameter description (localized)
            - required: Whether the parameter is required
            - show: Whether to show this parameter in the UI
            - default: Default value (if any). (Note) Set as string regardless of type for consistency.
            - min: Minimum value (for numeric types)
            - max: Maximum value (for numeric types)
        """
        return [
            {
                "name": "parent_chunk_size",
                "display_name": "부모 청크 크기" if locale == "ko" else "Parent Chunk Size",
                "type": "int",
                "description": "각 부모 청크의 최대 크기입니다." if locale == "ko" else "Maximum size of each parent chunk",
                "required": True,
                "show": True,
                "default": "4000",
                "min": 400,
                "max": 20000
            },
            {
                "name": "parent_chunk_overlap",
                "display_name": "부모 청크 중첩 크기" if locale == "ko" else "Parent Chunk Overlap Size",
                "type": "int",
                "description": "부모 청크 간의 중첩 크기입니다" if locale == "ko" else "Overlap between parent chunks",
                "required": True,
                "show": True,
                "default": "400",
                "min": 0,
                "max": 4000
            },
            {
                "name": "child_chunk_size",
                "display_name": "자식 청크 크기" if locale == "ko" else "Child Chunk Size",
                "type": "int",
                "description": "각 자식 청크의 최대 크기입니다." if locale == "ko" else "Maximum size of each child chunk",
                "required": True,
                "show": True,
                "default": "1000",
                "min": 100,
                "max": 4000
            },
            {
                "name": "child_chunk_overlap",
                "display_name": "자식 청크 중첩 크기" if locale == "ko" else "Child Chunk Overlap Size",
                "type": "int",
                "description": "자식 청크 간의 중첩 크기입니다." if locale == "ko" else "Overlap between child chunks",
                "required": True,
                "show": True,
                "default": "100",
                "min": 0,
                "max": 1000
            }
        ]

    @staticmethod
    def split_text(content: Union[str, Any], **kwargs) -> List[str] | Dict[str, Any] | List[Any]:
        """
        Split text content using hierarchical chunking strategy.

        Args:
            content: The content to split (str or RagXParseResult)
            **kwargs: May include:
                parent_chunk_size: Maximum size of each parent chunk
                parent_chunk_overlap: Overlap between parent chunks
                child_chunk_size: Maximum size of each child chunk
                child_chunk_overlap: Overlap between child chunks

        Returns:
            Dictionary of text chunks organized into parent-child structure.

            {
                "parent_chunks": List of parent chunks with IDs,
                "child_chunks_by_parent": Dictionary mapping parent IDs to lists of child chunks,
                "child_to_parent_map": Dictionary mapping child IDs to parent IDs
            }

            Example structure:
            {
                "parent_chunks": [
                    {"id": "parent1", "text": "Parent chunk text 1"},
                    {"id": "parent2", "text": "Parent chunk text 2"}
                ],
                "child_chunks_by_parent": {
                    "parent1": [
                        {"id": "child1", "text": "Child chunk text 1"},
                        {"id": "child2", "text": "Child chunk text 2"}
                    ],
                    "parent2": [
                        {"id": "child3", "text": "Child chunk text 3"},
                        {"id": "child4", "text": "Child chunk text 4"}
                    ]
                },
                "child_to_parent_map": {
                    "child1": "parent1",
                    "child2": "parent1",
                    "child3": "parent2",
                    "child4": "parent2"
                }
            }
        """

        # Handle different content types
        if isinstance(content, str):
            text_content = content
        else:
            # Handle RagXParseResult or other custom types
            from genai_core.parsing.parsers.ragx_loader import RagXParseResult
            if isinstance(content, RagXParseResult):
                text_content = content.markdown_content
            else:
                # Fallback: convert to string
                text_content = str(content)

        parent_chunk_size = int(kwargs.get('parent_chunk_size', 4000))
        parent_chunk_overlap = int(kwargs.get('parent_chunk_overlap', 400))
        child_chunk_size = int(kwargs.get('child_chunk_size', 1000))
        child_chunk_overlap = int(kwargs.get('child_chunk_overlap', 100))
        separators = ["\n\n", "\n", ".", " ", ""]  # TODO 파라미터화

        # Step 1: Create parent chunks
        parent_splitter = RecursiveCharacterTextSplitter(
            chunk_size=parent_chunk_size,
            chunk_overlap=parent_chunk_overlap,
            separators=separators,
            length_function=len,
        )

        parent_chunks = parent_splitter.split_text(text_content)
        parent_chunks = [text.replace("\x00", "\uFFFD") for text in parent_chunks]

        # Step 2: Create child chunks for each parent chunk
        child_splitter = RecursiveCharacterTextSplitter(
            chunk_size=child_chunk_size,
            chunk_overlap=child_chunk_overlap,
            separators=separators,
            length_function=len,
        )

        # Create structure to hold parent-child relationships
        parent_ids = [str(uuid.uuid4()) for _ in parent_chunks]
        parent_chunks_with_ids = [{"id": pid, "text": text} for pid, text in zip(parent_ids, parent_chunks)]

        # Maps parent IDs to lists of child chunks
        child_chunks_by_parent = {}
        # Maps child IDs to parent IDs
        child_to_parent_map = {}
        for parent in parent_chunks_with_ids:
            parent_id = parent["id"]
            parent_text = parent["text"]

            # Create child chunks for this parent
            children = child_splitter.split_text(parent_text)
            children = [text.replace("\x00", "\uFFFD") for text in children]

            # Generate IDs for each child chunk
            child_ids = [str(uuid.uuid4()) for _ in children]
            child_chunks_with_ids = [{"id": cid, "text": text} for cid, text in zip(child_ids, children)]

            # Store child chunks with reference to parent
            child_chunks_by_parent[parent_id] = child_chunks_with_ids

            # Create mapping from child ID to parent ID
            for child in child_chunks_with_ids:
                child_to_parent_map[child["id"]] = parent_id

        return {
            "parent_chunks": parent_chunks_with_ids,
            "child_chunks_by_parent": child_chunks_by_parent,
            "child_to_parent_map": child_to_parent_map
        }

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
        Hierarchical implementation to store the generated chunks in the S3 bucket and vector store.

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

        # (2025-07-27) KSH: Chunks as dict incoming from hierarchical chunking strategy.
        # If the chunking strategy is hierarchical, chunks will be a dictionary with parent-child relationships.
        # See: genai_core.chunking.chunking_strategies.hierarchical.HierarchicalChunkingStrategy.split_text.

        # Step 1: Store parent chunks on S3.
        # Acquire parent chunks and their IDs, with IDs are storead as follows:
        # {
        #     "parent_chunks": [
        #         {"id": "parent1", "text": "Parent chunk text 1"},
        #         {"id": "parent2", "text": "Parent chunk text 2"}
        #     ],

        parent_chunks = chunks.get("parent_chunks", [])
        # Add prefix "hierarchical/" to each parent chunk ID to hold S3 path prefix.
        parent_chunk_s3_prefix_ids, parent_chunk_ids, parent_chunk_texts = (
            zip(*[(f"hierarchical/{c['id']}", c['id'], c['text']) for c in parent_chunks]))


        # Step 2: Store child chunks on S3.
        # Child chunks are as follows:
        # {
        #     "child_chunks_by_parent": {
        #         "parent1": [
        #             {"id": "child1", "text": "Child chunk text 1"},
        #             {"id": "child2", "text": "Child chunk text 2"}
        #         ],
        #         "parent2": [
        #             {"id": "child3", "text": "Child chunk text 3"},
        #             {"id": "child4", "text": "Child chunk text 4"}
        #         ]
        #     },
        # }
        child_chunks_by_parent = chunks.get("child_chunks_by_parent", {})
        child_chunk_s3_prefix_ids = []
        child_chunk_ids = []
        child_chunk_texts = []
        for parent_id, child_chunks in child_chunks_by_parent.items():
            # Add prefix "hierarchical/{parent_id}/" to each child chunk ID to hold S3 path prefix.
            for c in child_chunks:
                child_chunk_s3_prefix_ids.append(f"hierarchical/{parent_id}/{c['id']}")
                child_chunk_ids.append(c['id'])
                child_chunk_texts.append(c['text'])

        # (2025-10-03 KSH: 메타데이터 추출
        parent_chunk_complements = None
        child_chunk_complements = None

        if store_context.extract_metadata:
            # (2026-01-02) KSH: OpenAI 의존성은 더 이상 필요없음 -> 기본 모델을 Bedrock로 변경 (langextract-bedrock 사용)
            # TODO: 아래 주석은 제거 예정
            # from genai_core.models import is_openai_api_key_valid
            # if is_openai_api_key_valid():
            from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor
            print("🔍 Extracting metadata for hierarchical chunks...")
            extractor = ChunkMetadataExtractor()

            # Extract metadata for parent chunks
            if chunk_complements is None:
                parent_chunk_complements = extractor.extract_chunk_metadata(parent_chunk_texts)
                child_chunk_complements = extractor.extract_chunk_metadata(child_chunk_texts)
            else:
                # Extract and merge with original input
                parent_extracted = extractor.extract_chunk_metadata(parent_chunk_texts)
                child_extracted = extractor.extract_chunk_metadata(child_chunk_texts)

                import json

                # Process parent chunks - use chunk_complements as common original_input
                parent_chunk_complements = []
                for i, complement in enumerate(parent_extracted):
                    complement_dict = json.loads(complement)
                    complement_dict["original_input"] = chunk_complements[i] if i < len(chunk_complements) else ""
                    parent_chunk_complements.append(json.dumps(complement_dict))

                # Process child chunks - use chunk_complements as common original_input
                child_chunk_complements = []
                for i, complement in enumerate(child_extracted):
                    complement_dict = json.loads(complement)
                    complement_dict["original_input"] = chunk_complements[i] if i < len(chunk_complements) else ""
                    child_chunk_complements.append(json.dumps(complement_dict))

            print(f"✅ Extracted metadata for {len(parent_chunk_complements)} parent chunks and {len(child_chunk_complements)} child chunks")
            # else:
            #     print("⚠️ WARNING: Skipping metadata extraction because OPENAI_API_KEY is not set or valid.")
            #     # Use original chunk_complements if provided - use as common input for both parent and child
            #     if chunk_complements:
            #         parent_chunk_complements = chunk_complements
            #         child_chunk_complements = chunk_complements

            # "path"와 "title" 정보를 메타데이터에 추가
            def add_path_title_to_complements(complements: List[str]) -> List[str]:
                import json

                updated_complements = []
                for complement in complements:
                    complement_dict = json.loads(complement)
                    complement_dict["path"] = store_context.path
                    complement_dict["title"] = store_context.title
                    updated_complements.append(json.dumps(complement_dict, ensure_ascii=False))
                return updated_complements
            if parent_chunk_complements:
                parent_chunk_complements = add_path_title_to_complements(parent_chunk_complements)
            if child_chunk_complements:
                child_chunk_complements = add_path_title_to_complements(child_chunk_complements)

        # 부모, 자식 청크를 각각 S3에 저장
        store_chunks_on_s3(
            store_context.workspace_id, store_context.document_id, document_sub_id, parent_chunk_s3_prefix_ids, parent_chunk_texts
        )

        store_chunks_on_s3(
            store_context.workspace_id, store_context.document_id, document_sub_id, child_chunk_s3_prefix_ids, child_chunk_texts
        )

        # 자식 청크 검증
        assert len(child_chunk_ids) == len(child_chunk_texts), \
            "Child chunk IDs and texts must have the same length."
        assert all(isinstance(cid, str) for cid in child_chunk_ids), \
            "All child chunk IDs must be strings."
        assert all(isinstance(ctext, str) for ctext in child_chunk_texts), \
            "All child chunk texts must be strings."
        assert all("hierarchical/" in cid for cid in child_chunk_s3_prefix_ids), \
            "All child chunk S3 prefix IDs must contain 'hierarchical/' prefix."

        # Step 3: Calculate embeddings for parent and child chunks to store their indices into the vector database.
        parent_chunk_embeddings = genai_core.embeddings.generate_embeddings(
            store_context.embeddings_model, parent_chunk_texts, Task.STORE.value,
        )
        child_chunk_embeddings = genai_core.embeddings.generate_embeddings(
            store_context.embeddings_model, child_chunk_texts, Task.STORE.value,
        )

        # Step 4: Generate complement embeddings if available
        parent_chunk_complement_embeddings = None
        child_chunk_complement_embeddings = None
        if parent_chunk_complements:
            parent_chunk_complement_embeddings = genai_core.embeddings.generate_embeddings(
                store_context.embeddings_model, parent_chunk_complements, Task.STORE.value,
            )
        if child_chunk_complements:
            child_chunk_complement_embeddings = genai_core.embeddings.generate_embeddings(
                store_context.embeddings_model, child_chunk_complements, Task.STORE.value,
            )

        if store_context.engine == "opensearch":
            # Add parent chunks to OpenSearch.
            parent_chunk_result = genai_core.opensearch.chunks.add_chunks_open_search(
                workspace_id=store_context.workspace_id,
                document_id=store_context.document_id,
                document_sub_id=document_sub_id,
                document_type=store_context.document_type,
                document_sub_type=store_context.document_sub_type,
                path=store_context.path,
                title=store_context.title,
                chunk_ids=parent_chunk_ids,
                embeddings_model_provider=store_context.embeddings_model.provider,
                embeddings_model_name=store_context.embeddings_model.name,
                embeddings_model_dimensions=store_context.embeddings_model.dimensions,
                chunk_embeddings=parent_chunk_embeddings,
                chunks=parent_chunk_texts,
                chunk_complements=parent_chunk_complements if parent_chunk_complements else chunk_complements,
                chunk_complement_embeddings=parent_chunk_complement_embeddings,
                replace=replace,
            )

            # Add child chunks to OpenSearch.
            child_chunk_result = genai_core.opensearch.chunks.add_chunks_open_search(
                workspace_id=store_context.workspace_id,
                document_id=store_context.document_id,
                document_sub_id=document_sub_id,
                document_type=store_context.document_type,
                document_sub_type=store_context.document_sub_type,
                path=store_context.path,
                title=store_context.title,
                chunk_ids=child_chunk_ids,
                embeddings_model_provider=store_context.embeddings_model.provider,
                embeddings_model_name=store_context.embeddings_model.name,
                embeddings_model_dimensions=store_context.embeddings_model.dimensions,
                chunk_embeddings=child_chunk_embeddings,
                chunks=child_chunk_texts,
                chunk_complements=child_chunk_complements if child_chunk_complements else chunk_complements,
                chunk_complement_embeddings=child_chunk_complement_embeddings,
                replace=replace,
                child_to_parent_map=chunks.get("child_to_parent_map", {})
            )
        else:
            raise CommonError(f"Unsupported engine for hierarchical chunking: {store_context.engine}")

        genai_core.documents.set_document_vectors(
            store_context.workspace_id,
            store_context.document_id,
            parent_chunk_result.get("added_vectors", 0),
            replace=replace,
            attribute_name_to_update= "parent_vectors"
        )
        genai_core.documents.set_document_vectors(
            store_context.workspace_id,
            store_context.document_id,
            child_chunk_result.get("added_vectors", 0),
            replace=replace,
            attribute_name_to_update= "child_vectors"
        )
        added_vectors = parent_chunk_result.get("added_vectors", 0) + child_chunk_result.get("added_vectors", 0)
        genai_core.documents.set_document_vectors(
            store_context.workspace_id,
            store_context.document_id,
            added_vectors,
            replace=replace
        )
