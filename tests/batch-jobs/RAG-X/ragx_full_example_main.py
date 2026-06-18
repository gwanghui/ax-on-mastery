#!/usr/bin/env python
"""
Example script demonstrating the integration of MinerU parser with RAGAnything

This example shows how to:
1. Process documents with RAGAnything using MinerU parser
2. Perform pure text queries using aquery() method
3. Perform multimodal queries with specific multimodal content using aquery_with_multimodal() method
4. Handle different types of multimodal content (tables, equations) in queries
"""

import os
import argparse
import asyncio
import logging
import logging.config
from pathlib import Path

# Add project root directory to Python path
import sys

# sys.path.append(str(Path(__file__).parent.parent))

from lightrag.llm.bedrock import bedrock_complete_if_cache, bedrock_embed
from lightrag.utils import EmbeddingFunc, logger, set_verbose_debug
from raganything import RAGAnything, RAGAnythingConfig

from dotenv import load_dotenv

load_dotenv(dotenv_path=".env", override=False)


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
            # Acquire language preference from kwargs.
            lang = kwargs.pop("lang", "korean")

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
            # Acquire language preference from kwargs.
            lang = kwargs.pop("lang", "korean")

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

                return bedrock_complete_if_cache(
                    # "us.anthropic.claude-sonnet-4-20250514-v1:0",
                    "global.anthropic.claude-haiku-4-5-20251001-v1:0",
                    "",
                    system_prompt=None,
                    history_messages=[],
                    messages=[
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
                    ],
                    **kwargs,
                )
            # Pure text format
            else:
                return llm_model_func(prompt, system_prompt, history_messages, lang=lang, **kwargs)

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
            llm_model_func=llm_model_func,
            vision_model_func=vision_model_func,
            embedding_func=embedding_func,
        )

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
        
        # content_list, content_based_doc_id = await rag.parse_document(
        #     file_path=file_path,
        #     output_dir=output_dir,
        #     display_stats=True,
        #     lang=lang,
        #     **parse_kwargs
        # )
        # # (2025-12-12) 문서 파싱 이후에 그래프 객체 추출 및 연관 분석 진행할 것인지를 묻고 "Y"일 경우에만 진행.
        # # 기본값: Y
        # enable_graph = os.getenv("ENABLE_GRAPH_ANALYSIS", "Y").upper()
        
        # # 환경변수가 "ASK"로 설정된 경우 사용자에게 확인
        # if enable_graph == "ASK":
        #     user_input = input("\n그래프 객체 추출 및 연관 분석을 진행하시겠습니까? (Y/n): ").strip().upper()
        #     enable_graph = "N" if user_input == "N" else "Y"
        
        # if enable_graph != "N":
        #     logger.info("그래프 객체 추출 및 연관 분석을 시작하도록 코드를 구성하세요...")
        # else:
        #     logger.info("그래프 분석을 건너뜁니다. 벡터 검색만 사용합니다...")

        # ### "content_list" 및 "content_based_doc_id"를 활용하여 이후 쿼리 수행 가능
        
        # # "content_list"의 내용을 간단히 출력
        # logger.info(f"\nParsed content blocks: {len(content_list)}")
        # for i, item in enumerate(content_list[:5], 1):
        #     if isinstance(item, dict):
        #         content_type = item.get("type", "unknown")
        #         logger.info(f"  {i}. Type: {content_type}, Keys: {list(item.keys())}")
        #     else:
        #         logger.info(f"  {i}. Non-dict item: {str(item)[:100]}...")
        
        await rag.process_document_complete(
            file_path=file_path, output_dir=output_dir, parse_method="auto",
            lang=lang,
            **parse_kwargs
        )

        # # Example queries - demonstrating different query approaches
        # logger.info("\nQuerying processed document:")

        # # 1. Pure text queries using aquery()
        # text_queries = [
        #     "What is the main content of the document?",
        #     "What are the key topics discussed?",
        # ]

        # for query in text_queries:
        #     logger.info(f"\n[Text Query]: {query}")
        #     result = await rag.aquery(query, mode="hybrid")
        #     logger.info(f"Answer: {result}")

        # # 2. Multimodal query with specific multimodal content using aquery_with_multimodal()
        # logger.info(
        #     "\n[Multimodal Query]: Analyzing performance data in context of document"
        # )
        # multimodal_result = await rag.aquery_with_multimodal(
        #     "Compare this performance data with any similar results mentioned in the document",
        #     multimodal_content=[
        #         {
        #             "type": "table",
        #             "table_data": """Method,Accuracy,Processing_Time
        #                         RAGAnything,95.2%,120ms
        #                         Traditional_RAG,87.3%,180ms
        #                         Baseline,82.1%,200ms""",
        #             "table_caption": "Performance comparison results",
        #         }
        #     ],
        #     mode="hybrid",
        # )
        # logger.info(f"Answer: {multimodal_result}")

        # # 3. Another multimodal query with equation content
        # logger.info("\n[Multimodal Query]: Mathematical formula analysis")
        # equation_result = await rag.aquery_with_multimodal(
        #     "Explain this formula and relate it to any mathematical concepts in the document",
        #     multimodal_content=[
        #         {
        #             "type": "equation",
        #             "latex": "F1 = 2 \\cdot \\frac{precision \\cdot recall}{precision + recall}",
        #             "equation_caption": "F1-score calculation formula",
        #         }
        #     ],
        #     mode="hybrid",
        # )
        # logger.info(f"Answer: {equation_result}")

    except Exception as e:
        logger.error(f"Error processing with RAG: {str(e)}")
        import traceback

        logger.error(traceback.format_exc())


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
