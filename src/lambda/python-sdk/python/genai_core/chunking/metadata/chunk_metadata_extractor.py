import json
import os
from typing import List
from genai_core import parameters
from aws_lambda_powertools import Logger

import genai_core
import genai_core.models

logger = Logger(__name__)

def mask(text, mask_char="*", first_n_chars=4):
    return text[:first_n_chars] + mask_char * (len(text) - first_n_chars)

class ChunkMetadataExtractor:
    """Google LangExtractor를 활용한 청크 메타데이터 추출기"""

    def __init__(self):
        try:
            import langextract as lx
            self.lx = lx
            self.setup_complete = True
            logger.info("✅ LangExtract initialized for metadata extraction")
        except ImportError:
            logger.warning("⚠️ LangExtract not installed - using fallback regex extraction")
            self.setup_complete = False

    def extract_chunk_metadata(self, chunks: List[str]) -> List[str]:
        """
        청크들에서 메타데이터를 추출하여 chunk_compliments로 반환

        Args:
            chunks: List of text strings to extract metadata from.
                    NOTE: If your chunking strategy produces Chunk objects or other
                    structured types, extract the text content first before calling
                    this method. See HierarchicalChunkingStrategy (lines 345-346) or
                    RagXChunkingStrategy for examples.

        Returns:
            List[str]: JSON-serialized metadata dictionaries for each chunk
        """

        if not self.setup_complete:
            # Fallback: 간단한 정규표현식 기반 추출 (예시)
            return self._fallback_metadata_extraction(chunks)

        # LangExtract 프롬프트 - 금융 상품과 일반 주제 모두 지원
        prompt = """
        다음 텍스트에서 메타데이터를 추출하세요:
        
        금융 상품 관련:
        1. product_type: 금융상품 유형 (예: "대출", "예금", "투자", "보험", "카드")
        2. product_name: 구체적인 상품명
        3. interest_rate: 금리 정보
        4. fee_info: 수수료 정보
        5. eligibility: 가입 조건
        6. risk_level: 위험도 (예: "저위험", "중위험", "고위험")
        
        일반 주제:
        7. main_topic: 주요 주제나 카테고리
        8. entities: 중요한 엔터티 (인명, 기관명, 지명 등)
        9. action_items: 주요 동작이나 절차
        10. date_info: 날짜 관련 정보
        11. contact_info: 연락처 정보
        
        텍스트가 금융 상품과 관련이 없으면 일반 주제 필드만 채우세요.
        """

        # 예시 데이터
        examples = [
            self.lx.data.ExampleData(
                text="주택담보대출 상품 안내. 최대 5억원 한도, 연 3.2%~4.5% 금리, 취급수수료 0.3%, 소득증빙서류 필요. 중위험 상품입니다.",
                extractions=[
                    self.lx.data.Extraction(extraction_class="product_type", extraction_text="대출", attributes={}),
                    self.lx.data.Extraction(extraction_class="product_name", extraction_text="주택담보대출", attributes={}),
                    self.lx.data.Extraction(extraction_class="interest_rate", extraction_text="연 3.2%~4.5% 금리", attributes={}),
                    self.lx.data.Extraction(extraction_class="fee_info", extraction_text="취급수수료 0.3%", attributes={}),
                    self.lx.data.Extraction(extraction_class="eligibility", extraction_text="소득증빙서류 필요", attributes={}),
                    self.lx.data.Extraction(extraction_class="risk_level", extraction_text="중위험", attributes={}),
                ]
            ),
            self.lx.data.ExampleData(
                text="고객센터 운영시간은 2024년 1월부터 평일 9시-6시이며, 문의사항은 KB국민은행 1588-1234로 연락하세요.",
                extractions=[
                    self.lx.data.Extraction(extraction_class="main_topic", extraction_text="고객서비스", attributes={}),
                    self.lx.data.Extraction(extraction_class="entities", extraction_text="KB국민은행", attributes={}),
                    self.lx.data.Extraction(extraction_class="contact_info", extraction_text="1588-1234", attributes={}),
                    self.lx.data.Extraction(extraction_class="date_info", extraction_text="2024년 1월", attributes={}),
                    self.lx.data.Extraction(extraction_class="action_items", extraction_text="문의사항 연락", attributes={})
                ]
            )
        ]

        chunk_complements = []
        # LangExtract 모델 공급자: 기본값 = "bedrock"
        langextract_model_provider = os.getenv("LANGEXTRACT_MODEL_PROVIDER", "bedrock")
        logger.info(f"Using LangExtract model provider: {langextract_model_provider}")

        # 모델별 설정 준비
        extract_kwargs = {
            "prompt_description": prompt,
            "examples": examples,
            "fence_output": True,
            "use_schema_constraints": False,
            "extraction_passes": 1
        }

        # Batch processing configuration
        enable_batch = os.getenv("METADATA_EXTRACTION_ENABLE_BATCH", "true").lower() == "true"
        batch_length = int(os.getenv("METADATA_EXTRACTION_BATCH_LENGTH", "10"))
        max_workers = int(os.getenv("METADATA_EXTRACTION_MAX_WORKERS", "10"))

        logger.info(f"Batch processing config: enabled={enable_batch}, batch_length={batch_length}, max_workers={max_workers}")

        # Bedrock이면
        if langextract_model_provider.lower() == "bedrock":
            # Amazon Bedrock Language Model 사용
            # BedrockLanguageModel을 import하여 langextract provider registry에 자동 등록
            from genai_core.chunking.metadata.langextract_bedrock.provider import BedrockLanguageModel  # noqa: F401

            # Bedrock 모델 ID 가져오기 (예: anthropic.claude-3-5-sonnet-20241022-v2:0 혹은 최신 global.anthropic.claude-haiku-4-5-20251001-v1:0)
            bedrock_model_id = os.getenv("METADATA_EXTRACTION_BEDROCK_MODEL_ID", "global.anthropic.claude-haiku-4-5-20251001-v1:0")
            # bedrock_model_id = os.getenv("METADATA_EXTRACTION_BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")
            # Bedrock region 가져오기
            # aws_bedrock_region = os.getenv("AWS_BEDROCK_REGION", os.getenv("AWS_DEFAULT_REGION", "us-west-2"))

            # logger.info(f"Using Bedrock model: {bedrock_model_id}, region: {aws_bedrock_region}")

            extract_kwargs["model_id"] = f"bedrock/{bedrock_model_id}"
            # extract_kwargs["aws_bedrock_region"] = aws_bedrock_region
            # Pass max_workers both as extract() parameter and to provider via language_model_params
            extract_kwargs["max_workers"] = max_workers
            extract_kwargs["language_model_params"] = {"max_workers": max_workers}
        else:
            # 그외의 경우에는 OpenAI 사용
            openai_api_key = parameters.get_external_api_key("OPENAI_API_KEY")
            logger.info(f"Using OPENAI_API_KEY: {mask(openai_api_key)}")

            extract_kwargs["model_id"] = "gpt-5-mini"   # (2026-01-02) "gpt-4o"에서 업데이트
            extract_kwargs["api_key"] = openai_api_key

        # 공통 청크 처리 로직
        # Try batch processing first if enabled and multiple chunks
        if enable_batch and len(chunks) > 1:
            logger.info(f"🚀 Starting parallel metadata extraction for {len(chunks)} chunks (max_workers={max_workers})")

            try:
                if langextract_model_provider.lower() == "openai" and not genai_core.models.is_openai_api_key_valid():
                    raise ValueError("OpenAI is specified for extracting metadata, but the OpenAI API Key is invalid.")

                # Use ThreadPoolExecutor for parallel processing
                import time
                import concurrent.futures
                start_time = time.time()

                def extract_single_chunk(chunk_with_index):
                    """Extract metadata for a single chunk"""
                    i, chunk = chunk_with_index
                    chunk_preview = chunk[:100].replace("\n", " ") + ("..." if len(chunk) > 100 else "")
                    logger.info(f"🔄 Processing chunk {i+1}/{len(chunks)}: {chunk_preview}")

                    try:
                        result = self.lx.extract(
                            text_or_documents=chunk,
                            **extract_kwargs
                        )
                        metadata = self._process_langextract_result(result.extractions, chunk)
                        logger.info(f"✅ Completed chunk {i+1}/{len(chunks)}: {chunk_preview}")
                        return (i, json.dumps(metadata, ensure_ascii=False), None)
                    except Exception as e:
                        logger.warning(f"⚠️ Error extracting chunk {i+1}, using fallback: {e}")
                        metadata = self._fallback_single_chunk_extraction(chunk)
                        return (i, json.dumps(metadata, ensure_ascii=False), e)

                # Process chunks in parallel with ThreadPoolExecutor
                chunk_complements_dict = {}
                with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                    # Submit all chunks
                    futures = {
                        executor.submit(extract_single_chunk, (i, chunk)): i
                        for i, chunk in enumerate(chunks)
                    }

                    # Collect results as they complete
                    for future in concurrent.futures.as_completed(futures):
                        try:
                            i, result, error = future.result()
                            chunk_complements_dict[i] = result
                        except Exception as e:
                            logger.error(f"⚠️ Unexpected error in parallel processing: {e}")
                            # Use fallback for this chunk
                            chunk_idx = futures[future]
                            metadata = self._fallback_single_chunk_extraction(chunks[chunk_idx])
                            chunk_complements_dict[chunk_idx] = json.dumps(metadata, ensure_ascii=False)

                # Reconstruct results in original order
                chunk_complements = [chunk_complements_dict[i] for i in range(len(chunks))]

                elapsed = time.time() - start_time
                logger.info(f"✅ Completed parallel metadata extraction for {len(chunks)} chunks in {elapsed:.2f}s ({len(chunks)/elapsed:.2f} chunks/sec)")
                return chunk_complements

            except Exception as batch_error:
                logger.warning(f"⚠️ Parallel processing failed, falling back to sequential processing: {batch_error}")
                import traceback
                logger.debug(traceback.format_exc())
                # Fall through to sequential processing below
                chunk_complements = []  # Reset for sequential processing

        # Sequential processing (fallback or disabled batch or single chunk)
        logger.info(f"📄 Processing {len(chunks)} chunks sequentially")
        for i, chunk in enumerate(chunks):
            # Show the first 100 characters of the chunk for debugging
            chunk_preview = chunk[:100].replace("\n", " ") + ("..." if len(chunk) > 100 else "")
            logger.info(f"📄 Processing chunk {i+1}/{len(chunks)}: {chunk_preview}")

            try:
                if langextract_model_provider.lower() == "openai" and not genai_core.models.is_openai_api_key_valid():
                    # OpenAI API 키가 유효하지 않으면 폴백 처리
                    raise ValueError("OpenAI is specified for extracting metadata, but the OpenAI API Key is invalid.")

                result = self.lx.extract(
                    text_or_documents=chunk,
                    **extract_kwargs
                )

                # 추출된 메타데이터를 JSON으로 변환
                metadata = self._process_langextract_result(result.extractions, chunk)
                chunk_complements.append(json.dumps(metadata, ensure_ascii=False))
            except Exception as e:
                import traceback
                traceback_str = traceback.format_exc()
                logger.warning(f"⚠️ Extracting metadata with fallback due to langextract error for chunk {i+1}: {e}\n{traceback_str}")
                metadata = self._fallback_single_chunk_extraction(chunk)
                chunk_complements.append(json.dumps(metadata, ensure_ascii=False))

            logger.info(f"✅ Metadata extracted for chunk {i+1}: {chunk_preview}")

        return chunk_complements

    def _process_langextract_result(self, extractions, chunk) -> dict:
        """LangExtract 결과를 구조화된 딕셔너리로 변환"""

        metadata = {
            "financial_product": {},
            "general_info": {},
            "chunk_summary": {
                "length": len(chunk),
                "type": "text"
            }
        }

        # 금융 상품 관련 메타데이터
        financial_fields = {
            "product_type": None,
            "product_name": None,
            "interest_rate": None,
            "fee_info": None,
            "eligibility": None,
            "risk_level": None
        }

        # 일반 정보 메타데이터
        general_fields = {
            "main_topic": None,
            "entities": [],
            "action_items": [],
            "date_info": None,
            "contact_info": None
        }

        # 추출 결과 처리
        for extraction in extractions:
            field_name = extraction.extraction_class
            value = extraction.extraction_text

            if field_name in financial_fields:
                financial_fields[field_name] = value
            elif field_name in general_fields:
                if field_name in ["entities", "action_items"]:
                    general_fields[field_name].append(value)
                else:
                    general_fields[field_name] = value

        # 빈 값 제거
        metadata["financial_product"] = {k: v for k, v in financial_fields.items() if v}
        metadata["general_info"] = {k: v for k, v in general_fields.items() if v}

        # 폴백으로 정규식 추출도 시도
        fallback_metadata = self._fallback_single_chunk_extraction(chunk)

        # 중요 정보가 누락된 경우 폴백 데이터로 보완
        if not metadata["financial_product"] and fallback_metadata.get("financial_indicators"):
            metadata["financial_product"]["detected_keywords"] = fallback_metadata["financial_indicators"]

        if not metadata["general_info"].get("main_topic"):
            metadata["general_info"]["main_topic"] = fallback_metadata.get("main_topic", "general")

        return metadata

    def _fallback_metadata_extraction(self, chunks: List[str]) -> List[str]:
        """LangExtract 사용 불가시 정규식 기반 폴백 추출"""

        chunk_complements = []

        for chunk in chunks:
            metadata = self._fallback_single_chunk_extraction(chunk)
            chunk_complements.append(json.dumps(metadata, ensure_ascii=False))

        return chunk_complements

    def _fallback_single_chunk_extraction(self, chunk) -> dict:
        """단일 청크에 대한 정규식 기반 메타데이터 추출"""
        import re

        content = chunk

        metadata = {
            "financial_product": {},
            "general_info": {},
            "chunk_summary": {
                "length": len(content),
                "type": "text"
            }
        }

        # 금융 키워드 감지
        financial_keywords = {
            "대출": ["대출", "loan", "lending"],
            "예금": ["예금", "적금", "deposit", "savings"],
            "투자": ["투자", "펀드", "investment", "fund"],
            "보험": ["보험", "insurance"],
            "카드": ["카드", "card", "신용카드"]
        }

        detected_products = []
        for product_type, keywords in financial_keywords.items():
            if any(keyword in content for keyword in keywords):
                detected_products.append(product_type)

        if detected_products:
            metadata["financial_product"]["detected_types"] = detected_products

        # 금리 정보 추출
        rate_pattern = r'(\d+\.?\d*)\s*%'
        rates = re.findall(rate_pattern, content)
        if rates:
            metadata["financial_product"]["interest_rates"] = rates

        # 금액 정보 추출
        amount_pattern = r'(\d{1,3}(?:,\d{3})*)\s*(?:원|만원|억원|won)'
        amounts = re.findall(amount_pattern, content)
        if amounts:
            metadata["financial_product"]["amounts"] = amounts

        # 일반 엔터티 추출 (간단한 패턴)
        entities = []

        # 기관명 패턴
        institution_pattern = r'([가-힣]+(?:은행|증권|보험|카드|캐피탈|저축은행))'
        institutions = re.findall(institution_pattern, content)
        entities.extend(institutions)

        # 날짜 패턴
        date_pattern = r'(\d{4}[-./]\d{1,2}[-./]\d{1,2})'
        dates = re.findall(date_pattern, content)
        if dates:
            metadata["general_info"]["dates"] = dates

        if entities:
            metadata["general_info"]["entities"] = list(set(entities))

        # 주요 주제 추정
        if detected_products:
            metadata["general_info"]["main_topic"] = "financial_product"
        elif any(keyword in content for keyword in ["고객", "서비스", "문의"]):
            metadata["general_info"]["main_topic"] = "customer_service"
        else:
            metadata["general_info"]["main_topic"] = "general"

        return metadata
