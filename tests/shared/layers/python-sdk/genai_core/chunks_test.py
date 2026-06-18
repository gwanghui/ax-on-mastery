import os
import time
import uuid
from unittest.mock import MagicMock, patch

import boto3
import pytest
from langchain_community.document_loaders import S3FileLoader
from moto import mock_aws

from genai_core.chunks import split_content, store_chunks, list_chunking_strategies, parse_document
from genai_core.parsing.parsers.pdf_loader import CustomPDFLoader


def test_parse_document_txt_file(mocker):
    # Mock S3 client
    mock_s3_response = {
        "Body": MagicMock()
    }
    mock_s3_response["Body"].read.return_value = b"Test content from txt file"

    mocker.patch("genai_core.chunks.s3.get_object", return_value=mock_s3_response)

    workspace = {"use_custom_loaders": False}
    result = parse_document(workspace, "test-bucket", "test.txt")

    assert result == "Test content from txt file"


def test_parse_document_pdf_with_custom_loader(mocker):
    # Mock CustomPDFLoader
    mock_doc = MagicMock()
    mock_doc.page_content = "PDF content page 1"
    mock_loader = MagicMock()
    mock_loader.load.return_value = [mock_doc]

    mocker.patch("genai_core.document_parsers.pdf_loader.CustomPDFLoader", return_value=mock_loader)

    workspace = {"use_custom_loaders": True}
    result = parse_document(workspace, "test-bucket", "test.pdf")

    assert result == "PDF content page 1"


@mock_aws
def test_parse_document_pdf_with_default_loader(mocker):
    # Create S3 bucket and object in mocked environment
    s3_client = boto3.client("s3", region_name="us-east-1")
    s3_client.create_bucket(Bucket="test-bucket")
    s3_client.put_object(Bucket="test-bucket", Key="test.pdf", Body=b"fake pdf content")
    
    # Mock S3FileLoader
    mock_doc = MagicMock()
    mock_doc.page_content = "PDF content from S3FileLoader"
    mock_loader = MagicMock()
    mock_loader.load.return_value = [mock_doc]

    mocker.patch("langchain_community.document_loaders.S3FileLoader", return_value=mock_loader)

    workspace = {"use_custom_loaders": False}
    result = parse_document(workspace, "test-bucket", "test.pdf")

    assert result == "PDF content from S3FileLoader"


@mock_aws
def test_parse_document_non_pdf_with_custom_loader_enabled(mocker):
    # Create S3 bucket and object in mocked environment
    s3_client = boto3.client("s3", region_name="us-east-1")
    s3_client.create_bucket(Bucket="test-bucket")
    s3_client.put_object(Bucket="test-bucket", Key="test.docx", Body=b"fake docx content")
    
    # Mock S3FileLoader for non-PDF files even when custom loaders are enabled
    mock_doc = MagicMock()
    mock_doc.page_content = "DOCX content from S3FileLoader"
    mock_loader = MagicMock()
    mock_loader.load.return_value = [mock_doc]

    mocker.patch("langchain_community.document_loaders.S3FileLoader", return_value=mock_loader)

    workspace = {"use_custom_loaders": True}
    result = parse_document(workspace, "test-bucket", "test.docx")

    assert result == "DOCX content from S3FileLoader"


def test_split_content_recursive_strategy(mocker):
    chunk_size = 500
    chunk_overlap = 50              # Overlap 목표치
    chunk_overlap_test_target = 40  # Overlap 테스트 수치 (이 수치 만큼 겹치면 통과)

    # Mock workspace and document
    workspace = {
        "chunking_strategy": "recursive",
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "use_custom_loaders": False
    }
    document = {"document_id": "test-doc-id"}

    # Test content
    content = ""
    for i in range(100):
        content += f'{i+1}) This is a test content. '  # Create content long enough to be split

    # Call the function
    result = split_content(workspace, document, content)

    # Verify results
    assert isinstance(result, list)
    assert len(result) > 0
    # Check that chunks are not larger than chunk_size
    for chunk in result:
        assert len(chunk) <= workspace["chunk_size"]

    # Verify content

    result_length = len(result)
    assert result_length == 7  # 7개의 청크로 나뉘어 짐

    chunk_lengths = [len(result[i]) for i in range(result_length)]
    assert chunk_lengths == [498, 495, 495, 495, 495, 495, 100]

    # Verify properties

    for i in range(result_length):
        # 청크의 크기가 최대치 이하인 지 확인
        assert len(result[i]) <= chunk_size
        # 다음 청크의 앞 부분이 이전 청크에 있는 지 (Overlap이 발생 하는지) 확인
        if i < result_length - 1:
            assert result[i + 1][:chunk_overlap_test_target] in result[i]


def test_split_content_semantic_strategy(mocker):
    # Mock the SemanticChunkerBedrockEmbeddings and its dependencies
    mocker.patch(
        'genai_core.chunking_strategies.semantic.SemanticChunkerBedrockEmbeddings',
        return_value=MagicMock(bedrock_embeddings=MagicMock())
    )

    # Mock workspace and document
    workspace = {
        "chunking_strategy": "semantic",
        "chunk_size": 500,
        "chunk_overlap": 50,
        "breakpoint_threshold_amount": 90.0,
        "embedding_model": "amazon.titan-embed-text-v2:0",
        "use_custom_loaders": False
    }
    document = {"document_id": "test-doc-id"}

    # Test content
    # noinspection SpellCheckingInspection
    content = '인공지능은 현대 사회의 다양한 분야에 빠르게 확산되고 있습니다. 의료 분야에서는 환자의 진단을 보조하거나 신약 개발을 가속화하는 데 활용되며, 금융 분야에서는 이상 거래 탐지나 투자 전략 최적화에 사용됩니다. 또한, 제조업에서는 불량품을 실시간으로 감지하거나 생산 라인을 자동화하는 데 기여하고 있습니다. 이처럼 인공지능은 반복적이고 복잡한 업무를 자동화함으로써 인간의 부담을 줄이고, 보다 창의적인 작업에 집중할 수 있도록 도와줍니다. 그러나 동시에 알고리즘의 편향성, 개인정보 보호, 일자리 대체와 같은 윤리적 문제들도 함께 제기되고 있습니다. 따라서 인공지능 기술을 도입할 때는 기술적 효율성뿐만 아니라 사회적 영향에 대한 균형 있는 접근이 필요합니다.'

    # Mock the SemanticChunkerWithMaxChunkLength.split_text method
    # noinspection SpellCheckingInspection
    mock_split_text = mocker.patch(
        'genai_core.chunking_strategies.semantic.SemanticChunkerWithMaxChunkLength.split_text',
        return_value=[
            '인공지능은 현대 사회의 다양한 분야에 빠르게 확산되고 있습니다. 의료 분야에서는 환자의 진단을 보조하거나 신약 개발을 가속화하는 데 활용되며, 금융 분야에서는 이상 거래 탐지나 투자 전략 최적화에 사용됩니다. 또한, 제조업에서는 불량품을 실시간으로 감지하거나 생산 라인을 자동화하는 데 기여하고 있습니다.',
            '이처럼 인공지능은 반복적이고 복잡한 업무를 자동화함으로써 인간의 부담을 줄이고, 보다 창의적인 작업에 집중할 수 있도록 도와줍니다. 그러나 동시에 알고리즘의 편향성, 개인정보 보호, 일자리 대체와 같은 윤리적 문제들도 함께 제기되고 있습니다. 따라서 인공지능 기술을 도입할 때는 기술적 효율성뿐만 아니라 사회적 영향에 대한 균형 있는 접근이 필요합니다.',
        ]
    )

    # Call the function
    result = split_content(workspace, document, content)

    # Verify results
    assert isinstance(result, list)
    assert len(result) == 2
    # noinspection SpellCheckingInspection
    assert result == [
        '인공지능은 현대 사회의 다양한 분야에 빠르게 확산되고 있습니다. 의료 분야에서는 환자의 진단을 보조하거나 신약 개발을 가속화하는 데 활용되며, 금융 분야에서는 이상 거래 탐지나 투자 전략 최적화에 사용됩니다. 또한, 제조업에서는 불량품을 실시간으로 감지하거나 생산 라인을 자동화하는 데 기여하고 있습니다.',
        '이처럼 인공지능은 반복적이고 복잡한 업무를 자동화함으로써 인간의 부담을 줄이고, 보다 창의적인 작업에 집중할 수 있도록 도와줍니다. 그러나 동시에 알고리즘의 편향성, 개인정보 보호, 일자리 대체와 같은 윤리적 문제들도 함께 제기되고 있습니다. 따라서 인공지능 기술을 도입할 때는 기술적 효율성뿐만 아니라 사회적 영향에 대한 균형 있는 접근이 필요합니다.',
    ]
    mock_split_text.assert_called_once()

COLLECTION_NAME = "ax-on-mastery-aoss-collection"

AOSS_NETWORK_SECURITY_POLICY = f"""
    [
      {{
        "Rules": [
          {{
            "ResourceType": "collection",
            "Resource": ["collection/{COLLECTION_NAME}"]
          }}
        ],
        "AllowFromPublic": true
      }},
      {{
        "Rules": [
          {{
            "ResourceType": "dashboard",
            "Resource": ["collection/{COLLECTION_NAME}"]
          }}
        ],
        "AllowFromPublic": true
      }}
    ]
"""


AOSS_ENCRYPTION_SECURITY_POLICY = """
    {
        "Rules":[
            {
                "ResourceType":"collection",
                "Resource":[
                    "collection/ax-on-mastery-aoss-collection"
                ]
            }
        ],
        "AWSOwnedKey":true,
        "KmsARN":""
    }
"""


AOSS_DATA_ACCESS_POLICY = f"""
    [
      {{
        "Rules": [
          {{
            "ResourceType": "index",
            "Resource": ["index/{COLLECTION_NAME}/*"],
            "Permission": ["aoss:*"]
          }},
          {{
            "ResourceType": "collection",
            "Resource": ["collection/{COLLECTION_NAME}"],
            "Permission": ["aoss:*"]
          }}
        ],
        "Principal": ["*"]
      }}
    ]
"""


def test_split_content_hierarchical_strategy(mocker):
    parent_chunk_size = 4000
    parent_chunk_overlap = 400
    child_chunk_size = 1000
    child_chunk_overlap = 100

    # Mock workspace and document
    workspace_id = str(uuid.uuid4())
    workspace = {
        "workspace_id": workspace_id,
        "engine": "opensearch",
        "embeddings_model_provider": "bedrock",
        "embeddings_model_name": "amazon.titan-embed-text-v2:0",
        "chunking_strategy": "hierarchical",
        "parent_chunk_size": parent_chunk_size,
        "parent_chunk_overlap": parent_chunk_overlap,
        "child_chunk_size": child_chunk_size,
        "child_chunk_overlap": child_chunk_overlap,
        "use_custom_loaders": False
    }

    # Some variables to prepare test contents.
    # aws_region = os.environ.get("AWS_REGION", "ap-northeast-2")
    # For testing purposes, we can hardcode the region.
    aws_region = "ap-northeast-2"
    upload_bucket_name = os.environ.get("UPLOAD_BUCKET_NAME", "upload-bucket")
    file_path = "./YOUTH_PLM_P010002293_DA001_20241230185846000064.pdf"
    extension = os.path.splitext(file_path)[-1].lower()
    file_name = os.path.basename(file_path)

    # Test the split_content function with hierarchical strategy.
    try:
        with mock_aws():
            s3_client = boto3.client("s3", region_name=aws_region)
            s3_client.create_bucket(
                Bucket=upload_bucket_name,
                CreateBucketConfiguration={"LocationConstraint": aws_region}
            )
            # Upload the file to S3
            s3_client.upload_file(
                Filename=file_path,
                Bucket=upload_bucket_name,
                Key=file_name
            )
            print(s3_client.list_objects_v2(Bucket=upload_bucket_name))

            if extension == ".txt":
                object = s3_client.get_object(
                    Bucket=upload_bucket_name,
                    Key=file_name
                )
                conetnt = object["Body"].read().decode("utf-8")
            else:
                use_custom_loaders = workspace.get("use_custom_loaders", False)
                if extension == ".pdf" and use_custom_loaders:
                    # If PDF file and custom loader is enabled, use custom loader.
                    loader = CustomPDFLoader(upload_bucket_name, file_name)
                    docs = loader.load()
                    content = "\n".join(doc.page_content for doc in docs)
                else:
                    # Otherwise, use default S3 loader.
                    loader = S3FileLoader(upload_bucket_name, file_name)
                    print(f"Using default S3FileLoader for {file_name}")
                    docs = loader.load()
                    content = docs[0].page_content if docs else ""

        # Print the first 200 characters
        print(f"Content loaded from {file_name}: {content[:200]}...")

        # Call the function
        document_id = str(uuid.uuid4())
        document = {
            "workspace_id": workspace_id,
            "document_id": document_id,
            "document_type": "file",
            "document_sub_type": None,
            "path": file_name + extension,
            "title": file_name + extension,
        }
        chunks = split_content(workspace, document, content)

        # Mock necessary functions for testing.
        mocker.patch(
            "genai_core.embeddings.get_embeddings_model",
            return_value=MagicMock()
        )

        # Add chunks to the workspace, currently implemented with OpenSearch support.
        with mock_aws():
            processing_bucket_name = os.environ.get("PROCESSING_BUCKET_NAME", "processing-bucket")
            s3_client = boto3.client("s3", region_name=aws_region)
            s3_client.create_bucket(
                Bucket=processing_bucket_name,
                CreateBucketConfiguration={"LocationConstraint": aws_region}
            )

            # (Inside store_chunks) Patch the S3 resource to use the mocked S3 client.
            mocked_s3 = boto3.resource("s3", region_name=aws_region)
            mocker.patch("genai_core.chunks.s3", mocked_s3)

            # (Inside store_chunks) Patch the embeddings model to return a mock value.
            mock_1024d_embeddings = [[0.1 * (i % 10) for i in range(1024)] for _ in range(10)]
            mocker.patch(
                "genai_core.embeddings.generate_embeddings",
                return_value=mock_1024d_embeddings
            )

            # Below is the code to mock an OpenSearch serverless collection, but it is not perfect as Moto does not fully support OpenSearch serverless yet.
            # (Inside store_chunks) Create OpenSearch serverless collection.
            aoss_client = boto3.client("opensearchserverless", region_name=aws_region)
            aoss_client.create_security_policy(
                name=f"ax-on-mastery-aoss-collection-network-security-policy",
                policy=AOSS_NETWORK_SECURITY_POLICY,
                type="network"
            )
            aoss_client.create_security_policy(
                name=f"ax-on-mastery-aoss-collection-security-policy",
                policy=AOSS_ENCRYPTION_SECURITY_POLICY,
                type="encryption"
            )
            # create_access_policy() not implemented in Moto yet.
            # aoss_client.create_access_policy(
            #     name=f"ax-on-mastery-aoss-collection-access-policy",
            #     policy=AOSS_DATA_ACCESS_POLICY,
            #     type="data",
            # )
            create_collection_response = aoss_client.create_collection(
                clientToken="abc111",
                description=f"Collection for AxOnMastery AOSS collection",
                name=f"ax-on-mastery-aoss-collection",
                standbyReplicas="ENABLED",
                tags=[
                    {"key": "workspace_id", "value": workspace_id},
                ],
                type="VECTORSEARCH"
            )
            # Wait for the collection to be created.
            get_collection_response = aoss_client.batch_get_collection(
                names=[f"ax-on-mastery-aoss-collection"]
            )
            while (get_collection_response['collectionDetails'][0]['status']) == 'CREATING':
                print('Creating collection...')
                time.sleep(10)
                get_collection_response = aoss_client.batch_get_collection(
                    names=[f"ax-on-mastery-aoss-collection"]
                )
            print(f"Collection created: {get_collection_response['collectionDetails']}")
            # Extract the collection endpoint from the response.
            aoss_host = (get_collection_response['collectionDetails'][0]['collectionEndpoint'])
            aoss_final_host = aoss_host.replace("https://", "").replace("/", "")
            print(f"AOSS Collection Endpoint: {aoss_final_host}")

            mocker.patch("genai_core.opensearch.client.OPEN_SEARCH_COLLECTION_ENDPOINT", aoss_host)
            # End of OpenSearch serverless collection mocking.

            parent_chunk_mock_result = {"removed_vectors": 0, "added_vectors": len(chunks["parent_chunks"])}
            child_chunks_by_parent = chunks["child_chunks_by_parent"]
            child_chunk_ids = []
            child_chunk_texts = []
            for parent_id, child_chunks in child_chunks_by_parent.items():
                # Add prefix "child/" to each child chunk ID to hold S3 path prefix.
                child_chunk_ids.extend([f"hierarchical/{parent_id}/{child_chunk['id']}" for child_chunk in child_chunks])
                child_chunk_texts.extend([child_chunk["text"] for child_chunk in child_chunks])
            child_chunk_mock_result = {"removed_vectors": 0, "added_vectors": len(child_chunk_ids)}

            # Create a mock function that returnes diffrent values on successful calls
            mock_add_chunks = MagicMock(side_effect=[parent_chunk_mock_result, child_chunk_mock_result])

            # Patch genai_core.opensearch.chunks.add_chunks_open_search function.
            mocker.patch("genai_core.opensearch.chunks.add_chunks_open_search", mock_add_chunks)

            # Patch genai_core.documents.set_document_vectors to return None (void function)
            mocker.patch("genai_core.documents.set_document_vectors", return_value=None)

            # Create a mock for the store_chunks.
            store_chunks(
                workspace=workspace,
                document=document,
                document_sub_id=None,
                chunks=chunks,
                chunk_complements=None,
                replace=True
            )

        # Verify the type is dict, as hierarchical strategy returns a dict.
        assert isinstance(chunks, dict)
        # Verify that all the lengths of parent chunks are greater than 0 and less than or equal to parent_chunk_size.
        for parent_chunk in chunks["parent_chunks"]:
            assert len(parent_chunk["text"]) > 0
            assert len(parent_chunk["text"]) <= parent_chunk_size
        # Verify that all the lengths of child chunks are greater than 0 and less than or equal to child_chunk_size.
        for parent_id, child_chunks in chunks["child_chunks_by_parent"].items():
            for child_chunk in child_chunks:
                assert len(child_chunk["text"]) > 0
                assert len(child_chunk["text"]) <= child_chunk_size

    except Exception as e:
        print(f"Error while testing hierarchical strategy: {e}")
        raise e


def test_split_content_unsupported_strategy():
    # Mock workspace and document with unsupported strategy
    workspace = {
        "chunking_strategy": "unsupported",
        "chunk_size": 500,
        "chunk_overlap": 50
    }
    document = {"document_id": "test-doc-id"}
    content = "This is a test content."

    # Verify that an error is raised for unsupported strategy
    with pytest.raises(ValueError, match="Chunking strategy 'unsupported' not supported or not found"):
        split_content(workspace, document, content)


def test_split_content_with_custom_loaders_and_augmentation(mocker):
    # Mock environment variable
    mocker.patch("genai_core.chunks.AUGMENT_CHUNKS", True)

    # Mock the augment_chunk function
    mocker.patch(
        "genai_core.chunks.augment_chunk",
        side_effect=lambda chunk, doc: f"Augmented: {chunk}"
    )

    # Mock workspace and document
    workspace = {
        "chunking_strategy": "recursive",
        "chunk_size": 500,
        "chunk_overlap": 50,
        "use_custom_loaders": True
    }
    document = {"document_id": "test-doc-id"}

    # Test content that will be split into multiple chunks
    content = "This is a test content. " * 100

    # Call the function
    result = split_content(workspace, document, content)

    # Verify results
    assert isinstance(result, list)
    assert len(result) > 0
    # Check that all chunks are augmented
    for chunk in result:
        assert chunk.startswith("Augmented: ")


def test_split_content_null_character_replacement():
    # Mock workspace and document
    workspace = {
        "chunking_strategy": "recursive",
        "chunk_size": 500,
        "chunk_overlap": 50,
        "use_custom_loaders": False
    }
    document = {"document_id": "test-doc-id"}

    # Test content with null characters
    content = "This is a test\x00 with null characters\x00."

    # Call the function
    result = split_content(workspace, document, content)

    # Verify results
    assert isinstance(result, list)
    assert len(result) == 1
    # Check that null characters are replaced
    assert "\x00" not in result[0]
    assert "\uFFFD" in result[0]


def test_list_chunking_strategies():
    # Call the function
    result = list_chunking_strategies()

    # Verify results
    assert isinstance(result, list)
    assert len(result) == 3  # RecursiveChunkingStrategy, SemanticChunkingStrategy and HierarchicalChunkingStrategy

    # Check structure of each strategy
    for strategy in result:
        assert isinstance(strategy, dict)
        assert "name" in strategy
        assert "display_name" in strategy
        assert "description" in strategy
        assert "parameters" in strategy

    # Verify specific strategies are present
    strategy_names = [s["name"] for s in result]
    assert "recursive" in strategy_names
    assert "semantic" in strategy_names
    assert "hierarchical" in strategy_names
