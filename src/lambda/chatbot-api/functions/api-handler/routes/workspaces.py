from decimal import Decimal
from typing import Annotated, List, Optional
from common.constant import (
    SAFE_SHORT_STR_VALIDATION,
    SAFE_SHORT_STR_VALIDATION_OPTIONAL,
    SAFE_STR_MODEL_NAME_REGEX,
    SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX,
)
from common.validation import WorkspaceIdValidation
import genai_core.auth
import genai_core.types
import genai_core.kendra
import genai_core.bedrock_kb
import genai_core.parameters
import genai_core.workspaces
from pydantic import BaseModel, Field
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler.appsync import Router
from genai_core.auth import UserPermissions

tracer = Tracer()
router = Router()
logger = Logger()
permissions = UserPermissions(router)

name_regex = r"^[\w+_-]+$"

all_chunking_strategy_param_names = None
all_parsing_strategy_param_names = None


class GenericCreateWorkspaceRequest(BaseModel):
    kind: str = SAFE_SHORT_STR_VALIDATION


class CreateWorkspaceAuroraRequest(BaseModel):
    kind: str = SAFE_SHORT_STR_VALIDATION
    name: str = Field(min_length=1, max_length=100, pattern=name_regex)
    embeddingsModelProvider: str = SAFE_SHORT_STR_VALIDATION
    embeddingsModelName: str = Field(
        min_length=0, max_length=500, pattern=SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX, default=None
    )
    crossEncoderModelProvider: Optional[str] = SAFE_SHORT_STR_VALIDATION_OPTIONAL
    crossEncoderModelName: Optional[str] = Field(
        # (2026-02-04) TODO KSH: 필요하면 이 부분도 SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX 로 변경 고려
        min_length=0, max_length=500, pattern=SAFE_STR_MODEL_NAME_REGEX, default=None
    )
    languages: List[Annotated[str, SAFE_SHORT_STR_VALIDATION]]
    metric: str = SAFE_SHORT_STR_VALIDATION
    index: bool
    hybridSearch: bool
    chunkingStrategy: str = SAFE_SHORT_STR_VALIDATION
    chunkSize: int = Field(gt=100)
    chunkOverlap: int = Field(gt=0)
    useCustomLoaders: bool = False


class CreateWorkspaceOpenSearchRequest(BaseModel):
    kind: str = SAFE_SHORT_STR_VALIDATION
    name: str = Field(min_length=1, max_length=100, pattern=name_regex)
    chunkingStrategy: str = SAFE_SHORT_STR_VALIDATION
    chunkingStrategyParameters: list[dict]
    parsingStrategy: str = SAFE_SHORT_STR_VALIDATION
    parsingStrategyParameters: list[dict]
    embeddingsModelProvider: str = SAFE_SHORT_STR_VALIDATION
    embeddingsModelName: str = Field(
        min_length=0, max_length=500, pattern=SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX, default=None
    )
    crossEncoderModelProvider: Optional[str] = SAFE_SHORT_STR_VALIDATION_OPTIONAL
    crossEncoderModelName: Optional[str] = Field(
        # (2026-02-04) TODO KSH: 필요하면 이 부분도 SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX 로 변경 고려
        min_length=0, max_length=500, pattern=SAFE_STR_MODEL_NAME_REGEX, default=None
    )
    languages: List[Annotated[str, SAFE_SHORT_STR_VALIDATION]]
    vectorSearchParameters: dict = None
    advancedRag: bool
    hybridSearch: bool
    useCustomLoaders: bool = False
    extractMetadata: bool = False


class CreateWorkspaceKendraRequest(BaseModel):
    kind: str = SAFE_SHORT_STR_VALIDATION
    name: str = Field(min_length=1, max_length=100, pattern=name_regex)
    kendraIndexId: str = SAFE_SHORT_STR_VALIDATION
    useAllData: bool


class CreateWorkspaceBedrockKBRequest(BaseModel):
    kind: str = SAFE_SHORT_STR_VALIDATION
    name: str = SAFE_SHORT_STR_VALIDATION
    knowledgeBaseId: str = SAFE_SHORT_STR_VALIDATION
    hybridSearch: bool


@router.resolver(field_name="listWorkspaces")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def list_workspaces():
    workspaces = genai_core.workspaces.list_workspaces()
    ret_value = [_convert_workspace(workspace) for workspace in workspaces]

    # Agentic RAG 정보를 일괄 조회하여 매핑
    try:
        from routes.agents import get_team_manager
        tm = get_team_manager()
        if tm.catalog_table:
            cat_resp = tm.catalog_table.query(
                IndexName="byDeploymentType",
                KeyConditionExpression="deploymentType = :dt",
                ExpressionAttributeValues={":dt": "agentic_rag"},
            )
            agentic_rags = {item["workspaceId"]: item for item in cat_resp.get("Items", []) if item.get("workspaceId")}
            for ws in ret_value:
                agent = agentic_rags.get(ws["id"])
                if agent:
                    ws["agenticRagId"] = agent.get("agentCardId")
                    ws["agenticRagStatus"] = agent.get("status", "PENDING")
                    ws["agenticRagName"] = agent.get("name", "")
    except Exception as e:
        logger.warning(f"Failed to enrich workspace list with Agentic RAG info: {e}")

    return ret_value


@router.resolver(field_name="getWorkspace")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def get_workspace(workspaceId: id):
    WorkspaceIdValidation(**{"workspaceId": workspaceId})

    workspace = genai_core.workspaces.get_workspace(workspaceId)
    if not workspace:
        return None
    ret_value = _convert_workspace(workspace)
    ret_value = _enrich_with_agentic_rag_info(ret_value, workspaceId)
    return ret_value


@router.resolver(field_name="deleteWorkspace")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def delete_workspace(workspaceId: str):
    WorkspaceIdValidation(**{"workspaceId": workspaceId})

    # Workspace-as-Agent: 연결된 Agentic RAG 정리 (delete_agent_card 재사용)
    try:
        from routes.agents import get_team_manager
        user_id = genai_core.auth.get_user_id(router)
        tm = get_team_manager()
        if tm.catalog_table:
            cat_resp = tm.catalog_table.scan(
                FilterExpression="workspaceId = :wid",
                ExpressionAttributeValues={":wid": workspaceId},
            )
            for ra in cat_resp.get("Items", []):
                card_id = ra["agentCardId"]
                try:
                    # force=True: workspace 삭제 시 연결된 agent는 강제 삭제
                    tm.delete_agent_card(card_id, user_id=user_id, user_role="admin", force=True)
                except Exception as card_err:
                    logger.warning(f"Failed to delete agent card {card_id}: {card_err}")
    except Exception as e:
        if "Cannot delete" in str(e) or "referenced by teams" in str(e):
            raise
        logger.warning(f"Agentic RAG cleanup warning: {e}")

    genai_core.workspaces.delete_workspace(workspaceId)


@router.resolver(field_name="createAuroraWorkspace")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def create_aurora_workspace(input: dict):
    request = CreateWorkspaceAuroraRequest(**input)

    config = genai_core.parameters.get_config()
    ret_value = _create_workspace_aurora(request, config)
    return ret_value


@router.resolver(field_name="createOpenSearchWorkspace")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def create_open_search_workspace(input: dict):
    config = genai_core.parameters.get_config()

    request = CreateWorkspaceOpenSearchRequest(**input)
    ret_value = _create_workspace_open_search(request, config)

    return ret_value


@router.resolver(field_name="createWorkspaceAgenticRag")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE]
)
def create_workspace_agentic_rag(workspaceId: str):
    """기존 workspace에 Agentic RAG를 추가 생성."""
    WorkspaceIdValidation(**{"workspaceId": workspaceId})

    workspace = genai_core.workspaces.get_workspace(workspaceId)
    if not workspace:
        raise ValueError(f"Workspace not found: {workspaceId}")

    from routes.agents import get_team_manager
    user_id = genai_core.auth.get_user_id(router)
    tm = get_team_manager()
    ws_name = workspace.get("name", "")

    # 이미 Agentic RAG가 있는지 확인 (ConsistentRead로 정확한 결과)
    if tm.catalog_table:
        existing = tm.catalog_table.scan(
            FilterExpression="workspaceId = :wid",
            ExpressionAttributeValues={":wid": workspaceId},
            Limit=1,
            ConsistentRead=True,
        ).get("Items", [])
        if existing:
            raise ValueError("Agentic RAG already exists for this workspace")

    catalog_record = tm.create_workspace_agentic_rag(workspaceId, ws_name, user_id)
    agent_id = tm.deploy_workspace_agentic_rag(workspaceId, ws_name, user_id)

    if agent_id and tm.catalog_table:
        tm.catalog_table.update_item(
            Key={"agentCardId": catalog_record["agentCardId"]},
            UpdateExpression="SET agentCoreAgentId = :aid",
            ExpressionAttributeValues={":aid": agent_id},
        )

    ret_value = _convert_workspace(workspace)
    ret_value = _enrich_with_agentic_rag_info(ret_value, workspaceId)
    return ret_value


@router.resolver(field_name="deleteWorkspaceAgenticRag")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE]
)
def delete_workspace_agentic_rag(workspaceId: str):
    """workspace에 연결된 Agentic RAG를 삭제.

    delete_agent_card()를 재사용하여 구독 체크, team 참조 체크,
    DEPRECATED 전환 등 기존 삭제 정책을 그대로 적용.
    """
    WorkspaceIdValidation(**{"workspaceId": workspaceId})

    workspace = genai_core.workspaces.get_workspace(workspaceId)
    if not workspace:
        raise ValueError(f"Workspace not found: {workspaceId}")

    from routes.agents import get_team_manager
    user_id = genai_core.auth.get_user_id(router)
    user_roles = genai_core.auth.get_user_roles(router) or []
    user_role = "admin" if "admin" in user_roles else "user"
    tm = get_team_manager()

    if not tm.catalog_table:
        raise ValueError("Agent catalog is not configured")

    # 카탈로그에서 Agentic RAG 찾기
    cat_resp = tm.catalog_table.scan(
        FilterExpression="workspaceId = :wid",
        ExpressionAttributeValues={":wid": workspaceId},
        Limit=1,
    )
    items = cat_resp.get("Items", [])
    if not items:
        raise ValueError("No Agentic RAG found for this workspace")

    card_id = items[0]["agentCardId"]

    # delete_agent_card 재사용 (구독 체크, team 참조 체크, DEPRECATED 전환 등)
    tm.delete_agent_card(card_id, user_id=user_id, user_role=user_role, force=(user_role == "admin"))

    ret_value = _convert_workspace(workspace)
    return ret_value


@router.resolver(field_name="createKendraWorkspace")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def create_kendra_workspace(input: dict):
    config = genai_core.parameters.get_config()

    request = CreateWorkspaceKendraRequest(**input)
    ret_value = _create_workspace_kendra(request, config)
    return ret_value


@router.resolver(field_name="createBedrockKBWorkspace")
@tracer.capture_method
@permissions.approved_roles(
    [permissions.ADMIN_ROLE, permissions.WORKSPACES_MANAGER_ROLE, permissions.DEVELOPER_ROLE, permissions.CHATBOT_USER_ROLE]
)
def create_bedrock_kb_workspace(input: dict):
    config = genai_core.parameters.get_config()

    request = CreateWorkspaceBedrockKBRequest(**input)
    ret_value = _create_workspace_bedrock_kb(request, config)
    return ret_value


def _create_workspace_aurora(request: CreateWorkspaceAuroraRequest, config: dict):
    workspace_name = request.name.strip()
    embedding_models = config["rag"]["embeddingsModels"]
    cross_encoder_models = config["rag"]["crossEncoderModels"]

    embeddings_model = None
    cross_encoder_model = None
    for model in embedding_models:
        if (
                model["provider"] == request.embeddingsModelProvider
                and model["name"] == request.embeddingsModelName
        ):
            embeddings_model = model
            break

    for model in cross_encoder_models:
        if (
                model["provider"] == request.crossEncoderModelProvider
                and model["name"] == request.crossEncoderModelName
        ):
            cross_encoder_model = model
            break

    if embeddings_model is None:
        raise genai_core.types.CommonError("Embeddings model not found")

    if request.crossEncoderModelName is not None and cross_encoder_model is None:
        raise genai_core.types.CommonError("Cross encoder model not found")

    embeddings_model_dimensions = embeddings_model["dimensions"]

    if len(request.languages) == 0 or len(request.languages) > 3:
        raise genai_core.types.CommonError("Invalid languages")

    if request.metric not in ["inner", "cosine", "l2"]:
        raise genai_core.types.CommonError("Invalid metric")

    if request.chunkingStrategy not in ["recursive"]:
        raise genai_core.types.CommonError("Invalid chunking strategy")

    if request.chunkSize < 100 or request.chunkSize > 10000:
        raise genai_core.types.CommonError("Invalid chunk size")

    if request.chunkOverlap < 0 or request.chunkOverlap >= request.chunkSize:
        raise genai_core.types.CommonError("Invalid chunk overlap")

    return _convert_workspace(
        genai_core.workspaces.create_workspace_aurora(
            workspace_name=workspace_name,
            embeddings_model_provider=request.embeddingsModelProvider,
            embeddings_model_name=request.embeddingsModelName,
            embeddings_model_dimensions=embeddings_model_dimensions,
            cross_encoder_model_provider=request.crossEncoderModelProvider,
            cross_encoder_model_name=request.crossEncoderModelName,
            languages=request.languages,
            metric=request.metric,
            has_index=request.index,
            hybrid_search=request.hybridSearch,
            chunking_strategy=request.chunkingStrategy,
            chunk_size=request.chunkSize,
            chunk_overlap=request.chunkOverlap,
            use_custom_loaders=request.useCustomLoaders,
        )
    )


def _create_workspace_open_search(
        request: CreateWorkspaceOpenSearchRequest, config: dict
):
    workspace_name = request.name.strip()
    embedding_models = config["rag"]["embeddingsModels"]
    cross_encoder_models = config["rag"]["crossEncoderModels"]

    embeddings_model = None
    cross_encoder_model = None
    for model in embedding_models:
        if (
                model["provider"] == request.embeddingsModelProvider
                and model["name"] == request.embeddingsModelName
        ):
            embeddings_model = model
            break

    for model in cross_encoder_models:
        if (
                model["provider"] == request.crossEncoderModelProvider
                and model["name"] == request.crossEncoderModelName
        ):
            cross_encoder_model = model
            break

    if embeddings_model is None:
        raise genai_core.types.CommonError("Embeddings model not found")

    if request.crossEncoderModelName is not None and cross_encoder_model is None:
        raise genai_core.types.CommonError("Cross encoder model not found")

    embeddings_model_dimensions = embeddings_model["dimensions"]

    if len(request.languages) == 0 or len(request.languages) > 3:
        raise genai_core.types.CommonError("Invalid languages")

    return _convert_workspace(
        genai_core.workspaces.create_workspace_open_search(
            workspace_name=workspace_name,
            chunking_strategy=request.chunkingStrategy,
            chunking_strategy_parameters=request.chunkingStrategyParameters,
            parsing_strategy=request.parsingStrategy,
            parsing_strategy_parameters=request.parsingStrategyParameters,
            embeddings_model_provider=request.embeddingsModelProvider,
            embeddings_model_name=request.embeddingsModelName,
            embeddings_model_dimensions=embeddings_model_dimensions,
            cross_encoder_model_provider=request.crossEncoderModelProvider,
            cross_encoder_model_name=request.crossEncoderModelName,
            languages=request.languages,
            vector_search_parameters=request.vectorSearchParameters,
            advanced_rag=request.advancedRag,
            hybrid_search=request.hybridSearch,
            use_custom_loaders=request.useCustomLoaders,
            extract_metadata=request.extractMetadata
        )
    )


def _create_workspace_kendra(request: CreateWorkspaceKendraRequest, config: dict):
    workspace_name = request.name.strip()
    kendra_indexes = genai_core.kendra.get_kendra_indexes()

    kendra_index = None
    for current in kendra_indexes:
        if current["id"] == request.kendraIndexId:
            kendra_index = current
            break

    if kendra_index is None:
        raise genai_core.types.CommonError("Kendra index not found")

    return _convert_workspace(
        genai_core.workspaces.create_workspace_kendra(
            workspace_name=workspace_name,
            kendra_index=kendra_index,
            use_all_data=request.useAllData,
        )
    )


def _create_workspace_bedrock_kb(
        request: CreateWorkspaceBedrockKBRequest, config: dict
):
    workspace_name = request.name.strip()
    kbs = genai_core.bedrock_kb.list_bedrock_kbs()

    knowledge_base = None
    for current in kbs:
        if current["id"] == request.knowledgeBaseId:
            knowledge_base = current
            break

    if knowledge_base is None:
        raise genai_core.types.CommonError("Knowledge Base id not found")

    return _convert_workspace(
        genai_core.workspaces.create_workspace_bedrock_kb(
            workspace_name=workspace_name,
            knowledge_base=knowledge_base,
            hybrid_search=request.hybridSearch,
        )
    )


def _convert_workspace(workspace: dict):
    """
    워크스페이스 딕셔너리를 API 응답 형식으로 변환하는 함수

    데이터베이스에서 조회한 워크스페이스 정보를 클라이언트가 사용할 수 있는
    camelCase 형식의 딕셔너리로 변환합니다.

    Args:
        workspace (dict): 데이터베이스에서 조회한 워크스페이스 정보 (snake_case)

    Returns:
        dict: API 응답용 워크스페이스 정보 (camelCase)
    """
    global all_chunking_strategy_param_names

    # 청킹 전략 파라미터 이름들을 지연 로딩
    if all_chunking_strategy_param_names is None:
        # 순환 import 방지를 위해 함수 내부에서 import
        from genai_core.chunking.chunking_strategies import ChunkingStrategyRegistry

        all_chunking_strategy_param_names = frozenset(
            parameter['name']
            for strategy_info in ChunkingStrategyRegistry.get_strategies_info()
            for parameter in strategy_info['parameters']
        )

    # 청킹 전략 파라미터들을 camelCase로 변환하여 리스트 생성
    chunking_strategy_parameters = [
        {
            'key': _snake_to_camel(param_name),
            'value': _convert_param_value_to_string(workspace.get(param_name))
        }
        for param_name in all_chunking_strategy_param_names
        if workspace.get(param_name) is not None
    ]

    # 파싱 전략 파라미터들을 camelCase로 변환하여 리스트 생성
    parsing_strategy_parameters = []
    try:
        global all_parsing_strategy_param_names

        # 파싱 전략 파라미터 이름들을 지연 로딩
        if all_parsing_strategy_param_names is None:
            from genai_core.parsing.parsing_strategies.registry import ParsingStrategyRegistry
            all_parsing_strategy_param_names = frozenset(
                parameter['name']
                for strategy_info in ParsingStrategyRegistry.get_strategies_info()
                for parameter in strategy_info['parameters']
            )
            logger.info(f"[_convert_workspace] Loaded parsing strategy param names: {all_parsing_strategy_param_names}")

        # Debug logging
        logger.info(f"[_convert_workspace] All parsing strategy param names: {all_parsing_strategy_param_names}")
        logger.info(f"[_convert_workspace] Workspace keys: {workspace.keys()}")
        for param_name in all_parsing_strategy_param_names:
            value = workspace.get(param_name)
            logger.info(f"[_convert_workspace] Checking param '{param_name}': value={value}, type={type(value)}")

        parsing_strategy_parameters = [
            {
                'key': _snake_to_camel(param_name),
                'value': _convert_param_value_to_string(workspace.get(param_name))
            }
            for param_name in all_parsing_strategy_param_names
            if workspace.get(param_name) is not None
        ]

        logger.info(f"[_convert_workspace] Final parsing_strategy_parameters: {parsing_strategy_parameters}")
    except ImportError as e:
        # ParsingStrategyRegistry가 없는 경우 빈 리스트 반환
        logger.warning(f"[_convert_workspace] ImportError when loading ParsingStrategyRegistry: {e}")
        logger.warning("[_convert_workspace] Returning empty parsing_strategy_parameters")
    except Exception as e:
        # 기타 예외 처리
        logger.error(f"[_convert_workspace] Unexpected error when processing parsing strategy parameters: {e}")
        logger.error(f"[_convert_workspace] Exception type: {type(e)}")
        import traceback
        logger.error(f"[_convert_workspace] Traceback: {traceback.format_exc()}")

    # ------------------------------------------------------------

    kendra_index_external = workspace.get("kendra_index_external")

    # snake_case 키를 camelCase로 변환하여 반환
    return {
        "id": workspace["workspace_id"],
        "name": workspace["name"],
        "engine": workspace["engine"],
        "status": workspace["status"],
        "languages": workspace.get("languages"),
        "chunkingStrategy": workspace.get("chunking_strategy"),
        "chunkingStrategyParameters": chunking_strategy_parameters,
        "parsingStrategy": workspace.get("parsing_strategy") if workspace.get("parsing_strategy") else (
            "custom_pdf" if workspace.get("use_custom_loaders") else "default"
        ),
        "parsingStrategyParameters": parsing_strategy_parameters,
        "ragxUseGpu": workspace.get("ragx_use_gpu"),
        "embeddingsModelProvider": workspace.get("embeddings_model_provider"),
        "embeddingsModelName": workspace.get("embeddings_model_name"),
        "embeddingsModelDimensions": workspace.get("embeddings_model_dimensions"),
        "crossEncoderModelProvider": workspace.get("cross_encoder_model_provider"),
        "crossEncoderModelName": workspace.get("cross_encoder_model_name"),
        "metric": workspace.get("metric"),
        "index": workspace.get("has_index"),
        "useCustomLoaders": workspace.get("use_custom_loaders"),
        "extractMetadata": workspace.get("extract_metadata"),
        "advancedRag": workspace.get("advanced_rag"),
        "hybridSearch": workspace.get("hybrid_search"),
        "chunkSize": workspace.get("chunk_size"),
        "chunkOverlap": workspace.get("chunk_overlap"),
        "breakpointThresholdAmount": workspace.get("breakpoint_threshold_amount", 0.0),
        "parentChunkSize": workspace.get("parent_chunk_size", 0),
        "parentChunkOverlap": workspace.get("parent_chunk_overlap", 0),
        "childChunkSize": workspace.get("child_chunk_size", 0),
        "childChunkOverlap": workspace.get("child_chunk_overlap", 0),
        "maxSectionHeaderLevel": workspace.get("max_section_header_level", 0),
        "vectors": workspace.get("vectors", 0),
        "documents": workspace.get("documents", 0),
        "aossEngine": workspace.get("aoss_engine"),
        "hasIndex": workspace.get("has_index"),
        "formatVersion": workspace.get("format_version"),
        "sizeInBytes": workspace.get("size_in_bytes"),
        "kendraIndexId": workspace.get("kendra_index_id"),
        "kendraIndexExternal": kendra_index_external,
        "kendraUseAllData": workspace.get("kendra_use_all_data", kendra_index_external),
        "knowledgeBaseId": workspace.get("knowledge_base_id"),
        "knowledgeBaseExternal": workspace.get("knowledge_base_external"),
        "createdAt": workspace.get("created_at"),
        "updatedAt": workspace.get("updated_at"),
    }


def _enrich_with_agentic_rag_info(result: dict, workspace_id: str) -> dict:
    """workspace에 연결된 Agentic RAG 정보를 조회하여 결과에 추가."""
    try:
        from routes.agents import get_team_manager
        tm = get_team_manager()
        if not tm.catalog_table:
            logger.info(f"[enrich] catalog_table is None for workspace {workspace_id}")
            return result

        cat_resp = tm.catalog_table.scan(
            FilterExpression="workspaceId = :wid",
            ExpressionAttributeValues={":wid": workspace_id},
            Limit=1,
        )
        items = cat_resp.get("Items", [])
        logger.info(f"[enrich] workspace={workspace_id}, found={len(items)} catalog items")
        if items:
            agent = items[0]
            result["agenticRagId"] = agent.get("agentCardId")
            result["agenticRagStatus"] = agent.get("status", "PENDING")
            result["agenticRagName"] = agent.get("name", "")
    except Exception as e:
        logger.warning(f"Failed to enrich Agentic RAG info: {e}")
    return result

def _snake_to_camel(snake_str: str) -> str:
    """
    snake_case 문자열을 camelCase로 변환하는 함수

    Args:
        snake_str (str): snake_case 형식의 문자열

    Returns:
        str: camelCase 형식으로 변환된 문자열
    """
    components = snake_str.split('_')
    return components[0] + ''.join(word.capitalize() for word in components[1:])


def _convert_param_value_to_string(value) -> str:
    """
    파라미터 값을 문자열로 변환하는 함수

    Boolean 값은 "true"/"false" (소문자)로 변환하여 프론트엔드와 일관성 유지

    Args:
        value: 변환할 값 (any type)

    Returns:
        str: 문자열로 변환된 값
    """
    if isinstance(value, bool):
        # Python boolean True/False를 "true"/"false" (소문자)로 변환
        return "true" if value else "false"
    return str(value)
