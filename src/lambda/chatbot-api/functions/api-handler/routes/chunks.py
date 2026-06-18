from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler.appsync import Router

import genai_core.chunks
from genai_core.auth import UserPermissions

logger = Logger()
tracer = Tracer()

router = Router()
permissions = UserPermissions(router)


@router.resolver(field_name="listChunkingStrategies")
@tracer.capture_method
@permissions.approved_roles([
    permissions.ADMIN_ROLE,
    permissions.WORKSPACES_MANAGER_ROLE,
    permissions.DEVELOPER_ROLE,
])
def list_chunking_strategies():
    """
    List all available chunking strategies.
    """
    chunking_strategies = genai_core.chunks.list_chunking_strategies()
    return chunking_strategies


@router.resolver(field_name="listParsingStrategies")
@tracer.capture_method
@permissions.approved_roles([
    permissions.ADMIN_ROLE,
    permissions.WORKSPACES_MANAGER_ROLE,
    permissions.DEVELOPER_ROLE,
])
def list_parsing_strategies():
    """
    List all available parsing strategies.
    """
    parsing_strategies = genai_core.chunks.list_parsing_strategies()
    print('HERE list_parsing_strategies')
    print(f'{parsing_strategies=}')
    return parsing_strategies
