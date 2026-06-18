"""
RAG-X chunking strategy implementation.
"""
import logging
import os
from typing import List, Any, Dict, Optional, Union
from concurrent.futures import ThreadPoolExecutor
import uuid
from langchain_text_splitters import RecursiveCharacterTextSplitter

from genai_core.types import Task
from genai_core.chunking.chunking_strategies.hierarchical_chunking_strategy import StoreContext
from genai_core.utils.types_utils import to_bool
from .base import ChunkingStrategy

logger = logging.getLogger(__name__)

class RagXChunkingStrategy(ChunkingStrategy):
    """
    Implements RAG-X splitting strategy.
    """

    @classmethod
    def get_strategy_name(cls) -> str:
        return "ragx"

    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        """
        Return the display name of the strategy based on locale.
        """
        return "RAG-X 청킹" if locale == "ko" else "RAG-X Chunking"

    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        return "문서의 내용을 RAG-X 방식으로 분할하여 각 청크의 크기를 적절하게 유지하면서 전체적인 문서의 의미를 보존합니다." if locale == "ko" else \
            "Splits document content using the RAG-X method to ensure appropriate chunk sizes while preserving the overall meaning of the document."

    @classmethod
    def get_priority(cls) -> int:
        """Return the display priority of the strategy (lower number = higher priority)."""
        return 4

    @classmethod
    def get_target_parsing_strategies(cls) -> List[str]:
        """
        Return the list of target parsing strategies that this chunking strategy supports.

        Returns:
            List of target parsing strategy names
        """
        return ["ragx"]

    @classmethod
    def get_parameters_spec(cls, locale: str = "ko") -> List[dict]:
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
                "name": "chunk_size",
                "display_name": "청크 크기" if locale == "ko" else "Chunk Size",
                "type": "int",
                "description": "각 청크의 최대 크기입니다." if locale == "ko" else "Maximum size of each chunk",
                "required": True,
                "show": True,
                "default": "4000",
                "min": 100,
                "max": 10000
            },
            {
                "name": "chunk_overlap",
                "display_name": "청크 중첩 크기" if locale == "ko" else "Chunk Overlap Size",
                "type": "int",
                "description": "청크 간의 중첩 크기이며, 청크 경계에 걸치는 문장의 의미를 유지하도록 도와줍니다." if locale == "ko" else "Overlap between chunks, which helps maintain the meaning of sentences that span chunk boundaries.",
                "required": True,
                "show": True,
                "default": "300",
                "min": 0,
                "max": 2000
            },
            {
                "name": "max_section_header_level",
                "display_name": "최대 섹션 헤더 레벨" if locale == "ko" else "Max Section Header Level",
                "type": "int",
                "description": "문서의 섹션 헤더를 인식할 때 고려할 최대 헤더 레벨입니다. (예: 1~5)" if locale == "ko" else "Maximum header level to consider when recognizing section headers in the document. (e.g., 1-5)",
                "required": True,
                "show": True,
                "default": "2",
                "min": 1,
                "max": 5
            }
        ]

    @staticmethod
    def split_text(content: Union[str, Any], **kwargs) -> List[str] | Dict[str, Any] | List[Any]:
        """
        Split text content using RAG-X aware text splitter.

        Args:
            content: The content to split (str or RagXParseResult)
            **kwargs: May include:
                chunk_size: Maximum size of each chunk
                chunk_overlap: Overlap between chunks

        Returns:
            List[str]: List of text chunks - Recursive, Semantic chunking strategy
            Dict[str, Any]: Dictionary of additional information - Hierarchical chunking strategy
            List[Any]: List of Chunk objects - RAG-X chunking strategy or others
        """
        
        chunk_size = int(kwargs.get('chunk_size', 4000))
        chunk_overlap = int(kwargs.get('chunk_overlap', 300))

        # Handle different content types
        if isinstance(content, str):
            text_content = content
        else:
            # Handle RagXParseResult
            from genai_core.parsing.parsers.ragx_loader import RagXParseResult
            from lightrag import LightRAG
            from raganything.modalprocessors import ImageModalProcessor, TableModalProcessor
            # from genai_core.chunking.chunkers.ragx_chunker import convert_image_to_base64
            from genai_core.chunking.chunkers.ragx_chunker import summarize_single_image_sync, summarize_single_table_sync, correct_single_text_sync
            from genai_core.chunking.chunkers.ragx_bedrock import llm_model_func, vision_model_func
            from genai_core.chunking.chunkers.ragx_bedrock import EmbeddingFunc
            from genai_core.chunking.chunkers.ragx_bedrock import bedrock_embed
            from genai_core.chunking.chunkers.ragx_chunker import separate_content, build_chunks_from_json, build_chunks_from_multimodal_summaries

            if isinstance(content, RagXParseResult):
                # RagXParseResult의 경우에는 아래와 같은 속성으로 결과가 전달됨.
                #   - documents: LangChain Document 객체들의 리스트
                #   - raw_content_list: JSON 기반 원시 콘텐츠 리스트
                #   - markdown_content: 마크다운 형식의 콘텐츠 문자열
                #   - content_based_doc_id: 문서로부터 유도된 문서 ID (Reserved for future use)
                # 여기에서는 추출 결과를 최대한 유지하면서 청킹을 수행하기 위하여 raw_content_list를 사용함.

                # 워크스페이스로부터 언어 설정 얻어오기
                workspace = kwargs.get("workspace")
                document = kwargs.get("document")  # (2026-01-07) KSH: 문서 정보 가져오기

                # (2026-01-07) KSH: S3 업로드를 위한 ID 추출
                workspace_id = None
                document_id = None
                if workspace:
                    workspace_id = workspace.get("workspace_id")
                if document:
                    document_id = document.get("document_id")
                logger.info(f"RagXChunkingStrategy: workspace_id={workspace_id}, document_id={document_id}")

                if workspace is None:
                    # This should not happen, but set defaults.
                    lang = "korean"
                    max_section_header_level = 2  # 기본값
                    correct_ocr_text = False
                    logger.warning("RagXChunkingStrategy: No workspace info provided, using default parameters.")
                else:
                    languages = workspace.get("languages", [])
                    lang = "korean" if "korean" in languages else (languages[0] if languages else "korean")

                    # max_section_header_level 가져오기 (기본값: 2)
                    # DynamoDB에서 가져올 때 문자열일 수 있으므로 명시적으로 int로 변환
                    max_section_header_level_raw = workspace.get("max_section_header_level", 2)
                    try:
                        # 정수 변환 시도
                        max_section_header_level = int(max_section_header_level_raw)
                    except (ValueError, TypeError):
                        # 문자열이 숫자가 아니거나 변환 불가능한 경우 기본값 2 사용
                        max_section_header_level = 2
                    correct_ocr_text = to_bool(workspace.get("correct_ocr_text", "false"))
                    logger.info(f"RagXChunkingStrategy: Workspace language={lang}, max_section_header_level={max_section_header_level}, correct_ocr_text={correct_ocr_text}")

                # header_levels 생성: {1, 2, ..., max_section_header_level}
                header_levels = set(range(1, max_section_header_level + 1))
                logger.info(f"RagXChunkingStrategy: Using header_levels={header_levels} (max_section_header_level={max_section_header_level})")

                # 입력된 content로부터 raw_content_list 추출
                ragx_parse_result = content  # type: RagXParseResult
                raw_content_list = ragx_parse_result.raw_content_list
                markdown_content = ragx_parse_result.markdown_content
                content_based_doc_id = ragx_parse_result.content_based_doc_id
                directories = ragx_parse_result.directories

                # (2026-01-23) KSH: OCR 텍스트 후보정 - LLM을 사용하여 잘못 인식된 텍스트 수정
                if correct_ocr_text:
                    logger.info("🔤 RagXChunkingStrategy: Starting OCR text correction with LLM...")

                    # Filter text items only (type == 'text')
                    text_items_with_idx = [(idx, item) for idx, item in enumerate(raw_content_list)
                                          if item.get('type') == 'text']

                    logger.info(f"🔤 RagXChunkingStrategy: Found {len(text_items_with_idx)} text items to correct.")

                    if text_items_with_idx:
                        # LLM 함수를 lambda로 래핑하여 언어 파라미터 전달
                        llm_func_with_lang = lambda *args, **kwargs: llm_model_func(
                            *args,
                            lang=lang,
                            **kwargs
                        )

                        # 병렬 처리를 사용하여 텍스트 항목 후보정
                        # ThreadPoolExecutor로 병렬 처리 (최대 5개 동시 실행)
                        with ThreadPoolExecutor(max_workers=5) as executor:
                            corrected_texts = list(executor.map(
                                lambda item: correct_single_text_sync(item[0], item[1], lang, llm_func_with_lang),
                                text_items_with_idx
                            ))

                        # raw_content_list의 텍스트를 보정된 텍스트로 업데이트
                        for (idx, _), corrected_text in zip(text_items_with_idx, corrected_texts):
                            raw_content_list[idx]['text'] = corrected_text
                            logger.debug(f"🔤 Updated text at index {idx} with corrected version")

                        logger.info(f"🔤 RagXChunkingStrategy: ✅ Completed OCR correction for {len(text_items_with_idx)} text items.")
                    else:
                        logger.info("🔤 RagXChunkingStrategy: No text items found to correct.")

                # 텍스트와 멀티모달 컨텐츠 분리 ->
                # 전체 텍스트 (str), 전체 content list (List[dict]), 멀티모달 컨텐츠 리스트 (List[dict])
                text_content, augmented_content_list, augmented_multimodal_items = separate_content(raw_content_list, header_levels=header_levels)
                
                # text_content의 초반 200문자, 후반 200문자 (디버깅용), content_list 길이, multimodal_items 길이 출력
                logging.info(f"RagXChunkingStrategy: text_content preview start: {text_content[:200]}")
                logging.info(f"RagXChunkingStrategy: text_content preview end: {text_content[-200:]}")
                logging.info(f"RagXChunkingStrategy: content_list length: {len(augmented_content_list)}")
                logging.info(f"RagXChunkingStrategy: multimodal_items length (including images and tables): {len(augmented_multimodal_items)}")
                
                # 미래 구현을 위한 Placeholder 객체
                #   - LightRAG: Graph RAG를 위한 엔터티 그래프 및 데이터베이스 자동 구축
                lightrag = LightRAG(
                    working_dir=directories.working_dir,
                    llm_model_func=llm_model_func,
                    embedding_func=EmbeddingFunc(
                        embedding_dim=int(os.getenv("RAGX_EMBEDDING_DIM", "1024")),
                        max_token_size=8192,
                        func=lambda texts: bedrock_embed(
                            texts,
                            model=os.getenv("RAGX_EMBEDDING_MODEL", "amazon.titan-embed-text-v2:0")
                        ),
                    )
                )
                
                logger.info("🏞️/📋 RagXChunkingStrategy: Initializing modal processors for images and tables.")

                # 병렬 처리를 사용하여 이미지 항목 처리                
                logger.info("🏞️ RagXChunkingStrategy: Starting ImageModalProcessor to process images...")
                image_processor = ImageModalProcessor(
                    lightrag=lightrag,
                    # modal_caption_func=vision_model_func
                    modal_caption_func=lambda *args, **kwargs: vision_model_func(
                        *args,
                        lang=lang,
                        **kwargs
                    )
                )
                image_items = [item for item in augmented_multimodal_items if item.get('type') == 'image']
                logger.info(f"🏞️ RagXChunkingStrategy: Found {len(image_items)} image items to process.")
                
                # ThreadPoolExecutor로 병렬 처리 (최대 5개 동시 실행)
                with ThreadPoolExecutor(max_workers=5) as executor:
                    image_summaries = list(executor.map(
                        lambda item: summarize_single_image_sync(image_processor, item[0], item[1]),
                        enumerate(image_items, 1)
                    ))

                # 이미지 처리 결과를 로깅
                for idx, result in enumerate(image_summaries, 1):
                    logger.debug(f"🏞️ RagXChunkingStrategy: Completed processing for image item {idx}: {result}")

                # Create lookup map: img_path -> AI summary
                image_summary_map = {}
                for description, metadata in image_summaries:
                    img_path = metadata.get('img_path')
                    if img_path and description:
                        image_summary_map[img_path] = description

                logger.info(f"🏞️ Created image summary map with {len(image_summary_map)} entries")

                # (2026-01-07) KSH: S3에 이미지 업로드하고 경로 매핑 생성
                img_path_to_s3_url_map = {}
                if workspace_id and document_id:
                    from .base import upload_images_to_s3

                    image_paths_to_upload = [
                        metadata.get('img_path')
                        for _, metadata in image_summaries
                        if metadata.get('img_path')
                    ]

                    img_path_to_s3_url_map = upload_images_to_s3(
                        image_paths_to_upload,
                        workspace_id=workspace_id,
                        document_id=document_id,
                    )

                    logger.info(f"🔗 Created S3 URL mapping for {len(img_path_to_s3_url_map)} images")
                else:
                    logger.warning("workspace_id or document_id not available, skipping image upload to S3")

                # 병렬 처리를 사용하여 테이블 항목 처리                
                logger.info("📋 RagXChunkingStrategy: Starting TableModalProcessor to process tables...")
                table_processor = TableModalProcessor(
                    lightrag=lightrag,
                    # modal_caption_func=llm_model_func
                    modal_caption_func=lambda *args, **kwargs: llm_model_func(
                        *args,
                        lang=lang,
                        **kwargs
                    )
                )
                table_items = [item for item in augmented_multimodal_items if item.get('type') == 'table']
                logger.info(f"🏞️ RagXChunkingStrategy: Found {len(table_items)} table items to process")
                
                # 모든 테이블 항목에 대해 LLM을 사용하여 요약을 생성 - 병렬 처리
                # ThreadPoolExecutor로 병렬 처리 (최대 5개 동시 실행)
                with ThreadPoolExecutor(max_workers=5) as executor:
                    table_summaries = list(executor.map(
                        lambda item: summarize_single_table_sync(table_processor, item[0], item[1]),
                        enumerate(table_items, 1)
                    ))
                
                # 테이블 처리 결과를 로깅
                for idx, result in enumerate(table_summaries, 1):
                    logger.debug(f"📋 RagXChunkingStrategy: Completed processing for table item {idx}: {result}")
                    
                ### 파싱 RAW JSON 결과를 직접 사용하여 청킹
                chunks = build_chunks_from_json(
                    augmented_content_list,
                    content_based_doc_id,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    header_levels=header_levels,
                    image_summary_map=image_summary_map,
                    img_path_to_s3_url_map=img_path_to_s3_url_map  # (2026-01-07) KSH: S3 URL 매핑 전달
                )
                # 이미지 및 테이블 요약 결과를 청크에 추가
                multimodal_summary_chunks = build_chunks_from_multimodal_summaries(
                    image_summaries=image_summaries,
                    table_summaries=table_summaries,
                    doc_id=content_based_doc_id,
                    img_path_to_s3_url_map=img_path_to_s3_url_map,
                )
                chunks.extend(multimodal_summary_chunks)
                
                # 각 청크를 디버깅 출력
                for idx, chunk in enumerate(chunks, 1):
                    logger.debug(f"♒️ RagXChunkingStrategy: Generated chunk {idx}:")
                    logger.debug(f"📝 {chunk}")
                    
                return chunks
            else:
                # Fallback: convert to string
                text_content = str(content)

        # 여기까지 도달하면 RagXParseResult가 아닌 일반 텍스트 청킹 수행
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len
        )

        text_data = text_splitter.split_text(text_content)
        # Replace null bytes with replacement character
        text_data = [text.replace("\x00", "\uFFFD") for text in text_data]

        return text_data

    @classmethod
    def store_chunks(
        cls,
        replace: bool,
        workspace: dict,
        document: dict,
        document_sub_id: Optional[str],
        chunks: List[str] | Dict[str, Any] | List[Any],
        chunk_complements: List[str],
        path: Optional[str] = None,
    ):
        """
        Store RAG-X generated chunks in S3 bucket and vector store.

        This method handles the storage of chunks generated by the RAG-X chunking strategy,
        which produces a list of Chunk objects containing both text content and multimodal
        elements (images, tables) with their summaries.

        The implementation converts RAG-X Chunk objects into the standard format expected
        by the storage layer, including:
        - Extracting text content from Chunk objects
        - Generating embeddings for both chunks and their complements
        - Storing chunks in S3 with appropriate paths
        - Indexing chunks in the configured vector store (Aurora or OpenSearch)
        - Updating document vector counts

        Args:
            replace: Whether to replace existing chunks for this document.
                    If True, removes all existing chunks before storing new ones.
            workspace: Workspace configuration dictionary containing:
                      - workspace_id: Unique workspace identifier
                      - engine: Vector store engine ('aurora' or 'opensearch')
                      - embeddings_model_provider: Embeddings model provider name
                      - embeddings_model_name: Embeddings model name
                      - chunking_strategy: Name of the chunking strategy
                      - extract_metadata: Whether to extract metadata from chunks
            document: Document information dictionary containing:
                     - document_id: Unique document identifier
                     - document_type: Type of document (e.g., 'pdf', 'docx')
                     - document_sub_type: Sub-type of document
                     - path: Original document path
                     - title: Document title
            document_sub_id: Optional sub-document identifier for nested documents
                           (e.g., pages, sections). If provided, chunks are stored
                           with a hierarchical S3 path structure.
            chunks: List of Chunk objects generated by RAG-X split_text() method.
                   Each Chunk object contains:
                   - text: Main text content
                   - metadata: Additional metadata including multimodal summaries
                   Note: This differs from other strategies which return List[str]
            chunk_complements: Additional information for each chunk, typically
                              containing contextual metadata, summaries, or
                              augmented information in JSON format.

        Note:
            This method currently uses the base class implementation, which expects
            chunks to be convertible to strings for embedding generation and storage.
            If the RAG-X Chunk objects require special handling (e.g., extracting
            specific fields, handling multimodal content differently), this method
            should be overridden with a custom implementation similar to
            HierarchicalChunkingStrategy.store_chunks().
        """
        # chunks는 RagXChunkingStrategy의 split_text()에서 생성된 Chunk 객체들의 리스트임.
        # List[Chunk] 형태인지 확인 필요.
        from genai_core.chunking.chunkers.ragx_chunker import Chunk
        if not all(isinstance(chunk, Chunk) for chunk in chunks):
            raise ValueError("RagXChunkingStrategy.store_chunks: Expected chunks to be a list of Chunk objects.")
        
        store_context = StoreContext.from_workspace_and_document(
            workspace=workspace,
            document=document,
            path=path
        )
        
        # Extract metdata if needed
        final_chunk_complements = None
        if store_context.extract_metadata:
            from genai_core.chunking.metadata.chunk_metadata_extractor import ChunkMetadataExtractor
            logger.info("RagXChunkingStrategy: Extracting metadata for RAG-X chunks before storage...")
            extractor = ChunkMetadataExtractor()

            import json

            # Extract metadata using ChunkMetadataExtractor
            # Note: The extractor expects List[str], so we extract text from Chunk objects
            # and then merge the extracted metadata back with the original chunk metadata
            chunk_texts = [chunk.text for chunk in chunks]
            extracted_complements = extractor.extract_chunk_metadata(chunk_texts)

            # Merge extracted metadata with existing chunk metadata
            final_chunk_complements = []
            for i, complement_str in enumerate(extracted_complements):
                complement_dict = json.loads(complement_str)

                # Preserve existing chunk metadata from RAG-X parsing
                chunk_obj = chunks[i]
                if chunk_obj.metadata:
                    complement_dict["chunk_metadata"] = chunk_obj.metadata

                final_chunk_complements.append(json.dumps(complement_dict, ensure_ascii=False))

            # 원본 chunk_complements 정보도 메타데이터에 추가
            if chunk_complements is not None:
                final_chunk_complements.append(json.dumps({"original_chunk_complements": chunk_complements}))

            logger.info(f"RagXChunkingStrategy: ✅ Extracted metadata for {len(final_chunk_complements)} chunks")

            # "path"와 "title" 정보도 메타데이터에 추가
            for i in range(len(final_chunk_complements)):
                complement_dict = json.loads(final_chunk_complements[i])
                complement_dict["document_path"] = store_context.path
                complement_dict["document_title"] = store_context.title
                final_chunk_complements[i] = json.dumps(complement_dict, ensure_ascii=False)
        
        from genai_core.embeddings import generate_embeddings
        # List[Chunk] -> List[str] 변환
        chunk_texts = [chunk.text for chunk in chunks]
        chunk_embeddings = generate_embeddings(
            model=store_context.embeddings_model,
            input=chunk_texts,
            task=Task.STORE.value
        )
        logger.info(f"RagXChunkingStrategy: Generated embeddings for {len(chunk_embeddings)} chunks.")
        
        # Generate chunk complements embeddings if available.
        chunk_complement_embeddings = None
        if final_chunk_complements is not None:
            chunk_complement_embeddings = generate_embeddings(
                model=store_context.embeddings_model,
                input=final_chunk_complements,
                task=Task.STORE.value
            )
            logger.info(f"RagXChunkingStrategy: Generated embeddings for {len(chunk_complement_embeddings)} chunk complements.")
        
        # Generate summary embeddings if available.
        # (참고) 요약 (Summary) 임베딩은 RAG-X 전략에서만 사용이 예정된 기능이며, 현재는 임베딩만 생성하여 저장하되 검색에는 활용하지 않음
        # 요약 임베딩 생성 규칙:
        #   - 1. chunk.metadata에 'summary' 값이 비어있지 않은 경우 (이미지, 혹은 테이블 요약) -> 해당 'summary' 값을 사용하여 summary_embeddings 생성
        #   - 2. chunk.metadata에 'summary' 값이 비어있는 경우 (텍스트 청크) -> chunk.text 값을 사용하여 summary_embeddings 생성
        # 조회 시에는 아래와 같은 규칙으로 생성된 "content_embeddings" 임베딩 활용 (현재로서는 summary_embeddings는 활용하지 않음):
        #   - 텍스트: 파싱 결과 텍스트 -> chunk.text -> "content" 필드 -> "content_embeddings"
        #   - 이미지/테이블: 파싱된 이미지/테이블의 LLM Long Summary -> chunk.text -> "content" 필드 -> "content_embeddings"
        #   - 즉, 이미지/테이블의 Short Summary가 아닌 Long Summary가 "content" 필드에 저장되며, 아래에서 생성되는 임베딩은 Short Summary 텍스트로부터 생성
        #   - 또한 구현의 단순함을 위해 일반 텍스트 청크와 같이 Short Summary가 없는 경우에는 해당 청크의 chunk.text로부터 summary_embeddings 생성
        summary_embeddings = None
        if store_context.embed_summary:
            summary_texts = [
                chunk.metadata.get('summary', chunk.text)   # metadata에 summary가 존재하지 않으면 chunk.text 사용 (일반 텍스트 청크)
                for chunk in chunks
            ]
            summary_embeddings = generate_embeddings(
                model=store_context.embeddings_model,
                input=summary_texts,
                task=Task.STORE.value
            )
            logger.info(f"RagXChunkingStrategy: Generated embeddings for {len(summary_embeddings)} chunk summaries.")
        
        chunk_ids = [uuid.uuid4() for _ in chunks]

        # Store structured Chunk objects on S3 (preserving text and metadata)
        from .base import store_structured_chunks_on_s3
        store_structured_chunks_on_s3(
            workspace_id=store_context.workspace_id,
            document_id=store_context.document_id,
            document_sub_id=document_sub_id,
            chunk_ids=chunk_ids,
            chunks=chunks
        )
        logger.info(f"RagXChunkingStrategy: ✅ Stored {len(chunks)} structured chunks on S3")

        # Store chunks in vector store.
        if store_context.engine == "aurora":
            # TODO: Aurora도 지원하도록 확장 필요
            logger.warning("RagXChunkingStrategy: Aurora storage not yet implemented for RAG-X chunks.")
            raise NotImplementedError("Aurora storage for RAG-X chunks is not yet implemented.")
        elif store_context.engine == "opensearch":
            import genai_core.opensearch.chunks
            result = genai_core.opensearch.chunks.add_chunks_open_search(
                workspace_id=store_context.workspace_id,
                document_id=store_context.document_id,
                document_sub_id=document_sub_id,
                document_type=store_context.document_type,
                document_sub_type=store_context.document_sub_type,
                path=store_context.path,
                title=store_context.title,
                chunk_ids=chunk_ids,
                embeddings_model_provider=store_context.embeddings_model.provider,
                embeddings_model_name=store_context.embeddings_model.name,
                embeddings_model_dimensions=store_context.embeddings_model.dimensions,
                chunk_embeddings=chunk_embeddings,
                chunks=chunks,  # List[Chunk] objects with text and metadata
                chunk_complements=final_chunk_complements if final_chunk_complements else chunk_complements,
                chunk_complement_embeddings=chunk_complement_embeddings,
                summary_embeddings=summary_embeddings,
                replace=replace,
            )
            logger.info(f"RagXChunkingStrategy: ✅ Stored {len(chunk_ids)} chunks in OpenSearch vector store")
        else:
            raise ValueError(f"Unsupported engine: {store_context.engine}")

        import genai_core.documents
        added_vectors = result.get("added_vectors", 0)
        genai_core.documents.set_document_vectors(
            store_context.workspace_id,
            store_context.document_id,
            added_vectors,
            replace=replace
        )
        logger.info(f"RagXChunkingStrategy: ✅ Updated document vectors count: {added_vectors}")
        