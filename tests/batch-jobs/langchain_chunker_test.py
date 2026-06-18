import argparse
import os
import re
import sys
from contextlib import redirect_stdout
from typing import Optional, List

import genai_core.clients
from botocore.config import Config
from langchain_aws import BedrockEmbeddings
from langchain_community.document_loaders import S3FileLoader
from langchain_core.embeddings import Embeddings
from langchain_experimental.text_splitter import SemanticChunker, BreakpointThresholdType
from langchain_text_splitters import RecursiveCharacterTextSplitter

here = os.path.dirname(__file__)
sys.path.append(here + "/../../src/lambda/python-sdk/python")

import boto3
from moto import mock_aws
from genai_core.document_processor.pdf_loader import CustomPDFLoader

# (Reserved) 문맥 기반으로 분할 시 임베딩 모델의 최대 토큰 수를 초과하지 않도록 청크를 분할하는 커스텀 시맨틱 청크 분할기
# (현재는 사용하지 않음, 필요 시 주석 해제)
# See: https://github.com/langchain-ai/langchain/discussions/18014

# class CustomSemanticChunker(SemanticChunker):
#     def __init__(self, embeddings, max_tokens=None, **kwargs):
#         super().__init__(embeddings, **kwargs)
#         self.max_tokens = max_tokens
#
#     def split_text(self, text):
#         # 기존 분할 방식으로 청크 생성
#         chunks = super().split_text(text)
#         # 각 청크의 토큰 수를 체크하여 초과 시 추가 분할
#         final_chunks = []
#         for chunk in chunks:
#             tokens = chunk.split()  # 필요에 따라 tiktoken 등으로 토큰화
#             while len(tokens) > self.max_tokens:
#                 final_chunks.append(" ".join(tokens[:self.max_tokens]))
#                 tokens = tokens[self.max_tokens:]
#             if tokens:
#                 final_chunks.append(" ".join(tokens))
#         return final_chunks

# This regex is the original `split_text` method of the `SemanticChunker` class.
SENTENCE_SPLITTER_REGEX = r"(?<=[.?!])\s+"

# (2025-06-07) KSH: LangChain의 SemanticChunker를 상속받아 최대 청크 길이를 설정할 수 있는 커스텀 시맨틱 청크 분할기
# 현재는 단순한 Stop Words 기반의 문장 분할을 사용하고 있으며, 필요에 따라 더 정교한 문장 분할 로직을 추가할 수 있음.
class SemanticChunkerWithMaxChunkLength(SemanticChunker):
    def __init__(
            self,
            embeddings: Embeddings,
            add_start_index: bool = False,
            breakpoint_threshold_type: BreakpointThresholdType = "percentile",
            breakpoint_threshold_amount: Optional[float] = None,
            number_of_chunks: Optional[int] = None,
            max_chunk_length: Optional[int] = None,
    ):
        super().__init__(
            embeddings=embeddings,
            add_start_index=add_start_index,
            breakpoint_threshold_type=breakpoint_threshold_type,
            breakpoint_threshold_amount=breakpoint_threshold_amount,
            number_of_chunks=number_of_chunks,
        )
        self.max_chunk_length = max_chunk_length

    def split_text(
            self,
            text: str,
    ) -> List[str]:
        chunks = super().split_text(text)

        if not self.max_chunk_length:
            return chunks

        # Modify chunk creation with max_chunk_length check
        final_chunks = []
        for chunk in chunks:
            if len(chunk) > self.max_chunk_length:
                final_chunks.extend(self.split_chunk_by_length(chunk))
            else:
                final_chunks.append(chunk)

        return final_chunks

    def split_chunk_by_length(self, chunk: str) -> List[str]:
        # Splitting the chunk into sentences
        sentences = re.split(SENTENCE_SPLITTER_REGEX, chunk)
        new_chunks = []
        current_chunk = []

        # Check no sentence is longer than the max_chunk_length
        longer_sentence_length = max(len(sentence) for sentence in sentences)
        if longer_sentence_length > self.max_chunk_length:
            raise ValueError(
                f"Got a sentence longer than `max_chunk_length`: {longer_sentence_length}"
            )

        for sentence in sentences:
            # Check if adding the next sentence exceeds the max_chunk_length
            if len(' '.join(current_chunk + [sentence])) <= self.max_chunk_length:
                current_chunk.append(sentence)
            else:
                # If current_chunk is not empty, save it as a new chunk
                if current_chunk:
                    new_chunks.append(' '.join(current_chunk))
                # Start a new chunk with the current sentence
                current_chunk = [sentence]

        # Add the last chunk if it exists
        if current_chunk:
            new_chunks.append(' '.join(current_chunk))

        return new_chunks

class LangchainBedrockEmbeddings:
    def __init__(self, model: str = "amazon.titan-embed-text-v2:0", region: str = "us-west-2"):
        super().__init__()
        self.model = model
        self.region = region

        # Amazon Bedrock 클라이언트 - Self-defined
        # bedrock_config = Config(
        #     region_name = region,
        #     retries = dict(
        #         max_attempts = 10,
        #         mode = 'adaptive'
        #     ),
        #     max_pool_connections=50
        # )
        # self.bedrock_client = boto3.client('bedrock-runtime', config=bedrock_config)
        # self.bedrock_embeddings = BedrockEmbeddings(
        #     client=self.bedrock_client,
        #     model_id=model
        # )

        # GenAI Core 이용
        self.bedrock_client = genai_core.clients.get_bedrock_client()
        self.bedrock_embeddings = BedrockEmbeddings(
            client=self.bedrock_client,
            model_id=model
        )

def perform_import(file_path, custom_loaders):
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
                    print(f"Using custom PDF loader: {loader}")
                    docs = loader.load()
                    content = "\n".join(doc.page_content for doc in docs)
                else:
                    # 그 외의 경우 기본 로더 사용
                    loader = S3FileLoader(upload_bucket_name, file_name)
                    print(f"Using default S3FileLoader: {loader}")
                    docs = loader.load()
                    content = docs[0].page_content if docs else ""

        print(f"파일 내용 (최초 200 글자): {content[:200]}... ")
        # "파일이름.txt" 파일에 내용 저장
        base_dir = os.path.dirname(file_path) or "."
        output_dir = os.path.join(base_dir, "outputs")
        output_file_path = os.path.join(output_dir, f"{file_name}.txt")
        print(f"파일 내용을 다음 경로에 저장: {output_file_path}")
        os.makedirs(os.path.dirname(output_file_path), exist_ok=True)
        with open(output_file_path, "w", encoding="utf-8") as output_file:
            output_file.write(content)

        recursive_chunker = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len
        )
        # File Import Batch main.py와 동일한 함수 사용.
        text_data = recursive_chunker.split_text(content)
        text_data = [text.replace("\x00", "\uFFFD") for text in text_data]
        print(f"(LangChain Recursive Character Text Splitter) 문서 분할 결과: {len(text_data)}개의 청크 생성됨")
        with open("outputs/langchain-recursive-chunks.txt", "w", encoding="utf-8") as f:
            with redirect_stdout(f):
                for i, chunk in enumerate(text_data):
                    print("#" * 100)
                    print(chunk)
                    # 콘솔에도 출력
                    print("#" * 100, file=sys.stderr)
                    print(chunk, file=sys.stderr)

        # from langchain_experimental.text_splitter import SemanticChunker
        langchain_bedrock_embeddings = LangchainBedrockEmbeddings(region=aws_region)
        # semantic_chunker = SemanticChunker(
        #     embeddings=langchain_bedrock_embeddings.bedrock_embeddings,
        #     breakpoint_threshold_amount=92.0,
        #     # number_of_chunks=3
        # )
        semantic_chunker = SemanticChunkerWithMaxChunkLength(
            embeddings=langchain_bedrock_embeddings.bedrock_embeddings,
            breakpoint_threshold_amount=92.0,
            max_chunk_length=3000,  # 최대 청크 길이 설정
        )
        # LangChain Semantic Chunker create_documents 함수 사용
        docs = semantic_chunker.create_documents([content])
        print(f"(LangChain Semantic Chunker) 문서 분할 결과: {len(docs)}개의 청크 생성됨")
        with open("outputs/langchain-semantic-chunks.txt", "w", encoding="utf-8") as f:
            with redirect_stdout(f):
                for i, doc in enumerate(docs):
                    print("#" * 100)
                    print(doc.page_content)
                    # 콘솔에도 출력
                    print("#" * 100, file=sys.stderr)
                    print(doc.page_content, file=sys.stderr)
    except Exception as e:
        print(f"파일 임포트 중 오류 발생: {e}")
        raise e

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LangChain 시맨틱 분할 테스트")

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
