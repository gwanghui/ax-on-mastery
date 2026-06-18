"""
Default parsing strategy implementation.
"""
import os
from typing import List, Dict, Any
import boto3
from langchain_community.document_loaders import S3FileLoader

from .base import ParsingStrategy

s3 = boto3.client("s3")


class DefaultParsingStrategy(ParsingStrategy):
    """Default parsing strategy that handles plain text files directly and uses S3FileLoader for other formats."""

    @classmethod
    def get_strategy_name(cls) -> str:
        return "default"

    @classmethod
    def get_strategy_display_name(cls, locale: str = "ko") -> str:
        return "기본 파싱 전략" if locale == "ko" else "Default Parsing Strategy"

    @classmethod
    def get_strategy_description(cls, locale: str = "ko") -> str:
        if locale == "ko":
            return "S3에서 일반 텍스트 파일을 직접 읽고 다른 형식에는 S3FileLoader를 사용하는 기본 파싱 전략"
        return "Default parsing strategy that reads plain text files directly from S3 and uses S3FileLoader for other formats"

    @classmethod
    def get_priority(cls) -> int:
        return 1

    @classmethod
    def get_parameters_spec(cls, locale: str = "ko") -> List[Dict[str, Any]]:
        return []

    @staticmethod
    def parse_document(s3_bucket_name: str, s3_object_key: str, **kwargs) -> str:
        """
        Parse document content using the default strategy.
        
        For plain text files (.txt), reads directly from S3.
        For other formats, uses S3FileLoader from LangChain.
        """
        extension = os.path.splitext(s3_object_key)[-1].lower()

        if extension == ".txt":
            s3_object = s3.get_object(
                Bucket=s3_bucket_name,
                Key=s3_object_key
            )
            return s3_object["Body"].read().decode("utf-8")
        else:
            loader = S3FileLoader(s3_bucket_name, s3_object_key)
            docs = loader.load()
            return docs[0].page_content
