"""
Custom PDF parsing strategy implementation.
"""
import os
from typing import List, Dict, Any
import boto3
from langchain_community.document_loaders import S3FileLoader

from .base import ParsingStrategy

s3 = boto3.client("s3")


class CustomPDFParsingStrategy(ParsingStrategy):
    """Custom PDF parsing strategy that uses CustomPDFLoader for PDF files and default behavior for others."""

    @classmethod
    def get_strategy_name(cls) -> str:
        return "custom_pdf"

    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        return "커스텀 PDF 파싱 전략" if locale == "ko" else "Custom PDF Parsing Strategy"

    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        if locale == "ko":
            return "PDF 파일에는 CustomPDFLoader를 사용하고 다른 형식에는 S3FileLoader를 사용하는 커스텀 PDF 파싱 전략"
        return "Custom PDF parsing strategy that uses CustomPDFLoader for PDF files and S3FileLoader for other formats"

    @classmethod
    def get_priority(cls) -> int:
        return 2

    @classmethod
    def get_parameters_spec(cls, locale: str = "ko") -> List[Dict[str, Any]]:
        return []

    @staticmethod
    def parse_document(s3_bucket_name: str, s3_object_key: str, **kwargs) -> str:
        """
        Parse document content using the custom PDF strategy.
        
        For PDF files, uses CustomPDFLoader.
        For plain text files (.txt), reads directly from S3.
        For other formats, uses S3FileLoader from LangChain.
        """
        # File import job의 `requirements.txt`에는 `pdfplumber`가 포함되어 있으나,
        # Chat API의 `requirements.txt`에는 포함되어 있지 않으므로 lazy loading을 수행합니다.
        from genai_core.parsing.parsers.pdf_loader import CustomPDFLoader

        extension = os.path.splitext(s3_object_key)[-1].lower()

        if extension == ".pdf":
            loader = CustomPDFLoader(s3_bucket_name, s3_object_key)
            docs = loader.load()
            return "\n".join(doc.page_content for doc in docs)
        elif extension == ".txt":
            s3_object = s3.get_object(
                Bucket=s3_bucket_name,
                Key=s3_object_key
            )
            return s3_object["Body"].read().decode("utf-8")
        else:
            loader = S3FileLoader(s3_bucket_name, s3_object_key)
            docs = loader.load()
            return docs[0].page_content
