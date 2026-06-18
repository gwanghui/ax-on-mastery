import json
import os
from typing import Optional, List, Dict, Any, Type, Union
from aws_lambda_powertools import Logger
import boto3

from genai_core.chunking.chunking_strategies import ChunkingStrategyRegistry
from genai_core.chunking.chunking_strategies.base import ChunkingStrategy
from genai_core.parsing.parsing_strategies.registry import ParsingStrategyRegistry
from genai_core.parsing.parsing_strategies.base import ParsingStrategy

logger = Logger(__name__)

# (2025-05-25) KSH: 커스텀 로더 사용 시 청크 증강 여부를 환경 변수로 설정 (기본값: false)
AUGMENT_CHUNKS = os.environ.get("AUGMENT_CHUNKS", "false").lower() == "true"

s3 = boto3.client("s3")


def list_chunking_strategies() -> list[dict]:
    """
    List all available chunking strategies with their metadata.

    returns:
        List of dictionaries, each containing information about a chunking strategy:
    """

    all_chunking_registries: Dict[str, Type[ChunkingStrategy]] = ChunkingStrategyRegistry.get_all_strategies()

    chunking_strategies = []
    for strategy_name, cls in all_chunking_registries.items():
        if not issubclass(cls, ChunkingStrategy):
            continue
        chunking_strategies.append(
            {
                "name": cls.get_strategy_name(),
                "display_name": cls.get_strategy_display_name(),
                "description": cls.get_strategy_description(),
                "priority": cls.get_priority(),
                "target_parsing_strategies": cls.get_target_parsing_strategies(),
                "parameters": cls.get_parameters_spec(),
            }
        )

    # Sort strategies by priority (lower number = higher priority)
    chunking_strategies.sort(key=lambda x: x["priority"])
    return chunking_strategies


def list_parsing_strategies() -> list[dict]:
    """
    List all available parsing strategies with their metadata.

    returns:
        List of dictionaries, each containing information about a parsing strategy:
    """

    all_parsing_registries: Dict[str, Type[ParsingStrategy]] = ParsingStrategyRegistry.get_all_strategies()

    parsing_strategies = []
    for strategy_name, cls in all_parsing_registries.items():
        if not issubclass(cls, ParsingStrategy):
            continue
        parsing_strategies.append(
            {
                "name": cls.get_strategy_name(),
                "display_name": cls.get_strategy_display_name(),
                "description": cls.get_strategy_description(),
                "priority": cls.get_priority(),
                "parameters": cls.get_parameters_spec(),
            }
        )

    # Sort strategies by priority (lower number = higher priority)
    parsing_strategies.sort(key=lambda x: x["priority"])
    return parsing_strategies


def parse_document(workspace: dict, s3_bucket_name: str, s3_object_key: str, **kwargs) -> Union[str, Any]:
    """
    Parse document content using the specified parsing strategy.

    Args:
        workspace (dict): Workspace configuration containing parsing strategy settings.
        s3_bucket_name (str): Name of the S3 bucket containing the document.
        s3_object_key (str): S3 object key (path) of the document to parse.

    Returns:
        Union[str, Any]: Parsed document content. Most strategies return str,
                        but some (like ragx) may return custom result objects
                        (e.g., RagXParseResult with documents, raw_content_list, etc.).

                        For backward compatibility:
                        - If result is a string: use it directly
                        - If result is RagXParseResult: extract needed data appropriately
                        - Downstream code should handle both cases
    """

    strategy_name = workspace.get("parsing_strategy", "default")

    # (2025-11-11) KSH: For backward compatibility with old-style "use_custom_loaders" flag.
    use_custom_loaders = workspace.get("use_custom_loaders", False)
    if use_custom_loaders and strategy_name == "default":
        strategy_name = "custom_pdf"

    strategy_cls = ParsingStrategyRegistry.get_strategy(strategy_name)

    content = strategy_cls.parse_document(
        s3_bucket_name,
        s3_object_key,
        workspace=workspace     # (2026-01-03) KSH: 워크스페이스를 다운스트림 호출 경로로 전달 (여러 설정값들에 대한 마샬링 객체)
    )

    return content

def save_intermediate_documents(workspace: dict, document: dict, processing_bucket_name: str, document_sub_id: Optional[str]):
    """
    Save intermediate documents in S3 based on the workspace's parsing strategy.

    Args:
        workspace (dict): Workspace configuration containing parsing strategy settings.
        document (dict): Document metadata.
        processing_bucket_name (str): S3 bucket name for storing intermediate files.
        document_sub_id (Optional[str]): Sub ID for the document, if applicable.
    """
    strategy_name = workspace.get("parsing_strategy", "default")
    # Backward compatibility: If "use_custom_loaders" is true and strategy is "default", use "custom_pdf"
    # TODO: Apply DRY!
    use_custom_loaders = workspace.get("use_custom_loaders", False)
    if use_custom_loaders and strategy_name == "default":
        strategy_name = "custom_pdf"

    strategy_cls = ParsingStrategyRegistry.get_strategy(strategy_name)

    strategy_cls.save_intermediate_documents(workspace, document, processing_bucket_name, document_sub_id)
    
def split_content(workspace: dict, document: dict, content: Union[str, Any]) -> List[str] | Dict[str, Any]:
    """
    Split the content into chunks based on the workspace's chunking strategy.

    (2025-07-27) KSH: Applied chunking strategy reorganization to support flexible chunking strategies.

    Args:
        workspace (dict): Workspace configuration containing chunking strategy and parameters.
        document (dict): Document metadata.
        content (Union[str, Any]): The content to be split into chunks.
                                   Can be a string (from traditional parsers) or
                                   RagXParseResult (from ragx parser).
    """

    strategy_name = workspace["chunking_strategy"]
    use_custom_loaders = workspace.get("use_custom_loaders", False)  # custom loader 옵션 확인

    strategy_cls = ChunkingStrategyRegistry.get_strategy(strategy_name)

    # 청킹 전략 클래스에서 정의된 파라미터 스펙을 순회하며 워크스페이스에서 해당 값들을 추출
    # 파라미터 이름을 키로 하여 워크스페이스에서 값을 가져와 params 딕셔너리에 저장
    params: dict[str, Any] = {}
    params["workspace"] = workspace     # (2026-01-03) KSH: 워크스페이스를 다운스트림 호출 경로로 전달 (여러 설정값들에 대한 마샬링 객체)
    params["document"] = document       # (2026-01-07) KSH: 문서 정보를 전달하여 workspace_id/document_id 활용 가능하도록 함
    for spec in strategy_cls.get_parameters_spec():
        params[spec['name']] = workspace[spec['name']]

    text_data = strategy_cls.split_text(content=content, **params)

    # Custom Loader가 활성화된 경우에만 chunk augmentation 적용
    # (2025-07-29) KSH 의견:
    # - 원 소스 코드 작성자인 LKH님께서는 메타데이터를 직접 청크 내용에 주입하는 방법을 택하심
    # - 하지만, 이는 청크의 내용을 변경하므로 가급적 별도의 메타데이터 필드를 활용하는 것이 좋다는 의견임
    # - TODO: 추후 메타데이터 필드를 활용한 청크 증강 방법으로 변경 필요
    # (2025-10-03) 메타데이터 추출 및 검색에 활용 진행 중...
    # (참고) "계층적 청킹 (Hiearchical)"의 경우 아래에서 text_data가 list가 아니므로 아래 if문은 적용되지 않음
    if use_custom_loaders and AUGMENT_CHUNKS and isinstance(text_data, list):
        augmented_chunks = [
            augment_chunk(chunk, document)
            for index, chunk in enumerate(text_data)
        ]
        return augmented_chunks

    return text_data


def store_chunks(
    replace: bool,
    workspace: dict,
    document: dict,
    document_sub_id: Optional[str],
    chunks: List[str] | Dict[str, Any] | List[Any],
    chunk_complements: List[str],
    path: Optional[str] = None,
):
    """
    Store chunks in the vector database and S3 based on the workspace's chunking strategy.
    (2025-07-27) KSH: Applied hierarchical chunking strategy reorganization to support parent-child relationships
    TODO:
        - (YAGNI) As of now, the most simple modification adopted to add chunks for the hierarchical chunking strategy.
        - In the future, we may need to implement a more sophisticated logic to index parent-child relationships.
    """
    chunking_strategy = workspace.get("chunking_strategy", "recursive")
    (strategy := ChunkingStrategyRegistry.get_strategy(chunking_strategy)) and \
        strategy.store_chunks(replace, workspace, document, document_sub_id, chunks, chunk_complements, path)


# DAY4_LAB2 메타데이터 활용 강의에서 청크 증강 실습으로 사용하는 코드
def augment_chunk(
    chunk: str,
    document: dict
) -> str:
    metadata = {
        # 아래 부분을 추가하여 메타데이터 활용 강의에서 청크 증강 실습으로 사용하는 코드
        "filename": document.get("title", "")
        # "created_at": document.get("created_at", "")
    }

    # 메타데이터 텍스트 생성
    metadata_text = " | ".join([f"{k}: {v}" for k, v in metadata.items() if v])

    # 청크 증강
    return f"{metadata_text}\n\n{chunk}"
