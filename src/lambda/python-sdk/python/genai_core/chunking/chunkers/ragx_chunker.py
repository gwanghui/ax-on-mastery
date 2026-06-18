"""
Utility functions for RAG-X chunking strategy.
"""
import asyncio
import base64
import logging
import os
import re
from dataclasses import dataclass
from io import BytesIO
from typing import List, Dict, Any, Tuple, Union
from PIL import Image
from bs4 import BeautifulSoup

from raganything.modalprocessors import ImageModalProcessor, TableModalProcessor

logger = logging.getLogger(__name__)

# Configuration constants
# MAX_CHARS = 4000
# OVERLAP_CHARS = 300
HEADER_LEVELS = {1, 2}  # text_level==1 을 섹션 헤더로 사용

@dataclass
class Chunk:
    text: str
    metadata: Dict[str, Any]


def separate_content_stream(content_list: List[Dict[str, Any]], header_levels: set = None):
    """
    Generator version: Stream augmented content items one by one.

    Yields augmented items with metadata including:
    - item_idx: Index in the original list
    - section_text: Current section header text
    - section_item_idx: Index of the current section header
    - is_multimodal: Boolean indicating if item is multimodal (not text)
    - text_for_merge: Text content for merging (empty for multimodal items)

    Args:
        content_list: Content list from MinerU parsing
        header_levels: Set of header levels to consider (default: {1, 2})

    Yields:
        Dict[str, Any]: Augmented item with additional metadata
    """
    if header_levels is None:
        header_levels = HEADER_LEVELS

    # Track the most recent section header
    current_section_text = None
    current_section_item_idx = None

    for idx, item in enumerate(content_list):
        content_type = item.get("type", "text")
        is_multimodal = content_type != "text"

        # Update section tracking if this is a header
        if content_type == "text":
            text_level = item.get("text_level")
            if text_level in header_levels:
                current_section_text = item.get("text", "")
                current_section_item_idx = idx

        # Get text for merging (only for text items)
        text_for_merge = ""
        if content_type == "text":
            text = item.get("text", "")
            if text.strip():
                text_for_merge = text

        # Create augmented item with all metadata
        augmented_item = {
            **item,
            "item_idx": idx,
            "section_text": current_section_text or "",
            "section_item_idx": current_section_item_idx or 0,
            "is_multimodal": is_multimodal,
            "text_for_merge": text_for_merge
        }

        yield augmented_item


def separate_content(
    content_list: List[Dict[str, Any]],
    header_levels: set = None
) -> Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Separate text content and multimodal content.

    This function now uses the separate_content_stream generator internally
    for better memory efficiency.

    Args:
        content_list: Content list from MinerU parsing
        header_levels: Set of header levels to consider (default: {1, 2})

    Returns:
        (text_content, augmented_content_list, augmented_multimodal_items):
        - text_content: Pure text content merged
        - augmented_content_list: Content list with item_idx added
        - augmented_multimodal_items: Multimodal items with section_text and section_item_idx added
    """
    text_parts = []
    augmented_content_list = []
    augmented_multimodal_items = []

    # Use the generator to process items
    for augmented_item in separate_content_stream(content_list, header_levels=header_levels):
        # Add to full list
        augmented_content_list.append(augmented_item)

        # Collect text for merging
        text_for_merge = augmented_item.get("text_for_merge", "")
        if text_for_merge:
            text_parts.append(text_for_merge)

        # Add to multimodal list if applicable
        if augmented_item.get("is_multimodal", False):
            # Create clean multimodal item without generator-specific fields
            multimodal_item = {
                k: v for k, v in augmented_item.items()
                if k not in ("is_multimodal", "text_for_merge")
            }
            augmented_multimodal_items.append(multimodal_item)

    # Merge all text content
    text_content = "\n\n".join(text_parts)

    logger.info("Content separation complete:")
    logger.info(f"  - Text content length: {len(text_content)} characters")
    logger.info(f"  - Multimodal items count: {len(augmented_multimodal_items)}")

    # Count multimodal types
    modal_types = {}
    for item in augmented_multimodal_items:
        modal_type = item.get("type", "unknown")
        modal_types[modal_type] = modal_types.get(modal_type, 0) + 1

    if modal_types:
        logger.info(f"  - Multimodal type distribution: {modal_types}")

    return text_content, augmented_content_list, augmented_multimodal_items

def convert_image_to_base64(
    img_path: str,
    max_width: int = None,
    max_height: int = None,
    quality: int = None
) -> Tuple[str, Tuple[int, int], Tuple[int, int]]:
    """
    Process an image file by resizing and converting to base64 encoded JPEG.

    Args:
        img_path: Path to the image file
        max_width: Maximum width for resizing (default: from env METADATA_IMAGE_MAX_WIDTH or 640)
        max_height: Maximum height for resizing (default: from env METADATA_IMAGE_MAX_HEIGHT or 640)
        quality: JPEG quality (default: from env METADATA_IMAGE_QUALITY or 85)

    Returns:
        Tuple containing:
        - image_base64: Base64 encoded JPEG image
        - original_size: Original image size (width, height)
        - resized_size: Resized image size (width, height)

    Raises:
        FileNotFoundError: If the image file does not exist
        Exception: If image processing fails
    """
    if not os.path.exists(img_path):
        raise FileNotFoundError(f"Image file not found: {img_path}")

    # Get configuration from environment variables or use defaults
    if max_width is None:
        max_width = int(os.getenv("METADATA_IMAGE_MAX_WIDTH", "640"))
    if max_height is None:
        max_height = int(os.getenv("METADATA_IMAGE_MAX_HEIGHT", "640"))
    if quality is None:
        quality = int(os.getenv("METADATA_IMAGE_QUALITY", "85"))

    # Open and process the image
    with Image.open(img_path) as img:
        original_size = img.size
        logger.info(f"Original image size: {original_size}")

        # Resize image while maintaining aspect ratio
        img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
        resized_size = img.size
        logger.info(f"Resized image size: {resized_size}")

        # Convert to RGB (handle RGBA, LA, P modes)
        if img.mode in ('RGBA', 'LA', 'P'):
            # Convert transparent background to white
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')

        # Compress image to JPEG using BytesIO
        buffer = BytesIO()
        img.save(buffer, format='JPEG', quality=quality, optimize=True)
        image_bytes = buffer.getvalue()

        # Base64 encode
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')

    logger.info(f"Image base64 encoded successfully (original: {len(image_bytes)} bytes, base64: {len(image_base64)} chars)")

    return image_base64, original_size, resized_size

async def summarize_single_image(image_processor: ImageModalProcessor, idx: int, image_item: dict):
    logger.info(f"🏞️ RagXChunkingStrategy: Processing image item {idx}: img_path = {image_item.get('img_path', 'N/A')}...")
    
    # 그래프 객체 추출없이 이미지 요약만 수행
    image_process_result = await image_processor.generate_description_only(
        modal_content=image_item,
        content_type="image",
    )

    # image_process_result는 tuple (description, metadata) 형태
    description, metadata = image_process_result
    img_path = image_item.get('img_path')
    metadata['img_path'] = img_path
    metadata['page_idx'] = image_item.get('page_idx', -1)
    metadata['item_idx'] = image_item.get('item_idx', -1)
    metadata['section_text'] = image_item.get('section_text', '')
    metadata['section_item_idx'] = image_item.get('section_item_idx', 0)    # 참조 섹션 인덱스는 기본값을 0으로 설정

    # 이미지 파일을 리사이즈한 후 base64로 인코딩하여 결과에 추가
    if img_path and os.path.exists(img_path):
        try:
            # 이미지 파일을 Base64로 변환
            image_base64, original_size, resized_size = convert_image_to_base64(img_path)
            
            # metadata에 image_base64, original_size, resized_size 추가
            metadata['image_base64'] = image_base64
            metadata['original_image_size'] = original_size
            metadata['resized_image_size'] = resized_size
        except Exception as e:
            logger.error(f"🏞️ RagXChunkingStrategy: Error processing image at {img_path}: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
    else:
        logger.warning(f"🏞️ RagXChunkingStrategy: Image file not found or invalid at: {img_path}")

    image_process_result = (description, metadata)
    logger.info(f"✅ RagXChunkingStrategy: Image item {idx} processing complete. Page idx: {metadata['page_idx']}, Item idx: {metadata['item_idx']}")
    logger.debug(f"🏞️ RagXChunkingStrategy: Image process Result: {image_process_result}")
    return image_process_result

# 병렬 처리 구현 방식:
# - nest_asyncio 사용을 고려했으나, 해당 패키지는 1년 이상 아카이브 상태이며
#   Python 3.12+ 호환성 문제가 있음 (loop_factory 파라미터 미지원 등)
# - 따라서 ThreadPoolExecutor를 사용한 스레드 기반 병렬 처리를 적용
# - asyncio.run()으로 각 비동기 함수를 독립적인 이벤트 루프에서 실행
def summarize_single_image_sync(image_processor: ImageModalProcessor, idx: int, image_item: dict):
    """동기 래퍼: 비동기 이미지 처리를 새로운 이벤트 루프에서 실행"""
    async def _process():
        return await summarize_single_image(image_processor, idx, image_item)
    return asyncio.run(_process())

async def summarize_single_table(table_processor: TableModalProcessor, idx: int, table_item: dict):
    logger.info(f"📋 RagXChunkingStrategy: Processing table item {idx}...")
    table_process_result = await table_processor.generate_description_only(
        modal_content=table_item,
        content_type="table",
    )

    # table_process_result는 tuple (description, metadata) 형태
    description, metadata = table_process_result

    metadata['page_idx'] = table_item.get('page_idx', -1)
    metadata['item_idx'] = table_item.get('item_idx', -1)
    metadata['section_text'] = table_item.get('section_text', '')
    metadata['section_item_idx'] = table_item.get('section_item_idx', 0)    # 참조 섹션 인덱스는 기본값을 0으로 설정
    
    # table_body를 메타데이터에 추가
    table_body = table_item.get('table_body', '')
    if table_body:
        metadata['table_body'] = table_body
    table_process_result = (description, metadata)
    logger.info(f"✅ RagXChunkingStrategy: Table item {idx} processing complete. Page idx: {metadata['page_idx']}, Item idx: {metadata['item_idx']}")
    logger.debug(f"📋 RagXChunkingStrategy: Table process Result: {table_process_result}")
    return table_process_result

def summarize_single_table_sync(table_processor: TableModalProcessor, idx: int, table_item: dict):
    """동기 래퍼: 비동기 테이블 처리를 새로운 이벤트 루프에서 실행"""
    async def _process():
        return await summarize_single_table(table_processor, idx, table_item)
    return asyncio.run(_process())

async def correct_single_text_with_llm(idx: int, text_item: dict, lang: str, llm_func) -> str:
    """
    OCR 텍스트 후보정을 위한 비동기 함수.

    Args:
        idx: 텍스트 항목 인덱스
        text_item: 텍스트 항목 딕셔너리 (type, text, page_idx 등 포함)
        lang: 언어 설정 (korean, english 등)
        llm_func: LLM 호출 함수 (llm_model_func)

    Returns:
        보정된 텍스트 문자열
    """
    original_text = text_item.get('text', '')

    # 빈 텍스트나 너무 짧은 텍스트는 보정하지 않음
    if not original_text or len(original_text.strip()) < 3:
        logger.debug(f"🔤 Skipping OCR correction for text item {idx} (too short or empty)")
        return original_text

    logger.info(f"🔤 RagXChunkingStrategy: Correcting OCR text item {idx}...")

    # OCR 후보정 시스템 프롬프트
    system_prompt = """You are an OCR text correction specialist. Your task is to identify and correct OCR misrecognition errors in the given text while preserving the original meaning and structure.

Important guidelines:
- Only fix obvious OCR errors, do not rephrase or modify the content
- Preserve the original structure including paragraphs, line breaks, and formatting
- Focus on common OCR patterns (0/O, 1/l, 8/B, 5/S confusion)
- If unsure, keep the original text unchanged"""

    # OCR 후보정 사용자 프롬프트
    if lang == "korean":
        user_prompt = f"""다음 OCR 텍스트에서 오인식 오류를 교정해주세요. 특히 다음 패턴에 주의하세요:
- '0' (숫자 영)과 'O' (대문자 오) 혼동
- '1' (숫자 일)과 'l' (소문자 엘) 혼동
- '8' (숫자 팔)과 'B' (대문자 비) 혼동
- '5' (숫자 오)와 'S' (대문자 에스) 혼동

[교정할 텍스트]
{original_text}

오직 교정된 텍스트만 반환하고, 설명이나 추가 형식 없이 출력하세요."""
    else:
        user_prompt = f"""Please correct OCR misrecognition errors in the following text. Focus on these common patterns:
- '0' (zero) and 'O' (capital O) confusion
- '1' (one) and 'l' (lowercase L) confusion
- '8' (eight) and 'B' (capital B) confusion
- '5' (five) and 'S' (capital S) confusion

[Text to Correct]
{original_text}

Return ONLY the corrected text without any explanation or additional formatting."""

    try:
        # LLM 호출하여 텍스트 보정
        corrected_text = await llm_func(
            prompt=user_prompt,
            system_prompt=system_prompt,
            lang=lang
        )

        # 결과 검증
        if not corrected_text or not corrected_text.strip():
            logger.warning(f"⚠️ OCR correction returned empty result for item {idx}, using original text")
            return original_text

        # 보정된 텍스트가 원본과 너무 많이 다르면 원본 사용 (hallucination 방지)
        # 길이가 2배 이상 차이나거나 절반 이하로 줄어들면 의심
        original_len = len(original_text)
        corrected_len = len(corrected_text)
        if corrected_len > original_len * 2 or corrected_len < original_len * 0.5:
            logger.warning(f"⚠️ OCR correction result length differs significantly for item {idx} "
                         f"(original: {original_len}, corrected: {corrected_len}), using original text")
            return original_text

        logger.info(f"✅ RagXChunkingStrategy: OCR correction complete for text item {idx}")
        logger.debug(f"🔤 Original: {original_text[:100]}...")
        logger.debug(f"🔤 Corrected: {corrected_text[:100]}...")

        return corrected_text

    except Exception as e:
        logger.error(f"❌ Error correcting OCR text for item {idx}: {e}")
        logger.error(f"Falling back to original text")
        return original_text

def correct_single_text_sync(idx: int, text_item: dict, lang: str, llm_func) -> str:
    """동기 래퍼: 비동기 OCR 텍스트 후보정을 새로운 이벤트 루프에서 실행"""
    async def _process():
        return await correct_single_text_with_llm(idx, text_item, lang, llm_func)
    return asyncio.run(_process())

def is_section_header(item: Dict[str, Any], header_levels: set = None) -> bool:
    """
    Check if item is a section header.

    Args:
        item: Content item to check
        header_levels: Set of header levels to consider (default: {1, 2})

    Returns:
        True if item is a section header
    """
    if header_levels is None:
        header_levels = HEADER_LEVELS
    return item.get("type") == "text" and item.get("text_level") in header_levels


def should_skip_section_split(
    section_blocks: List[Dict[str, Any]],
    current_item: Dict[str, Any],
    next_item: Dict[str, Any],
    header_levels: set
) -> bool:
    """
    섹션 분할을 건너뛸지 판단.

    다음 경우에 True 반환 (분할 건너뜀):
    1. 현재 섹션에 실질적인 텍스트 콘텐츠가 없음 (헤더만 있음)
    2. 다음 아이템이 현재 아이템의 하위 섹션임

    Args:
        section_blocks: 현재 섹션의 블록들
        current_item: 현재 섹션 헤더 아이템
        next_item: 다음 아이템 (None일 수 있음)
        header_levels: 헤더 레벨 집합

    Returns:
        True if split should be skipped
    """
    # Check 1: 현재 섹션에 실질적인 콘텐츠가 있는가?
    # section_blocks가 비어있거나 헤더만 있으면 작은 섹션
    has_substantial_content = False
    for block in section_blocks:
        content_type = block.get("content_type", "text")
        # section_header가 아닌 실제 텍스트/테이블/이미지 콘텐츠가 있는지 확인
        if content_type != "section_header":
            has_substantial_content = True
            break

    if not has_substantial_content:
        # 콘텐츠 없음 → 분할 건너뜀
        logger.debug(f"Skipping section split: no substantial content in current section")
        return True

    # Check 2: 다음 아이템이 하위 섹션인가?
    if next_item is None:
        return False

    # 다음 아이템이 섹션 헤더인지 확인
    if not is_section_header(next_item, header_levels=header_levels):
        return False

    # 현재와 다음의 text_level 비교
    current_level = current_item.get("text_level")
    next_level = next_item.get("text_level")

    if current_level is None or next_level is None:
        return False

    # 다음 레벨이 더 낮은 레벨 (숫자가 큼)이면 하위 섹션
    # 예: current_level=1, next_level=2 → True (하위 섹션)
    if next_level > current_level:
        logger.debug(f"Skipping section split: next item is subsection (current_level={current_level}, next_level={next_level})")
        return True

    return False


def normalize_text(s: str) -> str:
    """Normalize text by removing excessive whitespace and special characters."""
    s = s.replace("\u00a0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def join_caption(caption: Union[str, List[str], None]) -> str:
    """
    Normalize caption which can be a string, list of strings, or None.
    MinerU can return caption as a list.
    """
    if not caption:
        return ""
    if isinstance(caption, str):
        return normalize_text(caption)
    if isinstance(caption, list):
        return normalize_text("\n".join([c for c in caption if c]))
    return ""


def html_table_to_text(html: str) -> str:
    """
    Convert HTML table to text representation.
    Simple conversion: serialize cell texts with tabs/newlines.
    """
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for tr in soup.find_all("tr"):
        cells = [normalize_text(td.get_text(" ", strip=True)) for td in tr.find_all(["td", "th"])]
        if cells:
            rows.append(" | ".join(cells))
    return "\n".join(rows).strip()


def pack_blocks_into_chunks_stream(
    blocks: List[Dict[str, Any]],
    base_metadata: Dict[str, Any],
    chunk_size: int,
    chunk_overlap: int
):
    """
    Generator version: Stream chunks as they are created from content blocks.

    Yields chunks immediately when they reach the size limit, providing
    better memory efficiency for large documents.

    Args:
        blocks: List of content blocks to pack
        base_metadata: Base metadata to include in all chunks
        chunk_size: Maximum size of each chunk in characters
        chunk_overlap: Number of characters to overlap between chunks

    Yields:
        Chunk: Individual chunk objects as they are created
    """
    buf = ""
    buf_metadata = dict(base_metadata)
    start_page = None
    end_page = None
    source_item_idxs = []
    content_type = None
    item_idx = None
    section_text = None
    section_item_idx = None

    def create_chunk():
        """Create and return a chunk from current buffer, or None if buffer is empty"""
        nonlocal buf, start_page, end_page, source_item_idxs, content_type, item_idx, section_text, section_item_idx

        if not buf.strip():
            return None

        chunk = Chunk(
            text=normalize_text(buf),
            metadata={
                **buf_metadata,
                "page_start": start_page,
                "page_end": end_page,
                "source_item_idxs": source_item_idxs[:],
                "content_type": content_type or "text",
                "item_idx": item_idx,
                "section_text": section_text,
                "section_item_idx": section_item_idx,
            },
        )

        # Reset/update buffer for overlap
        if chunk_overlap > 0 and len(buf) > chunk_overlap:
            buf = buf[-chunk_overlap:]
            # Keep last 3 item indices for tracking
            source_item_idxs = source_item_idxs[-3:]
            # Overlap portion is from end of previous chunk, so maintain metadata
            # Set start_page to end_page to indicate overlap starts from that page
            start_page = end_page
            # end_page, item_idx, section_text, section_item_idx are maintained
        else:
            # Buffer is too small for overlap, completely reset
            buf = ""
            source_item_idxs = []
            start_page = None
            end_page = None
            item_idx = None
            section_text = None
            section_item_idx = None
            # Note: Metadata will be reassigned from the next block in the main loop
            # when buffer is empty or after flush

        return chunk

    for b in blocks:
        # 아래에서 파싱 결과의 메타데이터를 선별할 수 있음
        page_raw = b.get("page_idx")
        # Ensure page is an integer or None
        page = None
        if page_raw is not None:
            try:
                page = int(page_raw) if not isinstance(page_raw, int) else page_raw
            except (ValueError, TypeError):
                logger.warning(f"Invalid page_idx value: {page_raw}, setting to None")
                page = None

        idx = b.get("_idx")
        # Extract block metadata into temporary variables
        content_type_from_block = b.get("content_type", "text")
        item_idx_from_block = b.get("item_idx", -1)
        section_text_from_block = b.get("section_text", "")
        section_item_idx_from_block = b.get("section_item_idx", 0) # 참조 섹션 인덱스는 기본값을 0으로 설정

        piece = b["content"]
        # Add new page marker (hint for page-aware search)
        piece = f"{piece}\n"

        # Update page tracking (first block sets start_page, every block updates end_page)
        if start_page is None and page is not None:
            start_page = page
        if page is not None:
            end_page = page
        source_item_idxs.append(idx)

        # ===== Metadata assignment BEFORE flush (for section context) =====
        # section_text, section_item_idx: Only set when None to maintain section context
        if section_text is None:
            section_text = section_text_from_block
        if section_item_idx is None:
            section_item_idx = section_item_idx_from_block

        # content_type: Update for every block
        content_type = content_type_from_block
        # ==================================================================

        # Check if flush needed BEFORE adding piece
        if len(buf) + len(piece) > chunk_size:
            chunk = create_chunk()
            if chunk:
                yield chunk
            # After flush, restore current block's page info (it was already consumed above)
            start_page = page
            end_page = page

        buf += piece

        # ===== Update metadata AFTER adding to buffer =====
        # item_idx: Always update to track the LAST block in chunk
        item_idx = item_idx_from_block

        # section_item_idx: Only update when None to maintain section context
        # This handles the case when buffer was reset after flush
        if section_item_idx is None:
            section_item_idx = section_item_idx_from_block
        # ===================================================

        # Check if flush needed AFTER adding piece
        if len(buf) >= chunk_size:
            chunk = create_chunk()
            if chunk:
                yield chunk
            # After flush, reset metadata for next buffer
            content_type = None
            item_idx = None
            section_text = None
            section_item_idx = None
            # Pages will be set by next block

    # 마지막 남은 버퍼 처리
    chunk = create_chunk()
    if chunk:
        yield chunk


def pack_blocks_into_chunks(
    blocks: List[Dict[str, Any]],
    base_metadata: Dict[str, Any],
    chunk_size: int,
    chunk_overlap: int
) -> List[Chunk]:
    """
    Pack content blocks into chunks with size constraints and overlap.

    This function now uses the pack_blocks_into_chunks_stream generator internally
    for better memory efficiency.

    Args:
        blocks: List of content blocks to pack
        base_metadata: Base metadata to include in all chunks
        chunk_size: Maximum size of each chunk in characters
        chunk_overlap: Number of characters to overlap between chunks

    Returns:
        List of Chunk objects
    """
    # Use the generator to collect all chunks
    return list(pack_blocks_into_chunks_stream(blocks, base_metadata, chunk_size, chunk_overlap))

def build_chunks_from_json_stream(
    items: List[Dict[str, Any]],
    doc_id: str,
    chunk_size: int,
    chunk_overlap: int,
    header_levels: set = None,
    image_summary_map: Dict[str, str] = None,
    img_path_to_s3_url_map: Dict[str, str] = None  # (2026-01-07) KSH: /tmp 경로를 S3 URL로 매핑
):
    """
    Generator version: Stream chunks as they are created from parsed JSON content.

    Yields chunks section by section as items are processed, providing better
    memory efficiency for large documents.

    (Note) Different from multimodal chunking where each item forms a separate chunk,
    here text items are grouped by sections to form chunks.

    Args:
        items: List of parsed content items from document
        doc_id: Document ID
        chunk_size: Maximum size of each chunk in characters
        chunk_overlap: Number of characters to overlap between chunks
        header_levels: Set of header levels to consider (default: {1, 2})
        image_summary_map: Optional dict mapping img_path to AI-generated summaries

    Yields:
        Chunk: Individual chunk objects as they are created from each section
    """
    if header_levels is None:
        header_levels = HEADER_LEVELS

    # Add item index for tracking
    for i, it in enumerate(items):
        it["_idx"] = i

    current_section = "ROOT"
    section_blocks: List[Dict[str, Any]] = []

    def yield_section_chunks():
        """Yield all chunks from current section blocks"""
        if not section_blocks:
            return
        base_metadata = {"doc_id": doc_id, "section": current_section}
        # Use the generator version to yield chunks as they're created
        for chunk in pack_blocks_into_chunks_stream(section_blocks, base_metadata, chunk_size, chunk_overlap):
            yield chunk

    for idx, it in enumerate(items):
        t = it.get("type")

        # Detect section header
        if is_section_header(it, header_levels=header_levels):
            # Look-ahead: 다음 아이템 가져오기
            next_item = items[idx + 1] if idx + 1 < len(items) else None

            # Check if we should skip splitting
            # (이전 섹션이 작거나 다음이 하위 섹션인 경우)
            if should_skip_section_split(section_blocks, it, next_item, header_levels):
                # 분할하지 않고 현재 헤더를 section_blocks에 추가
                logger.debug(f"Skipping section split for small section or subsection following: {it.get('text', '')}")

                # 섹션은 논리적으로 변경 (청크 분할은 하지 않음)
                current_section = normalize_text(it.get("text", "")) or current_section

                # 현재 헤더를 일반 텍스트로 추가 (청크 분할은 하지 않음)
                section_blocks.append({
                    "_idx": it["_idx"],
                    "page_idx": it.get("page_idx"),
                    "content": normalize_text(it.get("text", "")),
                    "content_type": "text",  # section_header가 아닌 text로
                    "item_idx": it.get("item_idx", -1),
                    "section_text": current_section,  # 새로운 섹션 텍스트로 설정
                    "section_item_idx": it.get("section_item_idx", 0)
                })
                continue

            # 정상적인 섹션 전환: yield chunks from previous section
            yield from yield_section_chunks()
            section_blocks = []

            current_section = normalize_text(it.get("text", "")) or "ROOT"

            # Add Level 1, 2 headers (specified in HEADER_LEVELS) as first block of new section
            # to prevent header text from being omitted in the body
            section_blocks.append({
                "_idx": it["_idx"],
                "page_idx": it.get("page_idx"),
                "content": f"{current_section}",
                "content_type": "section_header",  # Will be displayed as "text" when merged with section blocks
                "item_idx": it.get("item_idx", -1),
                "section_text": current_section,
                "section_item_idx": it.get("section_item_idx", 0) # 참조 섹션 인덱스는 기본값을 0으로 설정
            })
            continue

        if t == "text":
            txt = normalize_text(it.get("text", ""))
            if txt:
                section_blocks.append({
                    "_idx": it["_idx"],
                    "page_idx": it.get("page_idx"),
                    "content": txt,
                    "content_type": "text",
                    "item_idx": it.get("item_idx", -1),
                    "section_text": current_section,
                    "section_item_idx": it.get("section_item_idx", 0) # 참조 섹션 인덱스는 기본값을 0으로 설정
                })

        elif t == "table":
            # Serialize table to text, treat table itself as one block
            body = it.get("table_body") or ""
            table_txt = html_table_to_text(body) if body else ""
            table_caption = join_caption(it.get("table_caption"))

            # Include caption above table using CAPTION tags
            combined = ""
            if table_caption:
                combined += f"[CAPTION]{table_caption}[/CAPTION]\n"
            if table_txt:
                combined += f"[TABLE]\n{table_txt}\n[/TABLE]"

            combined = normalize_text(combined)
            if combined:
                section_blocks.append({
                    "_idx": it["_idx"],
                    "page_idx": it.get("page_idx"),
                    "content": combined,
                    "content_type": "text",  # Table also processed as text -> handled separately by multimodal chunk generation
                    "item_idx": it.get("item_idx", -1),
                    "section_text": current_section,
                    "section_item_idx": it.get("section_item_idx", 0) # 참조 섹션 인덱스는 기본값을 0으로 설정
                })

        # IMAGE (markdown format: path + caption + AI summary)
        elif t == "image":
            img_path = it.get("img_path") or ""
            img_caption = join_caption(it.get("image_caption"))
            img_footnote = join_caption(it.get("image_footnote"))

            # (2026-01-07) KSH: /tmp 경로를 S3 URL로 대체
            display_path = img_path
            if img_path_to_s3_url_map and img_path in img_path_to_s3_url_map:
                display_path = img_path_to_s3_url_map[img_path]
                logger.debug(f"Replaced path with S3 URL: {img_path[:30]}... -> {display_path[:50]}...")

            # Markdown format:
            # ![](s3://bucket/workspace/doc/images/image.jpg)
            # caption
            # [IMAGE_SUMMARY: AI-generated description]
            parts = []
            if display_path:
                parts.append(f"![]({display_path})  ")
            if img_caption:
                parts.append(img_caption)
            if img_footnote:
                parts.append(f"_{img_footnote}_")

            # ADD: Append AI-generated summary if available
            if image_summary_map and img_path in image_summary_map:
                ai_summary = image_summary_map[img_path]
                parts.append(f"\n[IMAGE_SUMMARY: {ai_summary}]\n")
                logger.debug(f"Added AI summary for image: {img_path[:50]}...")

            img_md = normalize_text("\n".join(parts))
            if img_md:
                section_blocks.append({
                    "_idx": it["_idx"],
                    "page_idx": it.get("page_idx"),
                    "content": img_md,
                    "content_type": "text",  # Image also processed as text -> handled separately by multimodal chunk generation
                    "item_idx": it.get("item_idx", -1),
                    "section_text": current_section,
                    "section_item_idx": it.get("section_item_idx", 0) # 참조 섹션은 기본값을 0으로 설정
                })
        # Skip discarded items (handle separately according to policy)
        else:
            continue

    # Yield remaining chunks from last section
    yield from yield_section_chunks()


def build_chunks_from_json(
    items: List[Dict[str, Any]],
    doc_id: str,
    # output_dir_to_parse: str = None
    chunk_size: int,
    chunk_overlap: int,
    header_levels: set = None,
    image_summary_map: Dict[str, str] = None,
    img_path_to_s3_url_map: Dict[str, str] = None  # (2026-01-07) KSH: /tmp 경로를 S3 URL로 매핑
) -> List[Chunk]:
    """
    Build chunks directly from parsed JSON content.

    This function now uses the build_chunks_from_json_stream generator internally
    for better memory efficiency.

    (Note) Different from multimodal chunking where each item forms a separate chunk,
    here text items are grouped by sections to form chunks.
    Therefore, the logic for text merging and metadata composition is somewhat complex
    and may require refactoring in the future.

    파싱된 JSON에서 청크를 직접 생성합니다.
    (참고) 각 아이템이 별도의 청크로 구성되는 멀티모달 청킹과 달리, 텍스트 아이템들을 섹션 단위로 묶어 청크를 생성합니다.
    이에 따라 텍스트 머징 및 메타데이터 구성에 다소 복잡한 로직이 포함되어 있으며, 향후 리팩토링이 필요할 수 있습니다.

    Args:
        items: List of parsed content items from document
        doc_id: Document ID
        chunk_size: Maximum size of each chunk in characters
        chunk_overlap: Number of characters to overlap between chunks
        header_levels: Set of header levels to consider (default: {1, 2})
        image_summary_map: Optional dict mapping img_path to AI-generated summaries
        img_path_to_s3_url_map: Optional dict mapping /tmp paths to S3 URLs

    Returns:
        List[Chunk]: List of chunks with metadata
    """
    # Use the generator to collect all chunks
    return list(build_chunks_from_json_stream(
        items, doc_id, chunk_size, chunk_overlap,
        header_levels=header_levels,
        image_summary_map=image_summary_map,
        img_path_to_s3_url_map=img_path_to_s3_url_map  # (2026-01-07) KSH: S3 URL 매핑 전달
    ))

def build_chunks_from_multimodal_summaries_stream(
    image_summaries: List[tuple],
    table_summaries: List[tuple],
    doc_id: str,
    img_path_to_s3_url_map: dict = None,
):
    """
    Generator version: Stream chunks from multimodal analysis results.

    Yields chunks one by one as they are created from image and table results,
    providing better memory efficiency for documents with many multimodal items.

    Args:
        image_results: List[Tuple[str, Dict[str, Any]]] - Image analysis results
        table_results: List[Tuple[str, Dict[str, Any]]] - Table analysis results
        doc_id: Document ID
        img_path_to_s3_url_map: Mapping from local image path to S3 URI

    Yields:
        Chunk: Individual chunk objects for each multimodal item
    """
    s3_map = img_path_to_s3_url_map or {}

    # Process image results
    for idx, result in enumerate(image_summaries, 1):
        if not result or len(result) != 2:
            continue

        description, metadata = result

        # Construct text: description + metadata info
        text_parts = [f"[IMAGE_{idx}]"]

        if description:
            text_parts.append(normalize_text(description))

        # Extract entity_name, entity_type, summary from metadata
        entity_name = metadata.get("entity_name", "")
        entity_type = metadata.get("entity_type", "")
        summary = metadata.get("summary", "")

        if entity_name:
            text_parts.append(f"Entity Name: {entity_name}")
        if summary:
            text_parts.append(f"Summary: {normalize_text(summary)}")

        text_parts.append(f"[/IMAGE_{idx}]")

        # Resolve img_s3_uri from the upload mapping
        img_path = metadata.get("img_path")
        img_s3_uri = s3_map.get(img_path) if img_path else None

        # Create and yield chunk
        chunk_text = "\n".join(text_parts)
        chunk_metadata = {
            "doc_id": doc_id,
            "content_type": "image",
            "entity_type": entity_type,
            "entity_name": entity_name,
            "multimodal_index": idx,
            **metadata,  # Include all metadata
            "img_s3_uri": img_s3_uri,  # Override with resolved S3 URI
        }

        yield Chunk(text=chunk_text, metadata=chunk_metadata)

    # Process table results
    for idx, result in enumerate(table_summaries, 1):
        if not result or len(result) != 2:
            continue

        description, metadata = result

        # Construct text: description + metadata info
        text_parts = [f"[TABLE_{idx}]"]

        if description:
            text_parts.append(normalize_text(description))

        # Extract entity_name, entity_type, summary from metadata
        entity_name = metadata.get("entity_name", "")
        entity_type = metadata.get("entity_type", "")
        summary = metadata.get("summary", "")

        if entity_name:
            text_parts.append(f"Entity Name: {entity_name}")
        if summary:
            text_parts.append(f"Summary: {normalize_text(summary)}")

        text_parts.append(f"[/TABLE_{idx}]")

        # Create and yield chunk
        chunk_text = "\n".join(text_parts)
        chunk_metadata = {
            "doc_id": doc_id,
            "content_type": "table",
            "entity_type": entity_type,
            "entity_name": entity_name,
            "multimodal_index": idx,
            **metadata  # Include all metadata
        }

        yield Chunk(text=chunk_text, metadata=chunk_metadata)


def build_chunks_from_multimodal_summaries(
    image_summaries: List[tuple],
    table_summaries: List[tuple],
    doc_id: str,
    img_path_to_s3_url_map: dict = None,
) -> List[Chunk]:
    """
    Convert image and table analysis results into chunks.

    This function now uses the build_chunks_from_multimodal_results_stream generator
    internally for better memory efficiency.

    Args:
        image_results: List[Tuple[str, Dict[str, Any]]] - Image analysis results
        table_results: List[Tuple[str, Dict[str, Any]]] - Table analysis results
        doc_id: Document ID
        img_path_to_s3_url_map: Mapping from local image path to S3 URI

    Returns:
        List[Chunk]: Converted chunk list
    """
    # Use the generator to collect all chunks
    return list(build_chunks_from_multimodal_summaries_stream(
        image_summaries, table_summaries, doc_id,
        img_path_to_s3_url_map=img_path_to_s3_url_map,
    ))
