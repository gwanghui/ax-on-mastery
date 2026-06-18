"""
Agent Card Schema v1.0

A2A 프로토콜의 /.well-known/agent-card.json과 정합되는 확장 스키마.
Enterprise marketplace에서 Agent 등록/발견/구독에 사용.

References:
- A2A Protocol: https://a2acn.com/en/docs/concepts/agentcard/
- AWS AgentCore A2A: https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-a2a-protocol-contract.html
"""

import re
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# --- Enums ---

class AuthMethod(str, Enum):
    BEARER = "Bearer"
    API_KEY = "ApiKey"
    OAUTH2_CLIENT_CREDENTIALS = "OAuth2_ClientCredentials"
    AWS_SIGV4 = "AWS_SigV4"
    # ax-on-mastery가 발급하는 구독 기반 JWT (ES256, JWKS 로컬 검증)
    # 외부 agent는 issuer + jwksUri + audience(=agentCardId)로 토큰 검증
    JWT_BEARER = "JWT_Bearer"


class DataClassification(str, Enum):
    PUBLIC = "public_data"
    INTERNAL = "internal_data"
    CONFIDENTIAL = "confidential"


class CostModelType(str, Enum):
    FREE = "free"
    PER_INVOCATION = "per_invocation"
    SUBSCRIPTION = "subscription"
    USAGE = "usage"


class DeploymentType(str, Enum):
    AGENTCORE = "agentcore"
    EXTERNAL = "external"
    AGENT_TEAM = "agent_team"
    WORKSPACE_RAG = "agentic_rag"


class AgentStatus(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    UNHEALTHY = "UNHEALTHY"
    SUSPENDED = "SUSPENDED"
    DEPRECATED = "DEPRECATED"


class HealthStatus(str, Enum):
    HEALTHY = "HEALTHY"
    UNHEALTHY = "UNHEALTHY"
    SUSPENDED = "SUSPENDED"
    UNKNOWN = "UNKNOWN"


# --- Sub-models ---

SEMVER_PATTERN = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)


class AgentSkill(BaseModel):
    """A2A 호환 skill 정의"""
    id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1, max_length=2000)
    tags: List[str] = Field(default_factory=list, max_length=20)
    examples: Optional[List[str]] = None
    input_modes: Optional[List[str]] = Field(None, alias="inputModes")
    output_modes: Optional[List[str]] = Field(None, alias="outputModes")

    model_config = {"populate_by_name": True}


class AgentEndpoint(BaseModel):
    """Agent 엔드포인트 정보"""
    url: str = Field(..., min_length=1, max_length=2048)
    protocol: str = Field(default="MCP/1.0", max_length=50)
    health_check: Optional[str] = Field(None, alias="healthCheck", max_length=2048)

    model_config = {"populate_by_name": True}

    @field_validator("url", "health_check")
    @classmethod
    def validate_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        # ARN 형식 허용 (AgentCore Runtime, agent_team 등)
        if v.startswith("arn:"):
            return v
        if not (v.startswith("https://") or v.startswith("http://localhost")):
            raise ValueError("URL must use HTTPS (http://localhost allowed for dev)")
        return v


class AgentAuthentication(BaseModel):
    """Agent 인증 방식"""
    method: AuthMethod
    header_name: Optional[str] = Field(None, alias="headerName", max_length=100)
    token_endpoint: Optional[str] = Field(None, alias="tokenEndpoint", max_length=2048)
    scopes: Optional[List[str]] = None

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def validate_auth_config(self):
        if self.method == AuthMethod.OAUTH2_CLIENT_CREDENTIALS and not self.token_endpoint:
            raise ValueError("tokenEndpoint is required for OAuth2_ClientCredentials")
        return self


class AgentSLA(BaseModel):
    """Agent SLA 선언"""
    availability: Optional[str] = Field(None, max_length=10)
    p50_latency_ms: Optional[int] = Field(None, alias="p50LatencyMs", ge=0)
    p99_latency_ms: Optional[int] = Field(None, alias="p99LatencyMs", ge=0)
    max_concurrent_tasks: Optional[int] = Field(None, alias="maxConcurrentTasks", ge=1)

    model_config = {"populate_by_name": True}


class AgentCostModel(BaseModel):
    """Agent 비용 모델 (enterprise 내부용이므로 선택적)"""
    type: CostModelType = CostModelType.FREE
    base_cost_usd: Optional[float] = Field(None, alias="baseCostUsd", ge=0)
    compute_cost_per_minute_usd: Optional[float] = Field(
        None, alias="computeCostPerMinuteUsd", ge=0
    )

    model_config = {"populate_by_name": True}


class AgentOwner(BaseModel):
    """Agent 소유자 정보"""
    team: str = Field(..., min_length=1, max_length=200)
    contact: Optional[str] = Field(None, max_length=200)

    model_config = {"populate_by_name": True}



# --- Main Agent Card Model (Registration Input) ---

class AgentCardInput(BaseModel):
    """
    Agent Card 등록/업데이트 시 사용자가 제출하는 입력 스키마.
    A2A 프로토콜의 AgentCard와 정합되며, enterprise 확장 필드를 포함.
    """
    name: str = Field(..., min_length=1, max_length=200)
    version: str = Field(..., min_length=1, max_length=30)
    description: str = Field(..., min_length=1, max_length=5000)
    endpoint: AgentEndpoint
    skills: List[AgentSkill] = Field(default_factory=list, max_length=50)
    authentication: Optional[AgentAuthentication] = None
    input_schema: Optional[Dict[str, Any]] = Field(None, alias="inputSchema")
    output_schema: Optional[Dict[str, Any]] = Field(None, alias="outputSchema")
    sla: Optional[AgentSLA] = None
    cost_model: Optional[AgentCostModel] = Field(None, alias="costModel")
    data_classification: DataClassification = Field(
        DataClassification.INTERNAL, alias="dataClassification"
    )
    owner: AgentOwner
    tags: List[str] = Field(default_factory=list, max_length=30)

    # A2A 호환 필드
    default_input_modes: List[str] = Field(
        default_factory=lambda: ["text"], alias="defaultInputModes"
    )
    default_output_modes: List[str] = Field(
        default_factory=lambda: ["text"], alias="defaultOutputModes"
    )
    protocol_version: str = Field(default="0.3.0", alias="protocolVersion")

    model_config = {"populate_by_name": True}

    @field_validator("version")
    @classmethod
    def validate_semver(cls, v: str) -> str:
        if not SEMVER_PATTERN.match(v):
            raise ValueError(
                f"Version must follow semantic versioning (Major.Minor.Patch): {v}"
            )
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not re.match(r"^[\w\u0020-\u9fff\-_.]+$", v):
            raise ValueError("Name contains invalid characters")
        return v


# --- Catalog Record (stored in DynamoDB) ---

class AgentCatalogRecord(BaseModel):
    """
    AgentCatalogTable에 저장되는 전체 레코드.
    AgentCardInput + 시스템 관리 필드.
    """
    agent_card_id: str = Field(alias="agentCardId")
    name: str
    version: str
    description: str
    endpoint: AgentEndpoint
    skills: List[AgentSkill] = Field(default_factory=list)
    authentication: Optional[AgentAuthentication] = None
    input_schema: Optional[Dict[str, Any]] = Field(None, alias="inputSchema")
    output_schema: Optional[Dict[str, Any]] = Field(None, alias="outputSchema")
    sla: Optional[AgentSLA] = None
    cost_model: Optional[AgentCostModel] = Field(None, alias="costModel")
    data_classification: DataClassification = Field(alias="dataClassification")
    owner: AgentOwner
    tags: List[str] = Field(default_factory=list)
    default_input_modes: List[str] = Field(
        default_factory=lambda: ["text"], alias="defaultInputModes"
    )
    default_output_modes: List[str] = Field(
        default_factory=lambda: ["text"], alias="defaultOutputModes"
    )

    # 시스템 관리 필드
    status: AgentStatus = AgentStatus.PENDING
    health_status: HealthStatus = Field(HealthStatus.UNKNOWN, alias="healthStatus")
    deployment_type: DeploymentType = Field(alias="deploymentType")
    agentcore_agent_id: Optional[str] = Field(None, alias="agentCoreAgentId")
    workspace_id: Optional[str] = Field(None, alias="workspaceId")
    team_id: Optional[str] = Field(None, alias="teamId")
    last_health_check_at: Optional[str] = Field(None, alias="lastHealthCheckAt")
    consecutive_failures: int = Field(0, alias="consecutiveFailures")
    version_history: List[Dict[str, Any]] = Field(
        default_factory=list, alias="versionHistory"
    )
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")
    # Agent Token (OAuth 2.0 JWT) — 외부 agent 제공자에게 검증 설정을 알려주는 필드.
    # CDK 배포 시 TEAM_CONFIG SSM Parameter에서 주입되어 카탈로그 등록 시점에 자동 세팅.
    issuer_url: Optional[str] = Field(None, alias="issuerUrl")
    jwks_uri: Optional[str] = Field(None, alias="jwksUri")

    model_config = {"populate_by_name": True}


# --- Validation & Factory Functions ---

def validate_agent_card(data: dict) -> AgentCardInput:
    """Agent Card JSON을 검증하고 AgentCardInput 모델을 반환."""
    return AgentCardInput.model_validate(data)


def create_catalog_record(
    card_input: AgentCardInput,
    deployment_type: DeploymentType,
    agentcore_agent_id: Optional[str] = None,
    workspace_id: Optional[str] = None,
    team_id: Optional[str] = None,
) -> dict:
    """AgentCardInput으로부터 DynamoDB에 저장할 카탈로그 레코드 dict 생성."""
    now = datetime.now(timezone.utc).isoformat()
    agent_card_id = str(uuid.uuid4())

    record = AgentCatalogRecord(
        agentCardId=agent_card_id,
        name=card_input.name,
        version=card_input.version,
        description=card_input.description,
        endpoint=card_input.endpoint,
        skills=card_input.skills,
        authentication=card_input.authentication,
        inputSchema=card_input.input_schema,
        outputSchema=card_input.output_schema,
        sla=card_input.sla,
        costModel=card_input.cost_model,
        dataClassification=card_input.data_classification,
        owner=card_input.owner,
        tags=card_input.tags,
        defaultInputModes=card_input.default_input_modes,
        defaultOutputModes=card_input.default_output_modes,
        status=AgentStatus.PENDING,
        healthStatus=HealthStatus.UNKNOWN,
        deploymentType=deployment_type,
        agentCoreAgentId=agentcore_agent_id,
        workspaceId=workspace_id,
        teamId=team_id,
        consecutiveFailures=0,
        versionHistory=[{
            "version": card_input.version,
            "timestamp": now,
            "action": "created",
        }],
        createdAt=now,
        updatedAt=now,
    )

    result = record.model_dump(by_alias=True, exclude_none=True, mode="json")

    # GSI용 top-level 필드 (DynamoDB GSI는 nested attribute를 키로 사용 불가)
    result["ownerTeam"] = card_input.owner.team

    return result


def parse_semver(version: str) -> tuple:
    """시맨틱 버전 문자열을 (major, minor, patch) 튜플로 파싱."""
    match = SEMVER_PATTERN.match(version)
    if not match:
        raise ValueError(f"Invalid semantic version: {version}")
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def is_breaking_change(old_version: str, new_version: str) -> bool:
    """Major 버전이 변경되었는지 확인 (비호환 변경)."""
    old_major, _, _ = parse_semver(old_version)
    new_major, _, _ = parse_semver(new_version)
    return new_major > old_major


def generate_a2a_agent_card(record: dict) -> dict:
    """
    카탈로그 레코드로부터 A2A 프로토콜 호환 Agent Card JSON 생성.
    /.well-known/agent-card.json 형식.
    """
    skills = []
    for skill in record.get("skills", []):
        a2a_skill = {
            "id": skill["id"],
            "name": skill["name"],
            "description": skill["description"],
            "tags": skill.get("tags", []),
        }
        if skill.get("examples"):
            a2a_skill["examples"] = skill["examples"]
        if skill.get("inputModes"):
            a2a_skill["inputModes"] = skill["inputModes"]
        if skill.get("outputModes"):
            a2a_skill["outputModes"] = skill["outputModes"]
        skills.append(a2a_skill)

    endpoint = record.get("endpoint", {})
    agent_card = {
        "name": record["name"],
        "description": record["description"],
        "version": record["version"],
        "url": endpoint.get("url", ""),
        "protocolVersion": record.get("protocolVersion", "0.3.0"),
        "preferredTransport": "JSONRPC",
        "capabilities": {
            "streaming": True,
        },
        "defaultInputModes": record.get("defaultInputModes", ["text"]),
        "defaultOutputModes": record.get("defaultOutputModes", ["text"]),
        "skills": skills,
    }

    auth = record.get("authentication")
    if auth:
        agent_card["authentication"] = {
            "schemes": [auth["method"]],
        }

    owner = record.get("owner", {})
    if owner:
        agent_card["provider"] = {
            "organization": owner.get("team", ""),
            "url": owner.get("contact", ""),
        }

    return agent_card
