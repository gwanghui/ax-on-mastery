#!/usr/bin/env python
"""
Example script demonstrating the integration of MinerU parser with RAGAnything

This example shows how to:
1. Process documents with RAGAnything using MinerU parser
2. Perform pure text queries using aquery() method
3. Perform multimodal queries with specific multimodal content using aquery_with_multimodal() method
4. Handle different types of multimodal content (tables, equations) in queries

(주의) 이 예제 코드는 RAG-X 파싱 및 멀티모달 처리 기능을 다양하게 테스트해 보기 위한 것으로, 실제 운영 환경에서는
적절한 예외 처리 및 로깅, 환경 변수 관리 등이 추가로 필요합니다.
또한 정리되지 않은 코드가 포함될 수 있습니다.
"""

import os
import argparse
import asyncio
import logging
import logging.config
from pathlib import Path
import sys
from lightrag.llm.bedrock import bedrock_complete_if_cache
from lightrag.utils import logger, set_verbose_debug
from raganything import RAGAnything, RAGAnythingConfig

from dotenv import load_dotenv

# Import utilities from ragx_chunker and ragx_bedrock
sys.path.append(str(Path(__file__).parent.parent.parent.parent / "src" / "lambda" / "python-sdk" / "python"))
from genai_core.chunking.chunkers.ragx_chunker import (
    separate_content,
    convert_image_to_base64,
    build_chunks_from_json,
    build_chunks_from_multimodal_summaries
)
from genai_core.chunking.chunkers.ragx_bedrock import EmbeddingFunc
from genai_core.chunking.chunkers.ragx_bedrock import bedrock_embed

load_dotenv(dotenv_path=".env", override=True)


def configure_logging():
    """Configure logging for the application"""
    # Get log directory path from environment variable or use current directory
    log_dir = os.getenv("LOG_DIR", os.getcwd())
    log_file_path = os.path.abspath(os.path.join(log_dir, "raganything_example.log"))

    print(f"\nRAGAnything example log file: {log_file_path}\n")
    os.makedirs(os.path.dirname(log_dir), exist_ok=True)

    # Get log file max size and backup count from environment variables
    log_max_bytes = int(os.getenv("LOG_MAX_BYTES", 10485760))  # Default 10MB
    log_backup_count = int(os.getenv("LOG_BACKUP_COUNT", 5))  # Default 5 backups

    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "format": "%(levelname)s: %(message)s",
                },
                "detailed": {
                    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                },
            },
            "handlers": {
                "console": {
                    "formatter": "default",
                    "class": "logging.StreamHandler",
                    "stream": "ext://sys.stderr",
                },
                "file": {
                    "formatter": "detailed",
                    "class": "logging.handlers.RotatingFileHandler",
                    "filename": log_file_path,
                    "maxBytes": log_max_bytes,
                    "backupCount": log_backup_count,
                    "encoding": "utf-8",
                },
            },
            "loggers": {
                "lightrag": {
                    "handlers": ["console", "file"],
                    "level": "INFO",
                    "propagate": False,
                },
            },
        }
    )

    # Set the logger level to INFO
    logger.setLevel(logging.DEBUG)
    # Enable verbose debug if needed
    set_verbose_debug(os.getenv("VERBOSE", "true").lower() == "true")


def chunk_markdown_content(
    markdown_file_path: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 100
):
    """
    마크다운 파일을 LangChain의 MarkdownHeaderTextSplitter로 청킹합니다.
    
    Args:
        markdown_file_path: 마크다운 파일 경로
        chunk_size: RecursiveCharacterTextSplitter의 청크 크기 (기본값: 1000)
        chunk_overlap: RecursiveCharacterTextSplitter의 청크 오버랩 (기본값: 100)
    
    Returns:
        list: 청킹된 Document 객체 리스트, 파일이 없으면 None
    """
    from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
    from langchain.schema import Document
    
    logger.info(f"\nReading markdown file from: {markdown_file_path}")
    
    # 마크다운 파일이 존재하는지 확인
    if not os.path.exists(markdown_file_path):
        logger.warning(f"Markdown file not found at: {markdown_file_path}")
        return None
    
    # 마크다운 파일 읽기
    with open(markdown_file_path, "r", encoding="utf-8") as f:
        markdown_content = f.read()
    
    logger.info(f"Markdown file loaded, size: {len(markdown_content)} characters")
    
    # 헤더 기준으로 분할 설정 (h1 ~ h3까지)
    headers_to_split_on = [
        ("#", "Header 1"),
        ("##", "Header 2"),
        ("###", "Header 3"),
    ]
    
    # MarkdownHeaderTextSplitter 초기화
    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False  # 헤더를 유지
    )
    
    # 마크다운 청킹 수행
    md_header_splits = markdown_splitter.split_text(markdown_content)
    
    logger.info(f"\nMarkdown chunking completed: {len(md_header_splits)} chunks created")
    
    # 청크 정보 출력 (처음 5개만)
    for i, chunk in enumerate(md_header_splits[:5], 1):
        logger.info(f"  Chunk {i}:")
        logger.info(f"    Content preview: {chunk.page_content[:100]}...")
        logger.info(f"    Metadata: {chunk.metadata}")
    
    # RecursiveCharacterTextSplitter로 추가 분할
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
    )
    
    # 각 헤더 기반 청크를 추가로 분할
    final_chunks = []
    for md_chunk in md_header_splits:
        # 청크가 너무 크면 추가 분할
        if len(md_chunk.page_content) > chunk_size:
            sub_chunks = text_splitter.split_text(md_chunk.page_content)
            for sub_chunk in sub_chunks:
                # 메타데이터를 유지하면서 새 청크 생성
                final_chunks.append(
                    Document(
                        page_content=sub_chunk,
                        metadata=md_chunk.metadata
                    )
                )
        else:
            final_chunks.append(md_chunk)
    
    logger.info(f"\nFinal chunking completed: {len(final_chunks)} chunks created")
    
    # 최종 청크 정보 출력 (처음 3개만)
    for i, chunk in enumerate(final_chunks[:3], 1):
        logger.info(f"  Final Chunk {i}:")
        logger.info(f"    Content length: {len(chunk.page_content)} characters")
        logger.info(f"    Content preview: {chunk.page_content[:80]}...")
        logger.info(f"    Metadata: {chunk.metadata}")
    
    return final_chunks

async def process_with_rag(
    file_path: str,
    output_dir: str,
    working_dir: str = None,
    parser: str = None,
    lang: str = None,
    parse_method: str = "auto",
    start_page: int = None,
    end_page: int = None,
    device: str = None
):
    """
    Process document with RAGAnything

    Args:
        file_path: Path to the document
        output_dir: Output directory for RAG results
        base_url: Optional base URL for API
        working_dir: Working directory for RAG storage
    """
    try:
        # Create RAGAnything configuration
        config = RAGAnythingConfig(
            working_dir=working_dir or "./rag_storage",
            parser=parser,  # Parser selection: mineru or docling
            parse_method=parse_method,  # Parse method: auto, ocr, or txt
            enable_image_processing=True,
            enable_table_processing=True,
            enable_equation_processing=True,
            max_context_tokens=8192
        )

        # Define LLM model function
        def llm_model_func(prompt, system_prompt=None, history_messages=[], **kwargs):
            # Acquire language preference from kwargs (already available in function scope)
            # 🔥 더 강력하고 명시적인 언어 지시
            if lang == "korean":
                lang_instruction = """
===== LANGUAGE REQUIREMENT =====
CRITICAL INSTRUCTION: You MUST respond ONLY in Korean (한국어).
- Write ALL text in Korean
- Use Korean for descriptions, summaries, and analysis
- Translate any English content to Korean in your response
- This is a MANDATORY requirement - DO NOT use English in your response
================================
"""
            elif lang:
                lang_instruction = f"\n===== MANDATORY: Respond ONLY in {lang} language ====="
            else:
                lang_instruction = ""

            if system_prompt:
                # 🔥 언어 지시를 맨 앞에 배치 (더 높은 우선순위)
                enhanced_system_prompt = f"{lang_instruction}\n{system_prompt}" if lang_instruction else system_prompt
            else:
                enhanced_system_prompt = lang_instruction if lang_instruction else None

            return bedrock_complete_if_cache(
                # "us.anthropic.claude-sonnet-4-20250514-v1:0",
                "global.anthropic.claude-haiku-4-5-20251001-v1:0",
                prompt,
                system_prompt=enhanced_system_prompt,
                history_messages=history_messages,
                **kwargs,
            )

        # Define vision model function for image processing
        def vision_model_func(
            prompt,
            system_prompt=None,
            history_messages=[],
            image_data=None,
            messages=None,
            **kwargs,
        ):
            # 🔥 더 강력하고 명시적인 언어 지시
            if lang == "korean":
                lang_instruction = """
===== LANGUAGE REQUIREMENT =====
CRITICAL INSTRUCTION: You MUST respond ONLY in Korean (한국어).
- Write ALL text in Korean
- Use Korean for descriptions, summaries, and analysis
- Translate any English content to Korean in your response
- This is a MANDATORY requirement - DO NOT use English in your response
================================
"""
            elif lang:
                lang_instruction = f"\n===== MANDATORY: Respond ONLY in {lang} language ====="
            else:
                lang_instruction = ""

            # If messages format is provided (for multimodal VLM enhanced query), use it directly
            if messages:
                # Inject language instruction into messages if needed
                enhanced_messages = messages.copy() if messages else []
                if lang_instruction and enhanced_messages:
                    # Add language instruction to the first user message or as system message
                    if enhanced_messages and enhanced_messages[0].get("role") == "system":
                        # 🔥 언어 지시를 맨 앞에 배치 (더 높은 우선순위)
                        enhanced_messages[0]["content"] = f"{lang_instruction}\n{enhanced_messages[0]['content']}"
                    elif enhanced_messages:
                        # Insert system message at the beginning
                        enhanced_messages.insert(0, {"role": "system", "content": lang_instruction})

                return bedrock_complete_if_cache(
                    # "us.anthropic.claude-sonnet-4-20250514-v1:0",
                    "global.anthropic.claude-haiku-4-5-20251001-v1:0",
                    "",
                    system_prompt=None,
                    history_messages=[],
                    messages=enhanced_messages,
                    **kwargs,
                )
            # Traditional single image format
            elif image_data:
                # 🔥 system prompt에도 언어 지시를 맨 앞에 배치
                if system_prompt:
                    enhanced_system_prompt = f"{lang_instruction}\n{system_prompt}" if lang_instruction else system_prompt
                else:
                    enhanced_system_prompt = lang_instruction if lang_instruction else None

                messages_list = [
                    {"role": "system", "content": enhanced_system_prompt}
                    if enhanced_system_prompt
                    else None,
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_data}"
                                },
                            },
                        ],
                    }
                    if image_data
                    else {"role": "user", "content": prompt},
                ]
                # Filter out None values
                messages_list = [m for m in messages_list if m is not None]

                return bedrock_complete_if_cache(
                    "global.anthropic.claude-haiku-4-5-20251001-v1:0",
                    "",
                    system_prompt=None,
                    history_messages=[],
                    messages=messages_list,
                    **kwargs,
                )
            # Pure text format
            else:
                return llm_model_func(prompt, system_prompt, history_messages, **kwargs)

        def vision_model_func2(
            prompt,
            system_prompt=None,
            history_messages=[],
            image_data=None,
            messages=None,
            **kwargs,
        ):
            from ragx_bedrock import invoke_bedrock
            # 🔥 더 강력하고 명시적인 언어 지시
            if lang == "korean":
                lang_instruction = """
===== LANGUAGE REQUIREMENT =====
CRITICAL INSTRUCTION: You MUST respond ONLY in Korean (한국어).
- Write ALL text in Korean
- Use Korean for descriptions, summaries, and analysis
- Translate any English content to Korean in your response
- This is a MANDATORY requirement - DO NOT use English in your response
================================
"""
            elif lang:
                lang_instruction = f"\n===== MANDATORY: Respond ONLY in {lang} language ====="
            else:
                lang_instruction = ""

            # If messages format is provided (for multimodal VLM enhanced query), use it directly
            if messages:
                # Inject language instruction into messages if needed
                enhanced_messages = messages.copy() if messages else []
                if lang_instruction and enhanced_messages:
                    # Add language instruction to the first user message or as system message
                    if enhanced_messages and enhanced_messages[0].get("role") == "system":
                        # 🔥 언어 지시를 맨 앞에 배치 (더 높은 우선순위)
                        enhanced_messages[0]["content"] = f"{lang_instruction}\n{enhanced_messages[0]['content']}"
                    elif enhanced_messages:
                        # Insert system message at the beginning
                        enhanced_messages.insert(0, {"role": "system", "content": lang_instruction})

                return invoke_bedrock(
                    "global.anthropic.claude-haiku-4-5-20251001-v1:0",
                    "",
                    system_prompt=None,
                    history_messages=[],
                    messages=enhanced_messages,
                    **kwargs,
                )
            # Traditional single image format
            elif image_data:
                # 🔥 system prompt에도 언어 지시를 맨 앞에 배치
                if system_prompt:
                    enhanced_system_prompt = f"{lang_instruction}\n{system_prompt}" if lang_instruction else system_prompt
                else:
                    enhanced_system_prompt = lang_instruction if lang_instruction else None

                messages_list = [
                    {"role": "system", "content": enhanced_system_prompt}
                    if enhanced_system_prompt
                    else None,
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_data}"
                                },
                            },
                        ],
                    }
                    if image_data
                    else {"role": "user", "content": prompt},
                ]
                # Filter out None values
                messages_list = [m for m in messages_list if m is not None]

                return invoke_bedrock(
                    "global.anthropic.claude-haiku-4-5-20251001-v1:0",
                    "",
                    system_prompt=None,
                    history_messages=[],
                    messages=messages_list,
                    **kwargs,
                )
            # Pure text format
            else:
                return llm_model_func(prompt, system_prompt, history_messages, **kwargs)

        # Define embedding function - using environment variables for configuration
        embedding_dim = int(os.getenv("EMBEDDING_DIM", "1024"))
        embedding_model = os.getenv("EMBEDDING_MODEL", "amazon.titan-embed-text-v2:0")

        embedding_func = EmbeddingFunc(
            embedding_dim=embedding_dim,
            max_token_size=8192,
            func=lambda texts: bedrock_embed(
                texts,
                model=embedding_model
            ),
        )

        # Initialize RAGAnything with new dataclass structure
        rag = RAGAnything(
            config=config,
            # llm_model_func=llm_model_func,
            # vision_model_func=vision_model_func,
            # embedding_func=embedding_func,
        )
        # lightrag_test = rag.lightrag

        # Process document
        logger.info(f"Target language: {lang}\n")
        
        # (2025-12-22) Just parsing.
        # 현재 아래만 수행하면 마크다운 파일이 생성되지 않음 ->
        # TODO: 특정 페이지만 파싱해 볼 것...
        # Build kwargs for parse_document
        parse_kwargs = {}
        if start_page is not None:
            parse_kwargs['start_page'] = start_page
            logger.info(f"Parsing from page: {start_page}")
        if end_page is not None:
            parse_kwargs['end_page'] = end_page
            logger.info(f"Parsing to page: {end_page}")
        if device is not None:
            parse_kwargs['device'] = device
            logger.info(f"Device: {device}")
        
        content_list, content_based_doc_id = await rag.parse_document(
            file_path=file_path,
            output_dir=output_dir,
            display_stats=True,
            lang=lang,
            **parse_kwargs
        )
        # (2025-12-12) 문서 파싱 이후에 그래프 객체 추출 및 연관 분석 진행할 것인지를 묻고 "Y"일 경우에만 진행.
        # 기본값: Y
        enable_graph = os.getenv("ENABLE_GRAPH_ANALYSIS", "Y").upper()
        
        # 환경변수가 "ASK"로 설정된 경우 사용자에게 확인
        if enable_graph == "ASK":
            user_input = input("\n그래프 객체 추출 및 연관 분석을 진행하시겠습니까? (Y/n): ").strip().upper()
            enable_graph = "N" if user_input == "N" else "Y"
        
        if enable_graph != "N":
            logger.info("그래프 객체 추출 및 연관 분석을 시작하도록 코드를 구성하세요...")
        else:
            logger.info("그래프 분석을 건너뜁니다. 벡터 검색만 사용합니다...")

        ### "content_list" 및 "content_based_doc_id"를 활용하여 이후 쿼리 수행 가능
        
        # "content_list"의 내용을 간단히 출력
        logger.info(f"\nParsed content blocks: {len(content_list)}")
        for i, item in enumerate(content_list[:5], 1):
            if isinstance(item, dict):
                content_type = item.get("type", "unknown")
                logger.info(f"  {i}. Type: {content_type}, Keys: {list(item.keys())}")
            else:
                logger.info(f"  {i}. Non-dict item: {str(item)[:100]}...")
        
    
        ### 텍스트와 멀티모달 컨텐츠 분리
        # from raganything.utils import separate_content
        text_content, augmented_content_list, augmented_multimodal_items = separate_content(content_list)
        
        logger.info(f"\nSeparated text content length: {len(text_content)} characters")
        
        ### 직접 멀티 모달 프로세싱
        # await rag._ensure_lightrag_initialized()
        
        # lightrag = rag.lightrag

        # LightRAG 인스턴스 직접 초기화
        from lightrag import LightRAG
        from raganything.modalprocessors import ImageModalProcessor, TableModalProcessor
        lightrag = LightRAG(
            working_dir="./rag_storage",
            llm_model_func=llm_model_func,
            embedding_func=embedding_func
        )
        # 엔터티 그래프를 구축하지 않으면 스토리지 초기화 불필요
        # await lightrag.initialize_storages()
        
        # 이미지 처리
        # 참조 AWS 블로그:
        #   1) https://aws.amazon.com/ko/blogs/tech/amazon-bedrock-multi-modal-document-rag/
        #   2) https://github.com/aws-samples/aws-ai-ml-workshop-kr/blob/9782bcc083e72693cc1b26aa81b2201bb3d3b07c/genai/aws-gen-ai-kr/20_applications/02_qa_chatbot/01_preprocess_docs/05_0_load_complex_pdf_kr_opensearch.ipynb
        # 위 블로그에서도 이미지와 테이블을 LLM으로 Summarize한 후 텍스트로 변환하여 벡터 스토어에 독립적으로 저장하는 방식을 사용
        # 즉, 텍스트 블록에 굳이 이미지를 삽입하지 않아도 되는 이유가, 만약 텍스트 블록에 머지한 후에 청킹을 수행하면
        # 해당 이미지나 테이블 요약 내용이 중간에 단절될 수가 있기 때문
        
        # 이미지 캡션 생성을 위한 단순 함수 (messages 파라미터를 그대로 전달)
        async def image_caption_func(prompt, system_prompt=None, history_messages=[], image_data=None, messages=None, **kwargs):
            """
            이미지 캡션 생성 함수
            ImageModalProcessor가 전달하는 messages를 그대로 사용
            """
            # Add language instruction
            lang_instruction = f"Please respond in {lang}." if lang else ""
            
            if messages:
                # Inject language instruction into messages
                enhanced_messages = messages.copy() if messages else []
                if lang_instruction and enhanced_messages:
                    # Add language instruction to the first user message or as system message
                    if enhanced_messages and enhanced_messages[0].get("role") == "system":
                        enhanced_messages[0]["content"] = f"{enhanced_messages[0]['content']}\n\n{lang_instruction}"
                    elif enhanced_messages:
                        # Insert system message at the beginning
                        enhanced_messages.insert(0, {"role": "system", "content": lang_instruction})
                
                # ImageModalProcessor가 구성한 messages를 그대로 전달
                return await bedrock_complete_if_cache(
                    "global.anthropic.claude-haiku-4-5-20251001-v1:0",
                    "",  # prompt는 이미 messages에 포함됨
                    system_prompt=None,
                    history_messages=[],
                    messages=enhanced_messages,
                    **kwargs,
                )
            else:
                # Fallback: 기본 처리
                return await llm_model_func(prompt, system_prompt, history_messages, **kwargs)        
        
        logger.info("\nProcessing multimodal items individually:")
        
        from genai_core.chunking.chunkers.ragx_bedrock import vision_model_func as bedrock_vision_model_func
        image_processor = ImageModalProcessor(
            lightrag=lightrag,
            modal_caption_func=lambda *args, **kwargs: bedrock_vision_model_func(
                *args,
                lang=lang,
                **kwargs
            )
        )
        
        # TODO:
        # 1. "img_path" 경로의 이미지를 S3에 저장
        
        ### 이미지 처리
        # 위에서 얻어진 augmented_multimodal_items에서 "type"이 "image"인 항목 선별
        image_items = [item for item in augmented_multimodal_items if item.get("type") == "image"]
        logger.info(f"\nProcessing {len(image_items)} image items in parallel:")

        # 모든 이미지 항목을 병렬로 처리
        from genai_core.chunking.chunkers.ragx_chunker import summarize_single_image, summarize_single_table
        image_tasks = [
            summarize_single_image(image_processor, idx, image_item)
            for idx, image_item in enumerate(image_items, 1)
        ]
        image_summaries = await asyncio.gather(*image_tasks)
        
        # Log the image processing results
        for idx, result in enumerate(image_summaries, 1):
            logger.info(f"Image item {idx} processing result: {result}")

        # Create lookup map: img_path -> AI summary
        image_summary_map = {}
        for description, metadata in image_summaries:
            img_path = metadata.get('img_path')
            if img_path and description:
                image_summary_map[img_path] = description

        logger.info(f"🏞️ Created image summary map with {len(image_summary_map)} entries")

        ### 테이블 처리
        from genai_core.chunking.chunkers.ragx_bedrock import llm_model_func as bedrock_llm_model_func
        table_processor = TableModalProcessor(
            lightrag=lightrag,
            # modal_caption_func=bedrock_llm_model_func
            modal_caption_func=lambda *args, **kwargs: bedrock_llm_model_func(
                *args,
                lang=lang,
                **kwargs
            )            
        )
        table_items = [item for item in augmented_multimodal_items if item.get("type") == "table"]
        logger.info(f"\nProcessing {len(table_items)} table items in parallel:")

        # 모든 테이블 항목을 병렬로 처리
        table_tasks = [
            summarize_single_table(table_processor, idx, table_item)
            for idx, table_item in enumerate(table_items, 1)
        ]
        table_summaries = await asyncio.gather(*table_tasks)
        
        # Log the table processing results
        for idx, result in enumerate(table_summaries, 1):
            logger.info(f"Table item {idx} processing result: {result}")
        
        # Markdown 청킹 처리 - 실제 배치 청킹 로직에서는 사용되지 않고 아래의 RAW JSON 청킹이 사용됨
        # 마크다운 파일 경로 구성
        file_base_name = Path(file_path).stem  # 확장자 제외한 파일명
        markdown_file_path = os.path.join(
            output_dir, 
            file_base_name, 
            parse_method, 
            f"{file_base_name}.md"
        )
        
        # 청킹 함수 호출
        final_chunks = chunk_markdown_content(
            markdown_file_path=markdown_file_path,
            chunk_size=1000,
            chunk_overlap=100
        )
        
        # TODO: final_chunks를 벡터 DB에 저장하거나 추가 처리
        if final_chunks:
            logger.info(f"\nMarkdown chunks ready for further processing: {len(final_chunks)} chunks")
    
    
        ### RAW JSON을 직접 사용하여 청킹
        # raw_chunks = build_chunks_from_json(content_list, content_based_doc_id, output_dir_to_parse=output_dir)
        # raw_chunks = build_chunks_from_json(content_list, content_based_doc_id)
        augmented_chunks = build_chunks_from_json(
            augmented_content_list,
            content_based_doc_id,
            4000,
            300,
            image_summary_map=image_summary_map
        )

        # 이미지 및 테이블 분석 결과를 청크로 변환하여 추가
        multimodal_chunks = build_chunks_from_multimodal_summaries(
            image_summaries=image_summaries,
            table_summaries=table_summaries,
            doc_id=content_based_doc_id
        )

        # 텍스트 청크와 멀티모달 청크 결합
        augmented_chunks.extend(multimodal_chunks)

        logger.info(f"📌 Built {len(augmented_chunks)} chunks directly from raw JSON content (including {len(multimodal_chunks)} multimodal chunks).")
        for i, chunk in enumerate(augmented_chunks, 1):
            logger.info(f"♒️ Chunk {i}:")
            logger.info(f"\t 🔢 Chunk text length: {len(chunk.text)} characters")
            logger.info(f"\t 📝 Chunk text: {chunk.text}")
            logger.info(f"\t ℹ️ Metadata: {chunk.metadata}")
        
        # Print each chunk for investigation.
        # for i, chunk in enumerate(augmented_chunks, 1):
        #     logger.info(f"\n=== RAW Chunk {i} ===")
        #     logger.info(f"\n{chunk}")

    except Exception as e:
        logger.error(f"Error processing with RAG: {str(e)}")
        import traceback

        logger.error(traceback.format_exc())
    finally:
        logger.info("RAG processing completed.")
        # await lightrag.finalize_storages()
        # [Bug]: Warning: Failed to finalize RAGAnything storages: There is no current event loop in thread 'MainThread'. #135
        # https://github.com/HKUDS/RAG-Anything/issues/135
        await rag.finalize_storages()


def main():
    """Main function to run the example"""
    parser = argparse.ArgumentParser(description="MinerU RAG Example")
    parser.add_argument("file_path", help="Path to the document to process")
    parser.add_argument(
        "--working_dir", "-w", default="./rag_storage", help="Working directory path"
    )
    parser.add_argument(
        "--output", "-o", default="./outputs", help="Output directory path"
    )
    parser.add_argument(
        "--parser",
        default=os.getenv("PARSER", "mineru"),
        help="Optional base URL for API",
    )
    parser.add_argument(
        "--lang",
        default=os.getenv("TARGET_LANG", "korean"),
        help="Language for document processing (default: korean)",
    )
    parser.add_argument(
        "--parse_method",
        "-m",
        choices=["auto", "txt", "ocr"],
        default="auto",
        help="Parsing method: auto, txt, or ocr (default: auto)",
    )
    parser.add_argument(
        "--start_page",
        type=int,
        default=None,
        help="Starting page number (0-based) for parsing",
    )
    parser.add_argument(
        "--end_page",
        type=int,
        default=None,
        help="Ending page number (0-based) for parsing",
    )
    parser.add_argument(
        "--device",
        default=None,
        help="Device to use for processing (default: None as cpu). Other options: cpu, cuda, cuda:0, npm, mps"
    )

    args = parser.parse_args()

    # Create output directory if specified
    if args.output:
        os.makedirs(args.output, exist_ok=True)

    # Process with RAG
    asyncio.run(
        process_with_rag(
            args.file_path,
            args.output,
            args.working_dir,
            args.parser,
            args.lang,
            args.parse_method,
            args.start_page,
            args.end_page,
            args.device
        )
    )


if __name__ == "__main__":
    # Configure logging first
    configure_logging()    

    # MINERU_LOG_LEVEL 환경변수 확인
    mineru_log_level = os.getenv("MINERU_LOG_LEVEL", "INFO").upper()
    logger.info(f"MINERU_LOG_LEVEL: {mineru_log_level}")

    # Docker로 실행 시 출력을 위한 출력 버퍼링 해제
    print("RAGAnything Example", flush=True)
    print("=" * 30, flush=True)
    print("Processing document with multimodal RAG pipeline", flush=True)
    print("=" * 30, flush=True)

    # 파싱 작업이 비동기로 수행되므로 Graceful 종료를 위한 이벤트 루프 설정
    # try:
    #     loop = asyncio.get_event_loop()
    # except RuntimeError:
    #     loop = asyncio.new_event_loop()
    #     asyncio.set_event_loop(loop)

    main()
