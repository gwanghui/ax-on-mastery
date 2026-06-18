"""
Docstring for genai_core.parsing.parsing_strategies.ragx_strategy

확장 RAG 파싱 전략 구현.

문서 파일에서 다양한 형태의 정보 (텍스트, 표, 이미지, 수식 등)를 추출하고 분석한 후 벡터 저장소에 저장하는
확장 파서 작업을 정의합니다.

"RAG-X"란 "Extended Retrieval-Augmented Generation"의 약자를 의미하며, AxOnMastery 솔루션에 확장된 정보 추출 및 분석 기능을
제공하는 것을 목표로 명명되었습니다.

이 파서는 다음과 같은 기능을 포함합니다:
1. 문서 파일에서 텍스트, 표, 이미지, 수식 등의 멀티 모달 정보의 존재와 이의 위치를 식별 (Information Detection)
2. 식별된 정보를 적절한 도구와 기법을 사용하여 추출 (Information Extraction)
3. 추출된 정보의 레이아웃을 분석하여 문서 내에서의 구조와 관계를 이해 (Layout Analysis)
4. 추출된 정보를 분석된 레이아웃 내에서 어떤 순서로 읽어들일지를 결정 (Reading Order Determination)
5. (TBD) 다양한 형태의 멀티 모달 정보의 상호 관계를 파악하여 종합적인 이해를 도출 (Cross-Modal Understanding)
6. (TBD) 크로스 모달/크로스 레이아웃 정보를 활용하여 보다 정교한 정보 추출 및 분석을 위한 그래프 구축 (Graph Construction)

위에서 기술된 기능을 위해 문서 정보의 추출 및 분석에 특화된 다양한 오픈소스 라이브러리와 도구들을 통합하여 사용합니다.

1. MinuerU: 문서 이미지에서 레이아웃 분석 및 정보 추출을 위한 도구
    - PaddlePaddle 기반 기능 내부적으로 사용하며 오픈소스 라이브러리로, 문서 이미지에서 텍스트 블록, 표, 이미지 등의 레이아웃 요소를 감지하고 추출하는 기능 제공
    - 이미지에서 텍스트를 추출하기 위한 PaddleOCR 통합
    - 레이아웃 및 읽기 순서 분석 기능을 위하여 PaddleOCR-VL 사용 (경량 LLM 기반)
    - 따라서 CPU 환경에서 실행 가능하지만, GPU 환경에서 더 나은 성능 발휘
2. Docling: IBM이 개발하고 공개한 문서 이해 및 정보 추출을 위한 라이브러리이며 위 1번의 MinuerU 혹은 Docling 중 선택적으로 사용 가능
3. RAG-Anything: 위 1, 2를 Parser로 사용하여 문서 정보를 추출한 후, 지식 그래프를 구축하는 기능(TBD)을 제공하는 오픈소스 라이브러리
    - 즉, 파서와 그래프 구축 기능 포장(Wrap)하고 이를 Orchestrator로 관리하는 역할 수행
    - RAG-Anything의 그래프 구축 기능 활용은 현재 검토 중이며, 추후 그래프 데이터베이스 구축과 함께 도입 예정
"""

import os
from typing import Union, Dict, Any, Optional
import boto3
from aws_lambda_powertools import Logger

from genai_core.parsing.parsers.ragx_loader import RagXLoader, RagXParseResult

from .base import ParsingStrategy

s3 = boto3.client("s3")
logger = Logger(__name__)

# Global variable to store the last loader instance for save_intermediate_documents
_last_loader: Optional[RagXLoader] = None

class RagXParsingStrategy(ParsingStrategy):
    """RAG-X parsing strategy that integrates multi-modal information extraction and layout analysis."""

    @classmethod
    def get_strategy_name(cls) -> str:
        return "ragx"

    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        return "확장 RAG (RAG-X) 파싱 전략" if locale == "ko" else "Extended RAG (RAG-X) Parsing Strategy"

    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        if locale == "ko":
            return "문서 파일에서 다양한 정보를 추출하고 레이아웃 분석을 통합하는 확장 RAG (RAG-X) 파싱 전략"
        return "Extended RAG (RAG-X) parsing strategy that integrates multi-modal information extraction and layout analysis"

    @classmethod
    def get_priority(cls) -> int:
        return 3

    @classmethod
    def get_parameters_spec(cls, locale: str = "ko") -> list:
        return [
            {
                "name": "ragx_use_gpu",
                "display_name": "GPU 사용" if locale == "ko" else "Use GPU",
                "type": "boolean",
                "description": "RAG-X 파서에서 GPU 사용 여부를 지정합니다. 기본값은 True입니다." if locale == "ko" else "Specifies whether to use GPU in the RAG-X parser. Default is True.",
                "required": True,
                "show": True,
                "default": True
            },
            {
                "name": "ragx_parse_method",
                "display_name": "파싱 방법" if locale == "ko" else "Parsing Method",
                "type": "string",
                "description": "RAG-X 파서에서 사용할 파싱 방법을 지정합니다." if locale == "ko" else "Specifies the parsing method to use in the RAG-X parser.",
                "required": True,
                "show": True,
                "default": "auto",  # or "auto", "txt".
                "selectable_options": ["auto", "ocr", "txt"]
            }            
        ]

    @staticmethod
    def parse_document(
        s3_bucket_name: str,
        s3_object_key: str,
        **kwargs
    ) -> Union[str, RagXParseResult]:
        """
        Parse document content using the RAG-X strategy.

        This method integrates various tools for multi-modal information extraction,
        layout analysis, and reading order determination.

        For plain text files, it reads directly from S3 and returns a simple result.
        For other formats, it applies the RAG-X parsing logic.

        Args:
            s3_bucket_name: S3 bucket name where the document is stored
            s3_object_key: S3 object key for the document
            **kwargs: Additional arguments for parsing (parser, parse_method, lang, etc.)

        Returns:
            RagXParseResult object containing:
                - documents: List of LangChain Document objects
                - raw_content_list: Raw content_list from RAGAnything
                - markdown_content: Full markdown representation
                - content_based_doc_id: Document ID from RAGAnything

        Example:
            >>> result = RagXParsingStrategy.parse_document(
            ...     s3_bucket_name="my-bucket",
            ...     s3_object_key="path/to/doc.pdf",
            ...     parser="mineru",
            ...     lang="korean"
            ... )
            >>>
            >>> # Process documents
            >>> for doc in result.documents:
            ...     print(doc.page_content)
            >>>
            >>> # Extract images
            >>> for img in result.get_images():
            ...     upload_to_s3(img["img_path"])
            >>>
            >>> # Use markdown content
            >>> save_markdown(result.markdown_content)
        """
        extension = os.path.splitext(s3_object_key)[-1].lower()
        if extension == ".txt":
            s3_object = s3.get_object(
                Bucket=s3_bucket_name,
                Key=s3_object_key
            )
            # To be compatible with other strategies, just return the text content.
            return s3_object["Body"].read().decode("utf-8")
        else:
            # 워크스페이스로부터 언어 설정, Parse Method ("auto", "ocr", "txt") 얻어오기
            workspace = kwargs.get("workspace")
            if workspace is None:
                lang = "korean"
                parse_method = "auto"
            else:
                languages = workspace.get("languages", [])
                lang = "korean" if "korean" in languages else (languages[0] if languages else "korean")
                parse_method = workspace.get("ragx_parse_method", "auto")

            kwargs["lang"] = lang
            kwargs["parse_method"] = parse_method
            loader = RagXLoader(s3_bucket_name, s3_object_key, **kwargs)

            # Store loader globally for save_intermediate_documents
            global _last_loader
            _last_loader = loader

            return loader.load_with_raw_content()

    @staticmethod
    def save_intermediate_documents(
        workspace: Dict[str, Any],
        document: Dict[str, Any],
        processing_bucket_name: str,
        document_sub_id: Any
    ) -> None:
        """
        Save intermediate RAG-X parsing documents to S3.

        This method saves all intermediate files generated during RAG-X parsing
        to a structured S3 location for debugging and further processing.

        Files saved:
        1. Original file (_origin.pdf)
        2. Markdown file (.md)
        3. Content list JSON (_content_list.json)
        4. Layout file (_layout.pdf)
        5. Span file (_span.pdf)
        6. Model file (_model.json)
        7. Middle processing file (_middle.json)

        Args:
            workspace: Workspace configuration
            document: Document metadata containing workspace_id and document_id
            processing_bucket_name: S3 bucket name for storing intermediate files
            document_sub_id: Optional sub-document identifier
        """
        global _last_loader

        if _last_loader is None:
            logger.warning("No loader instance available. Skipping intermediate document saving.")
            return

        workspace_id = document.get("workspace_id")
        document_id = document.get("document_id")

        if not workspace_id or not document_id:
            logger.warning(f"Missing workspace_id or document_id in document: {document}")
            return

        # S3 base path: {workspace_id}/{document_id}/
        s3_base_path = f"{workspace_id}/{document_id}/"

        logger.info(f"Saving intermediate documents to s3://{processing_bucket_name}/{s3_base_path}")

        # Get the directory containing all intermediate files
        intermediate_dir = os.path.join(
            _last_loader.output_dir,
            _last_loader.file_base_name,
            _last_loader.parse_method
        )

        if not os.path.exists(intermediate_dir):
            logger.warning(f"Intermediate directory does not exist: {intermediate_dir}")
            return

        # List all files in the intermediate directory (excluding subdirectories like 'images')
        try:
            files_to_upload = []
            for item in os.listdir(intermediate_dir):
                item_path = os.path.join(intermediate_dir, item)
                # Only include files, not directories
                if os.path.isfile(item_path):
                    files_to_upload.append((item_path, item))

            logger.info(f"Found {len(files_to_upload)} intermediate files to upload")

            # Upload each file to S3
            for local_path, filename in files_to_upload:
                s3_key = f"{s3_base_path}{filename}"

                try:
                    with open(local_path, "rb") as f:
                        file_content = f.read()

                    s3.put_object(
                        Bucket=processing_bucket_name,
                        Key=s3_key,
                        Body=file_content
                    )

                    logger.info(f"Uploaded {filename} to s3://{processing_bucket_name}/{s3_key}")

                except Exception as e:
                    logger.error(f"Failed to upload {filename}: {str(e)}")

            logger.info(f"Successfully uploaded {len(files_to_upload)} intermediate files")

        except Exception as e:
            logger.error(f"Error saving intermediate documents: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())