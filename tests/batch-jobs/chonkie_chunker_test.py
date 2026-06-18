import argparse
import os
import sys
from typing import Callable

import numpy as np
# from arize.pandas.tracing.constants import SPAN_DOCUMENT_CONTENT_MAX_STR_LENGTH
from botocore.config import Config
from chonkie import BaseEmbeddings, SDPMChunker
from chonkie.chunker.recursive import RecursiveChunker
from langchain_aws import BedrockEmbeddings
from langchain_community.document_loaders import S3FileLoader

here = os.path.dirname(__file__)
sys.path.append(here + "/../../src/lambda/python-sdk/python")

import boto3
from moto import mock_aws
from genai_core.document_processor.pdf_loader import CustomPDFLoader


class ChonkieBedrockEmbeddings(BaseEmbeddings):

    def __init__(self, model: str = "amazon.titan-embed-text-v2:0", region: str = "us-west-2"):
        super().__init__()
        self.model = model
        self.region = region
        # Amazon Bedrock 클라이언트
        # Bedrock의 Cross region inference configuration
        bedrock_config = Config(
            region_name = region,
            retries = dict(
                max_attempts = 10,
                mode = 'adaptive'
            ),
            max_pool_connections=50
        )
        self.bedrock_client = boto3.client('bedrock-runtime', config=bedrock_config)
        self.bedrock_embeddings = BedrockEmbeddings(
            client=self.bedrock_client,
            model_id=model
        )

    def embed(self, text: str) -> "np.ndarray":
        """Get embeddings for a single text."""
        embeddings = self.bedrock_embeddings.embed_query(text)
        return np.array(embeddings, dtype=np.float32)

    def dimension(self) -> int:
        return 1024

    def get_tokenizer_or_token_counter(self) -> Callable[[str], int]:
        def count_tokens(text: str) -> int:
            # 영어: 단어당 약 1.3 토큰
            # 한글: 글자당 약 1.5 토큰
            import re

            # 한글 문자 패턴
            korean_pattern = re.compile('[가-힣]')

            # 한글과 영어 분리
            korean_chars = len(korean_pattern.findall(text))
            english_words = len([w for w in text.split() if not korean_pattern.search(w)])

            # 토큰 수 추정
            korean_tokens = korean_chars * 1.5
            english_tokens = english_words * 1.3

            return int(korean_tokens + english_tokens)

        return count_tokens

def perform_import(file_path, custom_loaders=True):
    document = {
        "workspace_id": "example_workspace_id",
        "document_id": "example_document_id",
        "path": file_path,
    }

    aws_region = os.environ.get("AWS_REGION", "ap-northeast-2")
    upload_bucket_name = os.environ.get("UPLOAD_BUCKET_NAME", "upload-bucket")
    extension = os.path.splitext(file_path)[-1].lower()
    file_name = os.path.basename(file_path)

    try:
        with mock_aws():
            s3_client = boto3.client('s3', region_name=aws_region)
            s3_client.create_bucket(
                Bucket=upload_bucket_name,
                CreateBucketConfiguration={
                    "LocationConstraint": aws_region
                },
            )
            # S3에 파일 업로드
            s3_client.upload_file(
                Filename=file_path,
                Bucket=upload_bucket_name,
                Key=file_name
            )
            print(s3_client.list_objects(Bucket=upload_bucket_name))

            # # Test: S3에 파일이 업로드되었는지 확인하기 위하여 다운로드
            # s3_client.download_file(
            #     Bucket=upload_bucket_name,
            #     Key=file_name,
            #     Filename=f"downloaded_{file_name}"
            # )

            if extension == ".txt":
                object = s3_client.get_object(
                    Bucket=upload_bucket_name, Key=file_name
                )
                content = object["Body"].read().decode("utf-8")
            else:
                use_custom_loaders = custom_loaders

                if extension == ".pdf" and use_custom_loaders:
                    # PDF 파일이고 커스텀 로더 사용
                    loader = CustomPDFLoader(upload_bucket_name, file_name)
                    print(f"커스텀 PDF 로더 사용: {loader}")
                    docs = loader.load()
                    content = "\n".join(doc.page_content for doc in docs)
                else:
                    # 그 외의 경우 기본 로더 사용
                    loader = S3FileLoader(upload_bucket_name, file_name)
                    print(f"기본 S3FileLoader 사용: {loader}")
                    docs = loader.load()
                    content = docs[0].page_content if docs else ""

        print(f"파일 내용 (최초 200 글자): {content[:200]}...")
        # "파일이름.txt" 파일에 내용 저장
        base_dir = os.path.dirname(file_path) or "."
        output_dir = os.path.join(base_dir, "outputs")
        output_file_path = os.path.join(output_dir, f"{file_name}.txt")
        print(f"파일 내용을 다음 경로에 저장: {output_file_path}")
        os.makedirs(os.path.dirname(output_file_path), exist_ok=True)
        with open(output_file_path, "w", encoding="utf-8") as output_file:
            output_file.write(content)

        # (실험) "content"를 Contextual Splitter로 분할하여 저장
        # from langchain.text_splitter import RecursiveCharacterTextSplitter

        from chonkie import Visualizer
        from chonkie import SemanticChunker
        from chonkie import OpenAIEmbeddings

        recursive_chunker = RecursiveChunker(
            chunk_size=1000,  # 청크 크기
        )
        recursive_chunks = recursive_chunker.chunk(content)
        viz = Visualizer()
        viz.print(recursive_chunks)
        viz.save("outputs/recursive-chunks.html", recursive_chunks)

        semantic_chunker = SemanticChunker(
            embedding_model=ChonkieBedrockEmbeddings(),
            # mode="cumulative",
            # embedding_model=OpenAIEmbeddings(
            #     model="text-embedding-3-small",
            #     max_retries=5,
            #     # max_concurrency=10
            # ),
            # threshold=0.5,  # 유사도 임계값
            # threshold="auto",   # "smart", "percentile", "0.7"

            # threshold=0.45,  # (Candidate for Bedrock Titan Embeddings) 유사도 임계값
            chunk_size=1000,  # 청크 크기
            similarity_window=3,
            min_sentences=1
        )
        semantic_chunks = semantic_chunker.chunk(content)
        viz.print(semantic_chunks)
        viz.save("outputs/chonkie-chunks.html", semantic_chunks)

        sdpm_chunker = SDPMChunker(
            embedding_model=ChonkieBedrockEmbeddings(),
            threshold=0.45,  # 유사도 임계값
            chunk_size=1000,  # 청크 크기
            similarity_window=3,
            min_sentences=1,
        )
        sdpm_chunks = sdpm_chunker.chunk(content)
        viz.print(sdpm_chunks)
        viz.save("outputs/sdpm-chunks.html", sdpm_chunks)

        print(f"총 {len(recursive_chunks)}개의 Recursive 청크가 생성되었습니다.")
        print(f"총 {len(semantic_chunks)}개의 Semantic 청크가 생성되었습니다.")
        print(f"총 {len(sdpm_chunks)}개의 SDPM 청크가 생성되었습니다.")
    except Exception as e:
        print(f"파일 임포트 중 오류 발생: {e}")
        raise e

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="총키 (Chonkie) 시맨틱 분할 테스트")

    # .env 파일 경로
    parser.add_argument(
        "-e",
        "--env",
        type=str,
        default=os.path.join(os.path.dirname(__file__), "../../.env"),
        help=".env 파일의 경로 (기본값: 프로젝트 루트 경로의 .env)",
    )

    # 임포트할 파일
    parser.add_argument(
        "-f",
        "--file-path",
        type=str,
        required=True,
        help="임포트할 파일 경로 (예: /path/to/file.txt)",
    )

    # 커스텀 로더 사용 여부
    parser.add_argument(
        "-c",
        "--custom-loaders",
        action="store_true",
        default=False,
        help="커스텀 로더를 사용하여 파일을 임포트합니다.",
    )

    args = parser.parse_args()

    print(f"Loading environment variables from {args.env}")
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=args.env, override=True)

    print("############## Environment Variables: ##############")
    for key in sorted(os.environ.keys()):
        print(f"{key}: {os.environ[key]}")
    print("############## End of Environment Variables ##############")

    perform_import(file_path=args.file_path, custom_loaders=args.custom_loaders)
