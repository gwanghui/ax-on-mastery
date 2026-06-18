"""
Team Manager Service

Manages agent team lifecycle: creation, retrieval, invocation, and deletion.
Teams are composed of 2-10 specialist agents coordinated by a supervisor agent.
"""

import os
import json
import uuid
import hashlib
import time
from datetime import datetime
from typing import List, Optional
import boto3
from boto3.dynamodb.conditions import Key
from aws_lambda_powertools import Logger

logger = Logger()

class TeamManager:
    def __init__(self, agents_table_name: str):
        self.dynamodb = boto3.resource("dynamodb")
        self.agents_table = self.dynamodb.Table(agents_table_name)
        self.s3_client = boto3.client("s3")
        self.lambda_client = boto3.client("lambda")

        # AgentCore control client for Gateway management (same region as stack)
        self.agentcore_control = boto3.client("bedrock-agentcore-control")

        # Load team config from SSM Parameter Store (cached for Lambda lifetime)
        ssm_param_name = os.environ.get("TEAM_CONFIG_SSM", "")
        if ssm_param_name:
            ssm_client = boto3.client("ssm")
            response = ssm_client.get_parameter(Name=ssm_param_name)
            self._team_config = json.loads(response["Parameter"]["Value"])
            self.teams_table = self.dynamodb.Table(self._team_config["teamsTableName"])
            catalog_table_name = self._team_config.get("catalogTableName")
            self.catalog_table = self.dynamodb.Table(catalog_table_name) if catalog_table_name else None
            subs_table_name = self._team_config.get("subscriptionsTableName")
            self.subscriptions_table = self.dynamodb.Table(subs_table_name) if subs_table_name else None
            # Agent Token Denylist — revoke_subscription cascade용
            denylist_table_name = self._team_config.get("denylistTableName")
            self.denylist_table = self.dynamodb.Table(denylist_table_name) if denylist_table_name else None
        else:
            self._team_config = {}
            self.teams_table = None
            self.catalog_table = None
            self.subscriptions_table = None
            self.denylist_table = None

    @staticmethod
    def _retry_on_access_denied(func, *args, max_retries=12, **kwargs):
        """Retry on AccessDeniedException with exponential backoff (IAM propagation)."""
        from botocore.exceptions import ClientError
        last_err = None
        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except ClientError as e:
                if e.response["Error"]["Code"] == "AccessDeniedException":
                    last_err = e
                    wait = min(2 ** attempt, 30)
                    logger.warning(f"AccessDenied (attempt {attempt+1}/{max_retries}), retrying in {wait}s")
                    time.sleep(wait)
                else:
                    raise
        raise last_err

    def _create_team_gateway(self, team_id: str, team_name: str, agent_arns: List[str]) -> dict:
        """Create a dedicated MCP Gateway for this team with a per-team proxy Lambda."""
        gateway_name = f"team-gateway-{team_id}"
        
        shared_gateway_role = self._team_config.get("gatewayExecutionRoleArn", "")
        
        if not shared_gateway_role:
            logger.warning("No gatewayExecutionRoleArn in team config, skipping Gateway creation")
            return {}
        
        try:
            # Step 1: Create per-team proxy Lambda with baked-in agent mappings
            agent_mappings = self._resolve_agent_name_to_arn(agent_arns)
            proxy_lambda_arn = self._create_team_proxy_lambda(team_id, agent_mappings)
            if not proxy_lambda_arn:
                raise Exception("Failed to create team proxy Lambda")

            # Step 2: Grant Gateway role permission to invoke this Lambda
            try:
                self.lambda_client.add_permission(
                    FunctionName=f"team-proxy-{team_id}",
                    StatementId=f"gateway-invoke-{team_id}",
                    Action="lambda:InvokeFunction",
                    Principal="bedrock-agentcore.amazonaws.com",
                )
            except Exception as perm_err:
                if "ResourceConflictException" not in str(type(perm_err).__name__):
                    logger.warning(f"Failed to add Lambda permission: {perm_err}")

            # Step 3: Create Gateway (with IAM propagation retry)
            create_params = {
                "name": gateway_name,
                "description": f"Dedicated gateway for team {team_name}",
                "roleArn": shared_gateway_role,
                "authorizerType": "AWS_IAM",
                "protocolType": "MCP",
                "protocolConfiguration": {
                    "mcp": {
                        "searchType": "SEMANTIC",
                    }
                },
            }
            
            gw_response = self._retry_on_access_denied(
                self.agentcore_control.create_gateway, **create_params
            )
            gateway_id = gw_response.get("gatewayId", "")
            gateway_arn = gw_response.get("gatewayArn", "")
            
            # Wait for Gateway to be ready
            for _ in range(30):
                gw_status = self.agentcore_control.get_gateway(gatewayIdentifier=gateway_id)
                status = gw_status.get("status", "")
                if status == "READY":
                    break
                elif status in ("CREATE_FAILED", "FAILED"):
                    raise Exception(f"Gateway creation failed: {status}")
                time.sleep(10)
            
            aws_region = os.environ.get("AWS_REGION", "ap-northeast-2")
            gateway_url = f"https://{gateway_id}.gateway.bedrock-agentcore.{aws_region}.amazonaws.com/mcp"
            
            # Step 4: Register each agent as a target (with retry)
            for agent_name, runtime_arn in agent_mappings.items():
                target_name = agent_name.replace("_", "-")
                try:
                    self._retry_on_access_denied(
                        self.agentcore_control.create_gateway_target,
                        gatewayIdentifier=gateway_id,
                        name=target_name,
                        targetConfiguration={
                            "mcp": {
                                "lambda": {
                                    "lambdaArn": proxy_lambda_arn,
                                    "toolSchema": {
                                        "inlinePayload": [{
                                            "name": agent_name,
                                            "description": f"Agent: {agent_name}",
                                            "inputSchema": {
                                                "type": "object",
                                                "properties": {
                                                    "prompt": {"type": "string", "description": "User query"},
                                                    "modelId": {"type": "string", "description": "Optional model ID"},
                                                    "workspaceId": {"type": "string", "description": "Optional workspace ID for RAG"},
                                                },
                                                "required": ["prompt"],
                                            },
                                        }],
                                    },
                                }
                            }
                        },
                        credentialProviderConfigurations=[{
                            "credentialProviderType": "GATEWAY_IAM_ROLE"
                        }],
                    )
                    logger.info(f"Registered target {target_name} on gateway {gateway_id}")
                except Exception as e:
                    logger.warning(f"Failed to register target {target_name}: {e}")
            
            logger.info(f"Created team gateway: {gateway_id} with {len(agent_mappings)} targets")
            return {
                "gatewayId": gateway_id,
                "gatewayArn": gateway_arn,
                "gatewayUrl": gateway_url,
                "proxyLambdaArn": proxy_lambda_arn,
            }
        except Exception as e:
            logger.error(f"Failed to create team gateway: {e}")
            self._delete_team_proxy_lambda(team_id)
            raise ValueError(f"Failed to create team Gateway: {e}")

    def _delete_team_gateway(self, gateway_id: str, team_id: str = ""):
        """Delete a team's dedicated Gateway, all its targets, and proxy Lambda."""
        if not gateway_id:
            return
        try:
            # List and delete all targets first (following manage-gateway pattern)
            try:
                targets_resp = self.agentcore_control.list_gateway_targets(
                    gatewayIdentifier=gateway_id, maxResults=100
                )
                targets = targets_resp.get("items", [])
                for target in targets:
                    tid = target.get("targetId", "")
                    tname = target.get("name", "unknown")
                    if not tid:
                        continue
                    # Retry with ConflictException handling
                    for attempt in range(5):
                        try:
                            self.agentcore_control.delete_gateway_target(
                                gatewayIdentifier=gateway_id, targetId=tid
                            )
                            logger.info(f"Deleted gateway target: {tname} ({tid})")
                            time.sleep(2)  # Wait for async deletion
                            break
                        except Exception as e:
                            err_str = str(e)
                            if "ResourceNotFoundException" in err_str:
                                logger.info(f"Target {tid} already deleted")
                                break
                            elif "ConflictException" in err_str and attempt < 4:
                                time.sleep(2 ** attempt)
                            else:
                                logger.warning(f"Failed to delete target {tid}: {e}")
                                break
                # Wait for all target deletions to propagate
                if targets:
                    logger.info("Waiting for target deletions to propagate...")
                    time.sleep(5)
            except Exception as e:
                logger.warning(f"Failed to list/delete targets for gateway {gateway_id}: {e}")
            
            # Delete Gateway
            self.agentcore_control.delete_gateway(gatewayIdentifier=gateway_id)
            logger.info(f"Deleted team gateway: {gateway_id}")
        except Exception as e:
            logger.error(f"Failed to delete team gateway {gateway_id}: {e}")

        # Delete per-team proxy Lambda
        if team_id:
            self._delete_team_proxy_lambda(team_id)

    def _resolve_agent_name_to_arn(self, agent_arns: List[str]) -> dict:
        """Resolve Runtime ARNs/external endpoints to {agent_name: value} mapping for proxy Lambda.
        
        Values:
        - AgentCore: "arn:aws:bedrock-agentcore:..."
        - External: "external:https://..."
        """
        mappings = {}
        for arn in agent_arns:
            if arn.startswith("external:"):
                # External agent: extract name from URL path or use hash
                url = arn[9:]
                # Use last path segment as name, fallback to hash
                path_parts = url.rstrip("/").split("/")
                agent_name = path_parts[-1] if len(path_parts) > 3 else f"ext_{hash(url) % 100000}"
                # Sanitize for Gateway target name
                agent_name = agent_name.replace(".", "_").replace("-", "_")[:48]
                mappings[agent_name] = arn
            elif "/" in arn:
                runtime_id = arn.split("/")[-1]
                agent_name = runtime_id.rsplit("-", 1)[0] if "-" in runtime_id else runtime_id
                mappings[agent_name] = arn
            else:
                mappings[arn] = arn
        return mappings

    def _create_team_proxy_lambda(self, team_id: str, agent_mappings: dict) -> str:
        """Create a per-team proxy Lambda with baked-in agent→ARN mappings."""
        function_name = f"team-proxy-{team_id}"
        role_arn = self._team_config.get("teamProxyRoleArn", "")
        asset_bucket = self._team_config.get("teamProxyAssetBucket", "")
        asset_key = self._team_config.get("teamProxyAssetKey", "")

        if not role_arn or not asset_bucket or not asset_key:
            logger.error("Missing teamProxyRoleArn/AssetBucket/AssetKey in team config")
            return ""

        try:
            response = self.lambda_client.create_function(
                FunctionName=function_name,
                Runtime="python3.12",
                Role=role_arn,
                Handler="index.handler",
                Code={"S3Bucket": asset_bucket, "S3Key": asset_key},
                Timeout=600,
                MemorySize=256,
                Environment={
                    "Variables": {
                        "AGENT_MAPPINGS": json.dumps(agent_mappings),
                        "AGENTCORE_REGION": self._team_config.get("agentcoreRegion", "us-west-2"),
                    }
                },
                Description=f"Team proxy for {team_id}",
            )
            arn = response.get("FunctionArn", "")
            logger.info(f"Created team proxy Lambda: {function_name} -> {arn}")

            # Wait for Lambda to be Active
            import time as _time
            for _ in range(30):
                fn = self.lambda_client.get_function(FunctionName=function_name)
                state = fn.get("Configuration", {}).get("State", "")
                if state == "Active":
                    break
                _time.sleep(2)

            return arn
        except self.lambda_client.exceptions.ResourceConflictException:
            # Lambda already exists — update its configuration
            logger.info(f"Team proxy Lambda {function_name} already exists, updating")
            return self._update_team_proxy_mappings(team_id, agent_mappings)
        except Exception as e:
            logger.error(f"Failed to create team proxy Lambda: {e}")
            return ""

    def _delete_team_proxy_lambda(self, team_id: str):
        """Delete a per-team proxy Lambda."""
        function_name = f"team-proxy-{team_id}"
        try:
            self.lambda_client.delete_function(FunctionName=function_name)
            logger.info(f"Deleted team proxy Lambda: {function_name}")
        except Exception as e:
            logger.warning(f"Failed to delete team proxy Lambda {function_name}: {e}")

    def _update_team_proxy_mappings(self, team_id: str, agent_mappings: dict) -> str:
        """Update a per-team proxy Lambda's agent mappings (for member changes)."""
        function_name = f"team-proxy-{team_id}"
        try:
            response = self.lambda_client.update_function_configuration(
                FunctionName=function_name,
                Environment={
                    "Variables": {
                        "AGENT_MAPPINGS": json.dumps(agent_mappings),
                        "AGENTCORE_REGION": self._team_config.get("agentcoreRegion", "us-west-2"),
                    }
                },
            )
            arn = response.get("FunctionArn", "")
            logger.info(f"Updated team proxy Lambda mappings: {function_name}")
            return arn
        except Exception as e:
            logger.error(f"Failed to update team proxy Lambda {function_name}: {e}")
            return ""

    def resolve_agent_arns(self, agent_ids: List[str]) -> List[str]:
        """Resolve agent IDs to runtime ARNs or external endpoints.
        
        Supports:
        - Regular agents (AgentsTable) → runtime ARN
        - Agent Teams (prefixed 'team:') → supervisor runtime ARN
        - External agents (CatalogTable, prefixed 'catalog:') → external:{endpoint_url}
        """
        arns = []
        for agent_id in agent_ids:
            if agent_id.startswith("team:"):
                # Agent Team: resolve from AgentTeamsTable
                team_id = agent_id[5:]
                if not self.teams_table:
                    raise ValueError("Teams table not configured")
                team_resp = self.teams_table.get_item(Key={"teamId": team_id})
                if "Item" not in team_resp:
                    raise ValueError(f"Agent Team not found: {team_id}")
                team = team_resp["Item"]
                if team.get("status") != "READY":
                    raise ValueError(f"Agent Team not ready: {team_id}")
                runtime_arn = team.get("supervisorRuntimeArn")
                if not runtime_arn:
                    raise ValueError(f"Agent Team has no runtime: {team_id}")
                arns.append(runtime_arn)
            elif agent_id.startswith("catalog:"):
                # External agent: resolve from CatalogTable
                card_id = agent_id[8:]
                if not self.catalog_table:
                    raise ValueError("Catalog table not configured")
                card_resp = self.catalog_table.get_item(Key={"agentCardId": card_id})
                if "Item" not in card_resp:
                    raise ValueError(f"Agent card not found: {card_id}")
                card = card_resp["Item"]
                ep = card.get("endpoint", {})
                if isinstance(ep, str):
                    ep = json.loads(ep)
                url = ep.get("url", "")
                if not url:
                    raise ValueError(f"Agent card has no endpoint: {card_id}")
                # external: prefix로 team proxy lambda가 HTTP 호출임을 구분
                arns.append(f"external:{url}")
            else:
                # Regular agent: resolve from AgentsTable
                response = self.agents_table.get_item(Key={"agentId": agent_id})
                if "Item" not in response:
                    raise ValueError(f"Agent not found: {agent_id}")
                item = response["Item"]
                runtime_arn = item.get("agentRuntimeArn")
                if not runtime_arn:
                    raise ValueError(f"Agent not deployed: {agent_id}")
                arns.append(runtime_arn)
        return arns

    @staticmethod
    def generate_team_id(agent_arns: List[str], user_id: str = "") -> str:
        """Generate unique team ID."""
        return uuid.uuid4().hex[:16]

    def _resolve_a2a_endpoints(self, agent_arns: List[str]) -> list:
        """Resolve agent identifiers to A2A endpoint configurations.

        Supports two types of agents:
        - Internal (AgentCore Runtime ARN): constructs A2A invocation URL from ARN
        - External (catalog:<agentCardId>): reads endpoint/auth from Agent Catalog
        """
        from urllib.parse import quote

        agentcore_region = self._team_config.get("agentcoreRegion", "us-west-2")
        configs = []

        for identifier in agent_arns:
            # External agent from catalog (format: "catalog:<agentCardId>" or catalog record ARN)
            if identifier.startswith("catalog:"):
                card_id = identifier.replace("catalog:", "")
                config = self._resolve_catalog_a2a_endpoint(card_id)
                if config:
                    configs.append(config)
                continue

            # Check if this ARN has a catalog entry with external endpoint
            catalog_config = self._resolve_catalog_a2a_by_arn(identifier)
            if catalog_config:
                configs.append(catalog_config)
                continue

            # Internal AgentCore agent: construct A2A endpoint from ARN
            agent_name = None
            agent_description = ""
            try:
                response = self.agents_table.scan(
                    FilterExpression="agentRuntimeArn = :arn",
                    ExpressionAttributeValues={":arn": identifier},
                    Limit=1,
                )
                items = response.get("Items", [])
                if items:
                    agent_name = items[0].get("agentName", "")
                    agent_description = items[0].get("description", "")
            except Exception as e:
                logger.warning(f"Failed to look up agent metadata for {identifier}: {e}")

            if not agent_name:
                parts = identifier.split("/")
                agent_name = parts[-1] if len(parts) > 1 else identifier

            escaped_arn = quote(identifier, safe="")
            a2a_endpoint = (
                f"https://bedrock-agentcore.{agentcore_region}.amazonaws.com"
                f"/runtimes/{escaped_arn}/invocations/"
            )

            configs.append({
                "agentName": agent_name,
                "agentRuntimeArn": identifier,
                "a2aEndpoint": a2a_endpoint,
                "description": agent_description,
                "authScheme": "sigv4",
            })

        return configs

    def _resolve_catalog_a2a_endpoint(self, agent_card_id: str) -> dict:
        """Resolve an Agent Catalog entry to A2A endpoint config."""
        if not self.catalog_table:
            return {}
        try:
            response = self.catalog_table.get_item(Key={"agentCardId": agent_card_id})
            item = response.get("Item")
            if not item:
                logger.warning(f"Catalog entry not found: {agent_card_id}")
                return {}
            return self._catalog_item_to_a2a_config(item)
        except Exception as e:
            logger.warning(f"Failed to resolve catalog A2A endpoint {agent_card_id}: {e}")
            return {}

    def _resolve_catalog_a2a_by_arn(self, arn: str) -> dict:
        """Check if an ARN has a catalog entry with external A2A endpoint."""
        if not self.catalog_table:
            return {}
        try:
            # Look up by deployment type = external
            response = self.catalog_table.scan(
                FilterExpression="deploymentType = :dt AND contains(endpoint, :arn)",
                ExpressionAttributeValues={
                    ":dt": "external",
                    ":arn": arn,
                },
                Limit=1,
            )
            items = response.get("Items", [])
            if items:
                return self._catalog_item_to_a2a_config(items[0])
        except Exception:
            pass
        return {}

    def _catalog_item_to_a2a_config(self, item: dict) -> dict:
        """Convert a catalog DynamoDB item to A2A agent config."""
        endpoint_data = item.get("endpoint", {})
        if isinstance(endpoint_data, str):
            endpoint_data = json.loads(endpoint_data)

        auth_data = item.get("authentication", {})
        if isinstance(auth_data, str):
            auth_data = json.loads(auth_data)

        endpoint_url = endpoint_data.get("url", "")
        if not endpoint_url:
            return {}

        config = {
            "agentName": item.get("name", "unknown"),
            "agentCardId": item.get("agentCardId", ""),
            "a2aEndpoint": endpoint_url,
            "description": item.get("description", ""),
            "authScheme": "none",
        }

        # Map authentication method
        auth_method = auth_data.get("method", "")
        if auth_method == "Bearer":
            config["authScheme"] = "bearer"
            config["authHeaderName"] = auth_data.get("headerName", "Authorization")
        elif auth_method == "OAuth2_ClientCredentials":
            config["authScheme"] = "oauth2"
            config["tokenEndpoint"] = auth_data.get("tokenEndpoint", "")
            config["scopes"] = auth_data.get("scopes", [])
        elif auth_method == "ApiKey":
            config["authScheme"] = "api_key"
            config["authHeaderName"] = auth_data.get("headerName", "X-API-Key")
        elif auth_method == "AWS_SigV4":
            config["authScheme"] = "sigv4"

        return config

    def _update_a2a_team_members(self, team: dict, new_arns: List[str]) -> None:
        """Redeploy supervisor agent with updated A2A agent configs.

        Only external agents (catalog:xxx) are included in A2A configs.
        Internal agents are handled by MCP Gateway.
        """
        import tempfile
        import zipfile
        from pathlib import Path

        team_id = team["teamId"]
        supervisor_agent_id = team.get("supervisorAgentId", "")
        user_id = team.get("userId", "")

        if not supervisor_agent_id:
            logger.error(f"No supervisor agent ID for team {team_id}")
            return

        # Resolve only external agents to A2A endpoints
        external_ids = [a for a in new_arns if a.startswith("catalog:")]
        a2a_configs = self._resolve_a2a_endpoints(external_ids) if external_ids else []

        asset_bucket = self._team_config["supervisorAssetBucket"]
        asset_key = self._team_config["supervisorAssetKey"]
        artifacts_bucket = os.environ["AGENT_ARTIFACTS_BUCKET_NAME"]
        s3_key = f"agents/{user_id}/{supervisor_agent_id}/source.zip"

        with tempfile.TemporaryDirectory() as temp_dir:
            work_dir = Path(temp_dir)

            # Download and extract CDK asset
            asset_path = work_dir / "asset.zip"
            self.s3_client.download_file(asset_bucket, asset_key, str(asset_path))

            extract_dir = work_dir / "extracted"
            extract_dir.mkdir()
            with zipfile.ZipFile(asset_path, "r") as zf:
                zf.extractall(extract_dir)

            # Repackage with updated A2A configs
            deploy_zip = work_dir / "source.zip"
            with zipfile.ZipFile(deploy_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in extract_dir.rglob("*"):
                    if f.is_file():
                        zf.write(f, f.relative_to(extract_dir))
                system_prompt = team.get("systemPrompt", "")
                if system_prompt and system_prompt.strip():
                    zf.writestr("custom_system_prompt.txt", system_prompt.strip())
                zf.writestr("a2a_agent_configs.json", json.dumps(a2a_configs))

            # Upload triggers redeployment via EventBridge → Step Functions
            self.s3_client.upload_file(str(deploy_zip), artifacts_bucket, s3_key)

        logger.info(f"A2A team {team_id} supervisor redeployment triggered with {len(a2a_configs)} agents")

    def create_team(
        self,
        user_id: str,
        agent_arns: List[str],
        team_name: str,
        description: str = "",
        ttl_days: int = 30,
        supervisor_model_id: str = None,
        specialist_model_id: str = None,
        system_prompt: str = None,
        user_email: str = "",
    ) -> dict:
        """Create agent team with auto-generated supervisor."""
        if len(agent_arns) < 2 or len(agent_arns) > 10:
            raise ValueError("Select 2-10 agents")

        team_id = self.generate_team_id(agent_arns, user_id)

        # 순환 참조 검증: sub-agent 중 Agent Team이 있으면 재귀 탐색
        self._check_circular_reference(team_id, agent_arns)

        # Deploy supervisor via existing pipeline
        return self._create_team_with_supervisor(
            team_id, user_id, team_name, agent_arns, ttl_days,
            supervisor_model_id, specialist_model_id, system_prompt,
            user_email=user_email, description=description,
        )

    def _create_team_with_supervisor(
        self, team_id: str, user_id: str, team_name: str,
        agent_arns: List[str], ttl_days: int,
        supervisor_model_id: str = None, specialist_model_id: str = None,
        system_prompt: str = None,
        user_email: str = "", description: str = "",
    ) -> dict:
        """Download supervisor code from CDK Asset, repackage, upload to S3.

        Hybrid approach: automatically classifies agents into:
        - Internal (AgentCore ARN) → MCP Gateway tools
        - External (catalog:xxx) → A2A protocol tools
        """
        import tempfile
        import zipfile
        from pathlib import Path

        supervisor_name = f"team_supervisor_{team_id}"
        supervisor_agent_id = str(uuid.uuid4()).replace("-", "_")
        s3_key = f"agents/{user_id}/{supervisor_agent_id}/source.zip"

        asset_bucket = self._team_config["supervisorAssetBucket"]
        asset_key = self._team_config["supervisorAssetKey"]
        artifacts_bucket = os.environ["AGENT_ARTIFACTS_BUCKET_NAME"]

        # Classify agents: internal (AgentCore) vs external (catalog)
        internal_arns = [a for a in agent_arns if not a.startswith("catalog:")]
        external_ids = [a for a in agent_arns if a.startswith("catalog:")]

        # Always create Gateway for internal agents (if any)
        gateway_info = {}
        if internal_arns:
            gateway_info = self._create_team_gateway(team_id, team_name, internal_arns)
            if not gateway_info.get("gatewayId"):
                raise ValueError("Failed to create team Gateway. Check IAM permissions and AgentCore configuration.")

        # Resolve external agents to A2A endpoint configs
        a2a_agent_configs = []
        if external_ids:
            a2a_agent_configs = self._resolve_a2a_endpoints(external_ids)
            logger.info(f"Resolved {len(a2a_agent_configs)} external A2A agents")

        with tempfile.TemporaryDirectory() as temp_dir:
            work_dir = Path(temp_dir)

            # Download and extract CDK asset
            asset_path = work_dir / "asset.zip"
            self.s3_client.download_file(asset_bucket, asset_key, str(asset_path))

            extract_dir = work_dir / "extracted"
            extract_dir.mkdir()
            with zipfile.ZipFile(asset_path, "r") as zf:
                zf.extractall(extract_dir)

            # Repackage as deployment ZIP
            deploy_zip = work_dir / "source.zip"
            with zipfile.ZipFile(deploy_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in extract_dir.rglob("*"):
                    if f.is_file():
                        zf.write(f, f.relative_to(extract_dir))
                # Bake custom system prompt into ZIP if provided
                if system_prompt and system_prompt.strip():
                    zf.writestr("custom_system_prompt.txt", system_prompt.strip())

                # Bake Gateway URL for internal agents
                team_gateway_url = gateway_info.get("gatewayUrl", "")
                if team_gateway_url:
                    zf.writestr("team_gateway_url.txt", team_gateway_url)
                # Bake A2A configs for external agents (if any)
                if a2a_agent_configs:
                    zf.writestr("a2a_agent_configs.json", json.dumps(a2a_agent_configs))
            timestamp = datetime.utcnow().isoformat() + "Z"
            self.agents_table.put_item(Item={
                "agentId": supervisor_agent_id,
                "userId": user_id,
                "agentName": supervisor_name,
                "description": f"Team supervisor for {team_name}",
                "s3SourceKey": s3_key,
                "deploymentStatus": "CREATING",
                "deploymentType": "direct_code",
                "agentVersion": 1,
                "activeVersion": 1,
                "isSystemAgent": True,
                "createdAt": timestamp,
                "updatedAt": timestamp,
            })

            # Upload to S3 (triggers EventBridge → Step Functions)
            self.s3_client.upload_file(str(deploy_zip), artifacts_bucket, s3_key)

        # Create AgentCore Memory resource for this team
        memory_id = ""
        try:
            agentcore_region = self._team_config.get("agentcoreRegion", "us-west-2")
            agentcore_control = boto3.client("bedrock-agentcore-control", region_name=agentcore_region)
            memory_response = agentcore_control.create_memory(
                name=f"team_{team_id}_memory",
                description=f"Memory for team {team_name}",
                strategies=[
                    {
                        "semanticMemoryStrategy": {
                            "name": "FactExtractor",
                            "namespaces": ["/facts/{actorId}/"]
                        }
                    },
                    {
                        "summaryMemoryStrategy": {
                            "name": "SessionSummarizer",
                            "namespaces": ["/summaries/{actorId}/{sessionId}/"]
                        }
                    },
                    {
                        "userPreferenceMemoryStrategy": {
                            "name": "PreferenceLearner",
                            "namespaces": ["/preferences/{actorId}/"]
                        }
                    }
                ]
            )
            memory_id = memory_response.get("memory", {}).get("id", "")
            logger.info(f"Created AgentCore Memory: {memory_id}")
        except Exception as e:
            logger.warning(f"Failed to create AgentCore Memory (non-fatal): {e}")
            memory_id = ""

        # Create dedicated Gateway was already done above (before ZIP packaging)

        # Store team metadata
        now = int(time.time())
        expires_at = now + (ttl_days * 86400)
        try:
            self.teams_table.put_item(
                Item={
                    "teamId": team_id,
                    "teamName": team_name,
                    "userId": user_id,
                    "userEmail": user_email or user_id,
                    "description": description or f"Agent Team: {team_name}",
                    "agentArns": agent_arns,
                    "supervisorAgentId": supervisor_agent_id,
                    "supervisorModelId": supervisor_model_id or "",
                    "specialistModelId": specialist_model_id or "",
                    "systemPrompt": system_prompt or "",
                    "memoryId": memory_id,
                    "gatewayId": gateway_info.get("gatewayId", ""),
                    "gatewayArn": gateway_info.get("gatewayArn", ""),
                    "gatewayUrl": gateway_info.get("gatewayUrl", ""),
                    "proxyLambdaArn": gateway_info.get("proxyLambdaArn", ""),
                    "version": 1,
                    "status": "CREATING",
                    "createdAt": timestamp,
                    "lastAccessedAt": timestamp,
                    "expiresAt": expires_at,
                    "invocationCount": 0,
                    "errorCount": 0,
                },
                ConditionExpression="attribute_not_exists(teamId)",
            )
        except self.dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
            # Race condition: another request created the team
            return self.get_team(team_id)

        logger.info(f"Team created: {team_id}, supervisor: {supervisor_agent_id}")
        return {"teamId": team_id, "teamName": team_name, "status": "CREATING",
                "userId": user_id, "agentArns": agent_arns,
                "createdAt": timestamp, "expiresAt": expires_at}

    def get_team(self, team_id: str) -> Optional[dict]:
        """Get team metadata with lazy status sync from AgentsTable."""
        response = self.teams_table.get_item(Key={"teamId": team_id})
        if "Item" not in response:
            return None

        team = response["Item"]

        # Lazy status sync: check AgentsTable for deployment completion
        if team.get("status") == "CREATING":
            supervisor_id = team.get("supervisorAgentId")
            if supervisor_id:
                agent_resp = self.agents_table.get_item(Key={"agentId": supervisor_id})
                if "Item" in agent_resp:
                    agent = agent_resp["Item"]
                    deploy_status = agent.get("deploymentStatus", "")
                    if deploy_status == "ACTIVE":
                        runtime_arn = agent.get("agentRuntimeArn", "")
                        self.teams_table.update_item(
                            Key={"teamId": team_id},
                            UpdateExpression="SET #s = :s, supervisorRuntimeArn = :arn",
                            ExpressionAttributeNames={"#s": "status"},
                            ExpressionAttributeValues={":s": "READY", ":arn": runtime_arn},
                        )
                        team["status"] = "READY"
                        team["supervisorRuntimeArn"] = runtime_arn
                        # Team-as-Agent: 카탈로그에 자동 등록
                        self._register_team_to_catalog(team)
                    elif deploy_status in ("FAILED", "CREATE_FAILED"):
                        self.teams_table.update_item(
                            Key={"teamId": team_id},
                            UpdateExpression="SET #s = :s",
                            ExpressionAttributeNames={"#s": "status"},
                            ExpressionAttributeValues={":s": "FAILED"},
                        )
                        team["status"] = "FAILED"

        self._update_last_access(team_id)
        return team

    def list_teams(self, user_id: str) -> list:
        """List teams for a user via GSI. CREATING 상태인 team은 lazy sync."""
        response = self.teams_table.query(
            IndexName="byUserId",
            KeyConditionExpression=Key("userId").eq(user_id),
        )
        teams = response.get("Items", [])

        # Lazy sync: CREATING 상태인 team의 supervisor 배포 상태 확인
        for team in teams:
            if team.get("status") == "CREATING":
                supervisor_id = team.get("supervisorAgentId")
                if supervisor_id:
                    try:
                        agent_resp = self.agents_table.get_item(Key={"agentId": supervisor_id})
                        if "Item" in agent_resp:
                            deploy_status = agent_resp["Item"].get("deploymentStatus", "")
                            if deploy_status == "ACTIVE":
                                runtime_arn = agent_resp["Item"].get("agentRuntimeArn", "")
                                self.teams_table.update_item(
                                    Key={"teamId": team["teamId"]},
                                    UpdateExpression="SET #s = :s, supervisorRuntimeArn = :arn",
                                    ExpressionAttributeNames={"#s": "status"},
                                    ExpressionAttributeValues={":s": "READY", ":arn": runtime_arn},
                                )
                                team["status"] = "READY"
                                team["supervisorRuntimeArn"] = runtime_arn
                                self._register_team_to_catalog(team)
                            elif deploy_status in ("FAILED", "CREATE_FAILED"):
                                self.teams_table.update_item(
                                    Key={"teamId": team["teamId"]},
                                    UpdateExpression="SET #s = :s",
                                    ExpressionAttributeNames={"#s": "status"},
                                    ExpressionAttributeValues={":s": "FAILED"},
                                )
                                team["status"] = "FAILED"
                    except Exception as e:
                        logger.warning(f"Lazy sync failed for team {team.get('teamId')}: {e}")

        return teams

    def list_all_teams(self) -> list:
        """모든 team 목록 반환 (admin용). lazy sync 포함."""
        if not self.teams_table:
            return []
        response = self.teams_table.scan()
        teams = response.get("Items", [])
        # Lazy sync
        for team in teams:
            if team.get("status") == "CREATING":
                supervisor_id = team.get("supervisorAgentId")
                if supervisor_id:
                    try:
                        agent_resp = self.agents_table.get_item(Key={"agentId": supervisor_id})
                        if "Item" in agent_resp:
                            deploy_status = agent_resp["Item"].get("deploymentStatus", "")
                            if deploy_status == "ACTIVE":
                                runtime_arn = agent_resp["Item"].get("agentRuntimeArn", "")
                                self.teams_table.update_item(
                                    Key={"teamId": team["teamId"]},
                                    UpdateExpression="SET #s = :s, supervisorRuntimeArn = :arn",
                                    ExpressionAttributeNames={"#s": "status"},
                                    ExpressionAttributeValues={":s": "READY", ":arn": runtime_arn},
                                )
                                team["status"] = "READY"
                                team["supervisorRuntimeArn"] = runtime_arn
                                self._register_team_to_catalog(team)
                            elif deploy_status in ("FAILED", "CREATE_FAILED"):
                                self.teams_table.update_item(
                                    Key={"teamId": team["teamId"]},
                                    UpdateExpression="SET #s = :s",
                                    ExpressionAttributeNames={"#s": "status"},
                                    ExpressionAttributeValues={":s": "FAILED"},
                                )
                                team["status"] = "FAILED"
                    except Exception as e:
                        logger.warning(f"Lazy sync failed for team {team.get('teamId')}: {e}")
        return teams

    def delete_team(self, team_id: str) -> bool:
        """Delete team and trigger supervisor cleanup."""
        team = self.get_team(team_id)
        if not team:
            raise ValueError(f"Team not found: {team_id}")

        if team.get("status") == "CREATING":
            raise ValueError("Cannot delete team while creating")

        supervisor_id = team.get("supervisorAgentId")
        user_id = team.get("userId", "")

        # Invoke cleanup Lambda for supervisor resources
        if supervisor_id:
            cleanup_fn = os.environ.get("CLEANUP_AGENT_FUNCTION_NAME", "")
            if cleanup_fn:
                try:
                    self.lambda_client.invoke(
                        FunctionName=cleanup_fn,
                        InvocationType="RequestResponse",
                        Payload=json.dumps({"agentId": supervisor_id, "userId": user_id}),
                    )
                except Exception as e:
                    logger.error(f"Cleanup failed for supervisor {supervisor_id}: {e}")

        # Delete AgentCore Memory resource if exists
        memory_id = team.get("memoryId", "")
        if memory_id:
            try:
                agentcore_region = self._team_config.get("agentcoreRegion", "us-west-2")
                agentcore_control = boto3.client("bedrock-agentcore-control", region_name=agentcore_region)
                agentcore_control.delete_memory(memoryId=memory_id)
                logger.info(f"Deleted AgentCore Memory: {memory_id}")
            except Exception as e:
                logger.warning(f"Failed to delete AgentCore Memory {memory_id}: {e}")

        # Delete dedicated Gateway and per-team proxy Lambda
        gateway_id = team.get("gatewayId", "")
        self._delete_team_gateway(gateway_id, team_id)

        # Remove from catalog
        self._remove_team_from_catalog(team_id)

        # Notify parent teams that reference this team as sub-agent
        self._handle_sub_team_deletion(team)

        # Delete team record
        self.teams_table.delete_item(Key={"teamId": team_id})
        logger.info(f"Team deleted: {team_id}")
        return True

    def update_team_prompt(self, team_id: str, system_prompt: str) -> dict:
        """Update team's supervisor system prompt by repackaging and redeploying."""
        import tempfile
        import zipfile
        from pathlib import Path

        team = self.get_team(team_id)
        if not team:
            raise ValueError(f"Team not found: {team_id}")
        if team.get("status") != "READY":
            raise ValueError(f"Team must be READY to update (current: {team.get('status')})")

        supervisor_agent_id = team.get("supervisorAgentId")
        user_id = team.get("userId", "")
        if not supervisor_agent_id:
            raise ValueError("Team has no supervisor agent")

        s3_key = f"agents/{user_id}/{supervisor_agent_id}/source.zip"
        asset_bucket = self._team_config["supervisorAssetBucket"]
        asset_key = self._team_config["supervisorAssetKey"]
        artifacts_bucket = os.environ["AGENT_ARTIFACTS_BUCKET_NAME"]

        with tempfile.TemporaryDirectory() as temp_dir:
            work_dir = Path(temp_dir)

            # Download and extract CDK asset
            asset_path = work_dir / "asset.zip"
            self.s3_client.download_file(asset_bucket, asset_key, str(asset_path))

            extract_dir = work_dir / "extracted"
            extract_dir.mkdir()
            with zipfile.ZipFile(asset_path, "r") as zf:
                zf.extractall(extract_dir)

            # Repackage with new system prompt
            deploy_zip = work_dir / "source.zip"
            with zipfile.ZipFile(deploy_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in extract_dir.rglob("*"):
                    if f.is_file():
                        zf.write(f, f.relative_to(extract_dir))
                if system_prompt and system_prompt.strip():
                    zf.writestr("custom_system_prompt.txt", system_prompt.strip())

                # Preserve hybrid config on redeployment
                team_gateway_url = team.get("gatewayUrl", "")
                if team_gateway_url:
                    zf.writestr("team_gateway_url.txt", team_gateway_url)
                # Re-resolve external agents for A2A configs
                external_ids = [a for a in team.get("agentArns", []) if a.startswith("catalog:")]
                if external_ids:
                    a2a_configs = self._resolve_a2a_endpoints(external_ids)
                    zf.writestr("a2a_agent_configs.json", json.dumps(a2a_configs))

            # Upload to S3 (triggers EventBridge -> Step Functions -> new version)
            self.s3_client.upload_file(str(deploy_zip), artifacts_bucket, s3_key)

        # Update DynamoDB
        timestamp = datetime.utcnow().isoformat() + "Z"
        self.teams_table.update_item(
            Key={"teamId": team_id},
            UpdateExpression="SET systemPrompt = :sp, #st = :status, updatedAt = :ts ADD version :inc",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={
                ":sp": system_prompt or "",
                ":status": "CREATING",
                ":ts": timestamp,
                ":inc": 1,
            },
        )

        # Update agent record status and increment version
        # Get current version first
        agent_record = self.agents_table.get_item(Key={"agentId": supervisor_agent_id}).get("Item", {})
        current_version = int(agent_record.get("agentVersion", 1))
        new_version = current_version + 1

        self.agents_table.update_item(
            Key={"agentId": supervisor_agent_id},
            UpdateExpression="SET deploymentStatus = :ds, updatedAt = :ts, agentVersion = :v, s3SourceKey = :sk",
            ExpressionAttributeValues={
                ":ds": "CREATING",
                ":ts": timestamp,
                ":v": new_version,
                ":sk": s3_key,
            },
        )

        logger.info(f"Team {team_id} supervisor prompt update triggered")
        return self.get_team(team_id)

    def update_team_members(self, team_id: str, agent_ids: List[str]) -> dict:
        """Update team's agent composition by modifying Gateway targets and proxy Lambda."""
        team = self.get_team(team_id)
        if not team:
            raise ValueError(f"Team not found: {team_id}")
        if team.get("status") != "READY":
            raise ValueError(f"Team must be READY to update members (current: {team.get('status')})")
        if len(agent_ids) < 2 or len(agent_ids) > 10:
            raise ValueError("Select 2-10 agents")

        # Resolve new agent IDs to ARNs
        new_arns = self.resolve_agent_arns(agent_ids)
        old_arns = team.get("agentArns", [])

        # Classify: internal (AgentCore) vs external (catalog)
        new_internal = [a for a in new_arns if not a.startswith("catalog:")]
        new_external = [a for a in new_arns if a.startswith("catalog:")]
        old_internal = [a for a in old_arns if not a.startswith("catalog:")]

        # Update MCP Gateway for internal agents
        gateway_id = team.get("gatewayId", "")
        proxy_lambda_arn = team.get("proxyLambdaArn", "")

        if new_internal:
            new_mappings = self._resolve_agent_name_to_arn(new_internal)
            if proxy_lambda_arn:
                self._update_team_proxy_mappings(team_id, new_mappings)

            if gateway_id:
                old_set = set(old_internal)
                new_set = set(new_internal)
                to_add = new_set - old_set
                to_remove = old_set - new_set

                # Remove targets for removed agents
                if to_remove:
                    try:
                        targets_resp = self.agentcore_control.list_gateway_targets(
                            gatewayIdentifier=gateway_id, maxResults=100
                        )
                        targets = targets_resp.get("items", [])
                        for arn in to_remove:
                            agent_name = arn.split("/")[-1].rsplit("-", 1)[0] if "/" in arn else ""
                            target_name = agent_name.replace("_", "-")
                            for t in targets:
                                if t.get("name") == target_name:
                                    self.agentcore_control.delete_gateway_target(
                                        gatewayIdentifier=gateway_id, targetId=t["targetId"]
                                    )
                                    logger.info(f"Removed target {target_name} from gateway {gateway_id}")
                                    break
                    except Exception as e:
                        logger.error(f"Failed to remove gateway targets: {e}")

                # Add targets for new agents (using team proxy Lambda)
                target_lambda = proxy_lambda_arn or ""
                if to_add and target_lambda:
                    for arn in to_add:
                        agent_name = arn.split("/")[-1].rsplit("-", 1)[0] if "/" in arn else "unknown"
                        target_name = agent_name.replace("_", "-")
                        try:
                            self.agentcore_control.create_gateway_target(
                                gatewayIdentifier=gateway_id,
                                name=target_name,
                                targetConfiguration={
                                    "mcp": {
                                        "lambda": {
                                            "lambdaArn": target_lambda,
                                            "toolSchema": {
                                                "inlinePayload": [{
                                                    "name": agent_name,
                                                    "description": f"Agent: {agent_name}",
                                                    "inputSchema": {
                                                        "type": "object",
                                                        "properties": {
                                                            "prompt": {"type": "string", "description": "User query"},
                                                            "modelId": {"type": "string", "description": "Optional model ID"},
                                                            "workspaceId": {"type": "string", "description": "Optional workspace ID"},
                                                        },
                                                        "required": ["prompt"],
                                                    },
                                                }],
                                            },
                                        }
                                    }
                                },
                                credentialProviderConfigurations=[{
                                    "credentialProviderType": "GATEWAY_IAM_ROLE"
                                }],
                            )
                            logger.info(f"Added target {target_name} to gateway {gateway_id}")
                        except Exception as e:
                            logger.warning(f"Failed to add target {target_name}: {e}")

        # If external agents changed, redeploy supervisor with updated A2A configs
        old_external = set(a for a in old_arns if a.startswith("catalog:"))
        new_external_set = set(new_external)
        if old_external != new_external_set:
            self._update_a2a_team_members(team, new_arns)

        # Update DynamoDB
        timestamp = datetime.utcnow().isoformat() + "Z"
        self.teams_table.update_item(
            Key={"teamId": team_id},
            UpdateExpression="SET agentArns = :arns, updatedAt = :ts ADD version :inc",
            ExpressionAttributeValues={
                ":arns": new_arns,
                ":ts": timestamp,
                ":inc": 1,
            },
        )

        logger.info(f"Team {team_id} members updated")
        return self.get_team(team_id)

    def invoke_team(self, team_id: str, message: str, session_id: str = None,
                    supervisor_model_id: str = None,
                    specialist_model_id: str = None) -> dict:
        """Invoke team's supervisor agent via AgentCore Runtime."""
        team = self.get_team(team_id)
        if not team or team.get("status") != "READY":
            raise ValueError(f"Team {team_id} not ready")

        self._update_last_access(team_id)
        self._increment_counter(team_id, "invocationCount")

        from botocore.config import Config as BotoConfig
        agentcore = boto3.client(
            "bedrock-agentcore",
            region_name=self._team_config.get("agentcoreRegion", "us-west-2"),
            config=BotoConfig(
                read_timeout=600,
                connect_timeout=10,
                retries={"max_attempts": 3, "mode": "adaptive"},
            ),
        )
        sid = session_id or str(uuid.uuid4())
        payload = {
            "prompt": message,
            "agentRuntimeArns": team["agentArns"],
            "session_id": sid,
        }
        # Pass memory ID for AgentCore Memory integration
        memory_id = team.get("memoryId", "")
        if memory_id:
            payload["memoryId"] = memory_id

        # Model selection: invocation input > team stored value > supervisor default
        effective_supervisor_model = supervisor_model_id or team.get("supervisorModelId", "")
        effective_specialist_model = specialist_model_id or team.get("specialistModelId", "")
        if effective_supervisor_model:
            payload["modelId"] = effective_supervisor_model  # Supervisor uses this as its own model
        if effective_specialist_model:
            payload["specialistModelId"] = effective_specialist_model  # Passed to specialist agents

        last_error = None
        for attempt in range(3):
            try:
                response = agentcore.invoke_agent_runtime(
                    agentRuntimeArn=team["supervisorRuntimeArn"],
                    runtimeSessionId=sid,
                    payload=json.dumps(payload).encode("utf-8"),
                )
                return self._process_streaming_response(response, sid)
            except Exception as e:
                last_error = e
                logger.warning(f"Invoke attempt {attempt + 1} failed: {e}")
                if attempt < 2:
                    time.sleep(2 ** attempt)

        self._increment_counter(team_id, "errorCount")
        raise last_error

    def _process_streaming_response(self, response: dict, session_id: str) -> dict:
        """Process streaming response from AgentCore Runtime."""
        result_chunks = []
        content_type = response.get("contentType", "")

        if "text/event-stream" in content_type:
            # Handle SSE streaming response
            for line in response["response"].iter_lines(chunk_size=10):
                if line:
                    decoded = line.decode("utf-8")
                    if decoded.startswith("data: "):
                        result_chunks.append(decoded[6:])
        elif content_type == "application/json":
            # Handle standard JSON response
            for chunk in response.get("response", []):
                result_chunks.append(chunk.decode("utf-8"))
        else:
            # Fallback: read all bytes from response stream
            for chunk in response.get("response", []):
                if isinstance(chunk, bytes):
                    result_chunks.append(chunk.decode("utf-8"))
                elif isinstance(chunk, dict) and "bytes" in chunk:
                    result_chunks.append(chunk["bytes"].decode("utf-8"))

        return {
            "response": "\n".join(result_chunks) if "text/event-stream" in content_type else "".join(result_chunks),
            "sessionId": session_id,
            "metadata": json.dumps({}),
        }

    def _update_last_access(self, team_id: str):
        """Update lastAccessedAt and refresh TTL."""
        now = datetime.utcnow().isoformat() + "Z"
        expires_at = int(time.time()) + (30 * 86400)
        try:
            self.teams_table.update_item(
                Key={"teamId": team_id},
                UpdateExpression="SET lastAccessedAt = :la, expiresAt = :exp",
                ExpressionAttributeValues={":la": now, ":exp": expires_at},
            )
        except Exception as e:
            logger.warning(f"Failed to update last access for {team_id}: {e}")

    def _increment_counter(self, team_id: str, field: str):
        """Atomically increment a counter field."""
        try:
            self.teams_table.update_item(
                Key={"teamId": team_id},
                UpdateExpression=f"ADD {field} :inc",
                ExpressionAttributeValues={":inc": 1},
            )
        except Exception as e:
            logger.warning(f"Failed to increment {field} for {team_id}: {e}")

    # ====================================================================
    # Agent Catalog CRUD
    # ====================================================================

    def register_agent_card(self, input_data: dict, user_id: str = None, user_email: str = None) -> dict:
        """외부 Agent Card를 검증하고 카탈로그에 등록."""
        from services.agent_card_schema import (
            validate_agent_card, create_catalog_record,
            DeploymentType, AgentStatus,
        )

        if not self.catalog_table:
            raise ValueError("Agent catalog is not configured")

        card = validate_agent_card(input_data)
        record = create_catalog_record(card, DeploymentType.EXTERNAL)

        # owner 정보 설정 (표시용 이메일 + 소유자 확인용 userId)
        if user_email:
            record["owner"] = {"team": user_email}
            record["ownerTeam"] = user_email
        if user_id:
            record["ownerId"] = user_id

        # Health check (엔드포인트 생존 확인)
        health_ok = self._check_agent_health(card.endpoint.health_check or card.endpoint.url)
        if health_ok:
            record["healthStatus"] = "HEALTHY"
        
        # External agents are ACTIVE upon registration regardless of health check
        record["status"] = AgentStatus.ACTIVE.value

        self.catalog_table.put_item(Item=record)
        logger.info(f"Registered agent card: {record['agentCardId']} ({card.name})")

        # 등록자에게 자동 구독 생성
        if user_id and self.subscriptions_table:
            try:
                self.subscribe_to_agent(user_id, record["agentCardId"], user_role="admin")
                logger.info(f"Auto-subscribed registrant {user_id} to {record['agentCardId']}")
            except Exception as e:
                logger.warning(f"Failed to auto-subscribe registrant: {e}")

        return record

    def get_agent_card(self, agent_card_id: str) -> dict:
        """카탈로그에서 Agent Card 조회."""
        if not self.catalog_table:
            raise ValueError("Agent catalog is not configured")

        response = self.catalog_table.get_item(Key={"agentCardId": agent_card_id})
        item = response.get("Item")
        if not item:
            raise ValueError(f"Agent card not found: {agent_card_id}")
        return item

    def list_agent_cards(self, status: str = None, deployment_type: str = None) -> list:
        """카탈로그의 Agent Card 목록 조회. GSI 필터링 지원. system agent 제외."""
        if not self.catalog_table:
            raise ValueError("Agent catalog is not configured")

        if status:
            response = self.catalog_table.query(
                IndexName="byStatus",
                KeyConditionExpression="#s = :status",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={":status": status},
            )
            items = response.get("Items", [])
        elif deployment_type:
            response = self.catalog_table.query(
                IndexName="byDeploymentType",
                KeyConditionExpression="deploymentType = :dt",
                ExpressionAttributeValues={":dt": deployment_type},
            )
            items = response.get("Items", [])
        else:
            items = self.catalog_table.scan().get("Items", [])

        # system agent (supervisor 등) 필터링
        return [i for i in items if not self._is_system_agent(i)]

    def _is_system_agent(self, catalog_item: dict) -> bool:
        """카탈로그 항목이 system agent인지 확인."""
        name = catalog_item.get("name", "")
        agent_core_id = catalog_item.get("agentCoreAgentId", "")
        # supervisor agent는 이름에 team_supervisor 포함
        if "team_supervisor" in name or "supervisor" in name.lower():
            return True
        # AgentCore agent인 경우 AgentsTable에서 isSystemAgent 확인
        if agent_core_id and self.agents_table:
            try:
                resp = self.agents_table.get_item(Key={"agentId": agent_core_id})
                if resp.get("Item", {}).get("isSystemAgent"):
                    return True
            except Exception:
                pass
        return False

    def update_agent_card(self, agent_card_id: str, input_data: dict) -> dict:
        """Agent Card 업데이트. 엔드포인트 변경 시 health check 재수행."""
        from services.agent_card_schema import is_breaking_change
        from datetime import datetime, timezone

        if not self.catalog_table:
            raise ValueError("Agent catalog is not configured")

        existing = self.get_agent_card(agent_card_id)
        now = datetime.now(timezone.utc).isoformat()

        update_expr_parts = ["#ua = :now"]
        attr_names = {"#ua": "updatedAt"}
        attr_values = {":now": now}

        # 버전 변경 시 이력 추가
        new_version = input_data.get("version")
        if new_version and new_version != existing.get("version"):
            history = existing.get("versionHistory", [])
            history.append({"version": new_version, "timestamp": now, "action": "updated"})
            update_expr_parts.append("versionHistory = :vh")
            attr_values[":vh"] = history

        # 허용된 필드만 업데이트
        updatable = ["name", "version", "description", "endpoint", "skills",
                      "authentication", "sla", "costModel", "tags"]
        for field in updatable:
            if field in input_data:
                safe = field.replace(".", "_")
                update_expr_parts.append(f"#{safe} = :{safe}")
                attr_names[f"#{safe}"] = field
                attr_values[f":{safe}"] = input_data[field]

        # 엔드포인트 변경 시 health check 재수행
        if "endpoint" in input_data:
            ep = input_data["endpoint"]
            health_url = ep.get("healthCheck") or ep.get("url", "")
            if self._check_agent_health(health_url):
                update_expr_parts.append("healthStatus = :hs")
                attr_values[":hs"] = "HEALTHY"
            else:
                update_expr_parts.append("healthStatus = :hs")
                attr_values[":hs"] = "UNKNOWN"

        self.catalog_table.update_item(
            Key={"agentCardId": agent_card_id},
            UpdateExpression="SET " + ", ".join(update_expr_parts),
            ExpressionAttributeNames=attr_names,
            ExpressionAttributeValues=attr_values,
        )

        return self.get_agent_card(agent_card_id)

    def delete_agent_card(self, agent_card_id: str, user_id: str = None, user_role: str = "user", force: bool = False) -> bool:
        """Agent Card 삭제 (lifecycle 적용).

        삭제 정책:
        - 소유자 또는 admin만 삭제 가능
        - team에서 참조 중이면 삭제 거부
        - ACTIVE 구독이 있으면 DEPRECATED로 전환 (새 구독 차단, 기존 유지)
        - 구독이 없거나 force=True(admin)이면 완전 삭제 + 구독 자동 REVOKED
        """
        from datetime import datetime, timezone

        if not self.catalog_table:
            raise ValueError("Agent catalog is not configured")

        existing = self.get_agent_card(agent_card_id)

        # 소유자 또는 admin만 삭제 가능
        is_admin = (user_role == "admin")
        owner_id = existing.get("ownerId", "")
        owner_team = existing.get("ownerTeam", "")
        is_owner = (user_id and (user_id == owner_id or user_id == owner_team or user_id in str(owner_team)))
        if not is_admin and not is_owner:
            raise ValueError("Only the owner or admin can delete this agent")

        # team 참조 무결성 확인
        agent_core_id = existing.get("agentCoreAgentId")
        runtime_arn = existing.get("endpoint", {}).get("url", "") if isinstance(existing.get("endpoint"), dict) else ""
        if self.teams_table:
            teams = self.teams_table.scan().get("Items", [])
            check_ids = [x for x in [agent_core_id, runtime_arn] if x]
            referencing = [t["teamName"] for t in teams
                          if any(cid in (t.get("agentArns") or []) for cid in check_ids)]
            if referencing:
                raise ValueError(
                    f"Cannot delete: referenced by teams: {', '.join(referencing)}"
                )

        # ACTIVE 구독 확인
        active_subs = []
        if self.subscriptions_table:
            response = self.subscriptions_table.query(
                IndexName="byAgentCardId",
                KeyConditionExpression="agentCardId = :acid",
                ExpressionAttributeValues={":acid": agent_card_id},
            )
            all_subs = response.get("Items", [])

            # 삭제 요청자의 구독 자동 해지
            for s in all_subs:
                if s.get("userId") == user_id and s.get("status") == "ACTIVE":
                    self.subscriptions_table.update_item(
                        Key={"subscriptionId": s["subscriptionId"]},
                        UpdateExpression="SET #s = :revoked",
                        ExpressionAttributeNames={"#s": "status"},
                        ExpressionAttributeValues={":revoked": "REVOKED"},
                    )
                    logger.info(f"Auto-revoked requester's subscription: {s['subscriptionId']}")

            # admin이면 소유자(owner) 구독도 자동 해지
            if is_admin:
                for s in all_subs:
                    if s.get("status") == "ACTIVE" and s.get("userId") != user_id:
                        approved_by = s.get("approvedBy", "")
                        if "owner" in approved_by:
                            self.subscriptions_table.update_item(
                                Key={"subscriptionId": s["subscriptionId"]},
                                UpdateExpression="SET #s = :revoked",
                                ExpressionAttributeNames={"#s": "status"},
                                ExpressionAttributeValues={":revoked": "REVOKED"},
                            )
                            logger.info(f"Admin auto-revoked owner subscription: {s['subscriptionId']}")

            # 남은 ACTIVE 구독 확인 (요청자 + owner 제외)
            # 다시 조회해서 최신 상태 확인
            response2 = self.subscriptions_table.query(
                IndexName="byAgentCardId",
                KeyConditionExpression="agentCardId = :acid",
                ExpressionAttributeValues={":acid": agent_card_id},
            )
            active_subs = [s for s in response2.get("Items", []) if s.get("status") == "ACTIVE"]

        now = datetime.now(timezone.utc).isoformat()

        if active_subs and not force:
            # ACTIVE 구독이 있으면 DEPRECATED로 전환
            self.catalog_table.update_item(
                Key={"agentCardId": agent_card_id},
                UpdateExpression="SET #s = :s, updatedAt = :u, deprecatedAt = :d, deprecatedBy = :db",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={
                    ":s": "DEPRECATED", ":u": now, ":d": now,
                    ":db": user_id or "unknown",
                },
            )
            self._log_audit_event("DEPRECATE_AGENT", user_id or "unknown", {
                "agentCardId": agent_card_id, "agentName": existing.get("name", ""),
                "activeSubscriptions": len(active_subs),
            })
            logger.info(f"Agent {agent_card_id} deprecated (has {len(active_subs)} active subscriptions)")
            return True

        # 구독이 없거나 force 삭제: 관련 구독 모두 REVOKED 처리 후 삭제
        if self.subscriptions_table:
            response = self.subscriptions_table.query(
                IndexName="byAgentCardId",
                KeyConditionExpression="agentCardId = :acid",
                ExpressionAttributeValues={":acid": agent_card_id},
            )
            for sub in response.get("Items", []):
                if sub.get("status") in ("ACTIVE", "PENDING"):
                    self.subscriptions_table.delete_item(
                        Key={"subscriptionId": sub["subscriptionId"]},
                    )

        self.catalog_table.delete_item(Key={"agentCardId": agent_card_id})
        self._log_audit_event("DELETE_AGENT", user_id or "unknown", {
            "agentCardId": agent_card_id, "agentName": existing.get("name", ""),
            "force": force,
        })
        logger.info(f"Deleted agent card: {agent_card_id} (force={force})")

        # AgentCore 배포 agent인 경우 AgentsTable + Runtime도 삭제
        agent_core_id = existing.get("agentCoreAgentId")
        if agent_core_id:
            try:
                import boto3
                cleanup_fn = os.environ.get("CLEANUP_AGENT_FUNCTION_NAME", "")
                if cleanup_fn:
                    lambda_client = boto3.client("lambda")
                    import json as _json
                    lambda_client.invoke(
                        FunctionName=cleanup_fn,
                        InvocationType="RequestResponse",
                        Payload=_json.dumps({"agentId": agent_core_id, "userId": user_id or ""}),
                    )
                    logger.info(f"Cleanup Lambda invoked for AgentCore agent: {agent_core_id}")
            except Exception as e:
                logger.warning(f"Failed to cleanup AgentCore agent {agent_core_id}: {e}")

        return True

    def _check_agent_health(self, url: str) -> bool:
        """엔드포인트 health check (5초 타임아웃)."""
        if not url:
            return False
        try:
            import urllib.request
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status == 200
        except Exception as e:
            logger.warning(f"Health check failed for {url}: {e}")
            return False

    # ====================================================================
    # Workspace-as-Agent
    # ====================================================================

    def create_workspace_agentic_rag(self, workspace_id: str, workspace_name: str, user_id: str) -> dict:
        """workspace에 대한 Agentic RAG를 카탈로그에 PENDING 상태로 등록.

        endpoint URL은 배포 완료 전이므로 비워두고,
        save-agent-metadata Lambda가 배포 완료 시 실제 ARN으로 업데이트.
        """
        if not self.catalog_table:
            raise ValueError("Agent catalog is not configured")

        timestamp = datetime.utcnow().isoformat() + "Z"
        agent_card_id = str(uuid.uuid4())

        record = {
            "agentCardId": agent_card_id,
            "name": f"agentic-rag-{workspace_name}",
            "version": "1.0.0",
            "description": "Search and analyze documents in workspace using RAG (Retrieval Augmented Generation). Answers questions about uploaded documents including financial products, policies, contracts, reports, and other workspace content. Provides accurate answers with source citations from user documents. Use for queries about specific information in user-uploaded documents.",
            "endpoint": {"url": "", "protocol": "MCP/1.0"},
            "skills": [{
                "id": "document-search",
                "name": "Document Search",
                "description": f"{workspace_name} workspace의 문서를 시맨틱 검색",
                "tags": ["rag", "search", workspace_name],
            }],
            "dataClassification": "internal_data",
            "owner": {"team": user_id},
            "ownerTeam": user_id,
            "ownerId": user_id,
            "tags": ["rag", "workspace", workspace_name],
            "status": "PENDING",
            "healthStatus": "UNKNOWN",
            "deploymentType": "agentic_rag",
            "workspaceId": workspace_id,
            "defaultInputModes": ["text"],
            "defaultOutputModes": ["text"],
            "consecutiveFailures": 0,
            "versionHistory": [{"version": "1.0.0", "timestamp": timestamp, "action": "created"}],
            "createdAt": timestamp,
            "updatedAt": timestamp,
        }

        self.catalog_table.put_item(Item=record)
        logger.info(f"Registered workspace Agentic RAG: {agent_card_id} for workspace {workspace_id}")

        # 소유자 자동 구독
        if self.subscriptions_table:
            self.subscriptions_table.put_item(Item={
                "subscriptionId": str(uuid.uuid4()),
                "userId": user_id,
                "agentCardId": agent_card_id,
                "agentName": f"agentic-rag-{workspace_name}",
                "status": "ACTIVE",
                "approvedBy": "system (owner)",
                "approvedAt": timestamp,
                "createdAt": timestamp,
            })

        return record

    def deploy_workspace_agentic_rag(self, workspace_id: str, workspace_name: str, user_id: str) -> str:
        """Workspace Agentic RAG를 실제 배포 파이프라인에 트리거.

        S3 Asset에서 agentic_rag 코드를 다운로드 → workspace 설정 주입 → 재패키징 → artifacts bucket 업로드.
        EventBridge가 S3 업로드를 감지하여 Step Functions 배포 파이프라인을 자동 트리거한다.

        Returns:
            agent_id: 생성된 agent의 ID
        """
        import tempfile
        import zipfile
        from pathlib import Path

        asset_bucket = self._team_config.get("agenticRagAssetBucket")
        asset_key = self._team_config.get("agenticRagAssetKey")
        if not asset_bucket or not asset_key:
            raise ValueError("Agentic RAG Asset not configured in team config (agenticRagAssetBucket/agenticRagAssetKey)")

        artifacts_bucket = os.environ["AGENT_ARTIFACTS_BUCKET_NAME"]
        agent_id = str(uuid.uuid4()).replace("-", "_")
        agent_name = f"agentic_rag_{workspace_name}"
        s3_key = f"agents/{user_id}/{agent_id}/source.zip"

        with tempfile.TemporaryDirectory() as temp_dir:
            work_dir = Path(temp_dir)

            # 1. S3 Asset에서 원본 ZIP 다운로드
            asset_path = work_dir / "asset.zip"
            self.s3_client.download_file(asset_bucket, asset_key, str(asset_path))

            # 2. ZIP 해제
            extract_dir = work_dir / "extracted"
            extract_dir.mkdir()
            with zipfile.ZipFile(asset_path, "r") as zf:
                zf.extractall(extract_dir)

            # 3. 재패키징 (.env 불필요 — WORKSPACE_ID는 deploy-to-agentcore에서 environmentVariables로 전달)
            deploy_zip = work_dir / "source.zip"
            with zipfile.ZipFile(deploy_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in extract_dir.rglob("*"):
                    if f.is_file():
                        zf.write(f, f.relative_to(extract_dir))

            # 5. AgentsTable에 agent 레코드 생성
            timestamp = datetime.utcnow().isoformat() + "Z"
            self.agents_table.put_item(Item={
                "agentId": agent_id,
                "userId": user_id,
                "agentName": agent_name,
                "description": "Search and analyze documents in workspace using RAG (Retrieval Augmented Generation). Answers questions about uploaded documents including financial products, policies, contracts, reports, and other workspace content. Provides accurate answers with source citations from user documents. Use for queries about specific information in user-uploaded documents.",
                "s3SourceKey": s3_key,
                "deploymentStatus": "CREATING",
                "deploymentType": "direct_code",
                "agentVersion": 1,
                "activeVersion": 1,
                "workspaceId": workspace_id,
                "createdAt": timestamp,
                "updatedAt": timestamp,
            })

            # 6. artifacts bucket에 업로드 (EventBridge → Step Functions 자동 트리거)
            self.s3_client.upload_file(str(deploy_zip), artifacts_bucket, s3_key)

        logger.info(f"Triggered Agentic RAG deployment: {agent_id} for workspace {workspace_id}")
        return agent_id

    def search_agent_cards(self, query: str, status: str = None,
                           deployment_type: str = None,
                           data_classification: str = None) -> list:
        """Agent Card 텍스트 검색. name, description, tags에서 query를 포함하는 항목 반환."""
        if not self.catalog_table:
            raise ValueError("Agent catalog is not configured")

        # GSI 필터가 있으면 GSI 쿼리, 없으면 scan
        if status:
            response = self.catalog_table.query(
                IndexName="byStatus",
                KeyConditionExpression="#s = :status",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={":status": status},
            )
            items = response.get("Items", [])
        elif deployment_type:
            response = self.catalog_table.query(
                IndexName="byDeploymentType",
                KeyConditionExpression="deploymentType = :dt",
                ExpressionAttributeValues={":dt": deployment_type},
            )
            items = response.get("Items", [])
        else:
            items = self.catalog_table.scan().get("Items", [])

        # 텍스트 검색 필터링
        query_lower = query.lower()
        results = []
        for item in items:
            searchable = " ".join([
                item.get("name", ""),
                item.get("description", ""),
                " ".join(item.get("tags", [])),
            ]).lower()
            if query_lower in searchable:
                results.append(item)

        # 추가 필터
        if data_classification:
            results = [r for r in results if r.get("dataClassification") == data_classification]

        # HEALTHY 우선 정렬
        def sort_key(item):
            hs = item.get("healthStatus", "UNKNOWN")
            priority = {"HEALTHY": 0, "UNKNOWN": 1, "UNHEALTHY": 2, "SUSPENDED": 3}
            return priority.get(hs, 4)

        results.sort(key=sort_key)
        return results

    # ====================================================================
    # Agent Subscriptions
    # ====================================================================

    def subscribe_to_agent(self, user_id: str, agent_card_id: str, user_role: str = "user",
                          user_email: str = "", reason: str = "") -> dict:
        """Agent 구독 신청. 모든 구독은 admin 승인 필요."""
        import uuid
        from datetime import datetime, timezone

        if not self.subscriptions_table or not self.catalog_table:
            raise ValueError("Subscriptions not configured")

        agent = self.get_agent_card(agent_card_id)

        # DEPRECATED agent는 새 구독 차단
        if agent.get("status") == "DEPRECATED":
            raise ValueError("Cannot subscribe to a deprecated agent")

        # 중복 구독 방지
        existing_subs = self.subscriptions_table.query(
            IndexName="byUserId",
            KeyConditionExpression="userId = :uid",
            ExpressionAttributeValues={":uid": user_id},
        ).get("Items", [])
        for s in existing_subs:
            if s.get("agentCardId") == agent_card_id and s.get("status") in ("ACTIVE", "PENDING"):
                raise ValueError(f"Already {'subscribed' if s['status'] == 'ACTIVE' else 'pending approval'}")

        now = datetime.now(timezone.utc).isoformat()
        auto_approve = (user_role == "admin")

        subscription = {
            "subscriptionId": str(uuid.uuid4()),
            "userId": user_id,
            "userEmail": user_email or user_id,
            "agentCardId": agent_card_id,
            "agentName": agent.get("name", ""),
            "status": "ACTIVE" if auto_approve else "PENDING",
            "createdAt": now,
        }
        if reason:
            subscription["reason"] = reason
        if auto_approve:
            subscription["approvedBy"] = "system (admin)"
            subscription["approvedAt"] = now

        self.subscriptions_table.put_item(Item=subscription)
        self._log_audit_event("SUBSCRIBE", user_id, {
            "agentCardId": agent_card_id, "agentName": agent.get("name", ""),
            "autoApproved": auto_approve, "userRole": user_role,
        })
        logger.info(f"Subscription created: {subscription['subscriptionId']} (auto={auto_approve}, role={user_role})")
        return subscription

    def approve_subscription(self, subscription_id: str, approver: str) -> dict:
        """관리자가 구독 승인. PENDING 상태만 승인 가능."""
        from datetime import datetime, timezone

        if not self.subscriptions_table:
            raise ValueError("Subscriptions not configured")

        # 현재 상태 확인
        resp = self.subscriptions_table.get_item(Key={"subscriptionId": subscription_id})
        sub = resp.get("Item")
        if not sub:
            raise ValueError(f"Subscription not found: {subscription_id}")
        if sub.get("status") != "PENDING":
            raise ValueError(f"Cannot approve: subscription is {sub.get('status')}, not PENDING")

        now = datetime.now(timezone.utc).isoformat()
        self.subscriptions_table.update_item(
            Key={"subscriptionId": subscription_id},
            UpdateExpression="SET #s = :active, approvedBy = :by, approvedAt = :at",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":active": "ACTIVE", ":by": approver, ":at": now,
            },
        )
        sub["status"] = "ACTIVE"
        sub["approvedBy"] = approver
        sub["approvedAt"] = now
        self._log_audit_event("APPROVE_SUBSCRIPTION", approver, {
            "subscriptionId": subscription_id,
            "agentCardId": sub.get("agentCardId", ""),
            "userId": sub.get("userId", ""),
        })
        return sub

    def revoke_subscription(self, subscription_id: str, user_id: str = None, user_role: str = "user",
                           is_rejection: bool = False) -> bool:
        """구독 해지 또는 거부.
        - 해지(ACTIVE→삭제): 레코드 삭제
        - 거부(PENDING→REJECTED): 상태 변경
        DEPRECATED agent의 마지막 구독이 해지되면 자동으로 카탈로그에서 삭제."""
        if not self.subscriptions_table:
            raise ValueError("Subscriptions not configured")

        response = self.subscriptions_table.get_item(Key={"subscriptionId": subscription_id})
        sub = response.get("Item")
        if not sub:
            raise ValueError(f"Subscription not found: {subscription_id}")

        is_admin = (user_role == "admin")
        is_owner = (user_id and sub.get("userId") == user_id)
        if not is_admin and not is_owner:
            raise ValueError("Only the subscription owner or admin can revoke")

        current_status = sub.get("status", "")

        if current_status == "PENDING" and is_rejection:
            # 거부: REJECTED 상태로 변경 (user에게 피드백)
            from datetime import datetime, timezone
            now = datetime.now(timezone.utc).isoformat()
            self.subscriptions_table.update_item(
                Key={"subscriptionId": subscription_id},
                UpdateExpression="SET #s = :rejected, rejectedAt = :r, rejectedBy = :rb",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={
                    ":rejected": "REJECTED", ":r": now, ":rb": user_id or "admin",
                },
            )
            self._log_audit_event("REJECT_SUBSCRIPTION", user_id or "admin", {
                "subscriptionId": subscription_id,
                "agentCardId": sub.get("agentCardId", ""),
            })
            return True

        # 해지: 레코드 삭제 전, 발급된 JWT들을 denylist에 cascade 기록
        # (token exp가 남아있는 토큰만 대상 — 만료된 건 의미 없음)
        self._cascade_revoke_tokens(sub, user_id or "admin")

        self.subscriptions_table.delete_item(Key={"subscriptionId": subscription_id})
        self._log_audit_event("REVOKE_SUBSCRIPTION", user_id or "admin", {
            "subscriptionId": subscription_id,
            "agentCardId": sub.get("agentCardId", ""),
        })

        # DEPRECATED agent의 마지막 구독이 해지되면 카탈로그에서 자동 삭제
        agent_card_id = sub.get("agentCardId")
        if agent_card_id and self.catalog_table and current_status == "ACTIVE":
            try:
                card = self.catalog_table.get_item(Key={"agentCardId": agent_card_id}).get("Item")
                if card and card.get("status") == "DEPRECATED":
                    remaining = self.subscriptions_table.query(
                        IndexName="byAgentCardId",
                        KeyConditionExpression="agentCardId = :acid",
                        ExpressionAttributeValues={":acid": agent_card_id},
                    ).get("Items", [])
                    active_remaining = [s for s in remaining
                                       if s.get("status") == "ACTIVE" and s.get("subscriptionId") != subscription_id]
                    if not active_remaining:
                        self.catalog_table.delete_item(Key={"agentCardId": agent_card_id})
                        logger.info(f"Auto-deleted DEPRECATED agent {agent_card_id}")
                        self._log_audit_event("DELETE_AGENT", "system", {
                            "agentCardId": agent_card_id,
                            "reason": "last_subscription_revoked",
                        })
                        agent_core_id = card.get("agentCoreAgentId")
                        if agent_core_id:
                            try:
                                import boto3
                                cleanup_fn = os.environ.get("CLEANUP_AGENT_FUNCTION_NAME", "")
                                if cleanup_fn:
                                    lambda_client = boto3.client("lambda")
                                    import json as _json
                                    lambda_client.invoke(
                                        FunctionName=cleanup_fn,
                                        InvocationType="RequestResponse",
                                        Payload=_json.dumps({"agentId": agent_core_id, "userId": ""}),
                                    )
                            except Exception as ce:
                                logger.warning(f"Failed to cleanup AgentCore agent {agent_core_id}: {ce}")
            except Exception as e:
                logger.warning(f"Failed to auto-cleanup DEPRECATED agent: {e}")

        return True

    def _cascade_revoke_tokens(self, sub: dict, revoker_id: str) -> None:
        """구독에 연결된 발급 JWT들을 denylist에 기록.

        sub["activeJtis"] = [{"jti": "...", "exp": 12345}, ...]
        token-issuer Lambda가 append하는 형식. exp가 지난 항목은 건너뜀.
        denylist_table 미설정 시 조용히 스킵 (구독 해지 자체는 성공).
        """
        if not self.denylist_table:
            return
        jtis = sub.get("activeJtis") or []
        if not jtis:
            return

        from datetime import datetime, timezone
        now_epoch = int(datetime.now(timezone.utc).timestamp())
        revoked_at_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        subscription_id = sub.get("subscriptionId", "")
        agent_card_id = sub.get("agentCardId", "")
        user_id_of_sub = sub.get("userId", "")

        written = 0
        for entry in jtis:
            try:
                jti = entry.get("jti") if isinstance(entry, dict) else None
                exp_val = entry.get("exp") if isinstance(entry, dict) else None
                if not jti or not exp_val:
                    continue
                exp_int = int(exp_val)
                if exp_int <= now_epoch:
                    continue  # 이미 만료된 토큰
                self.denylist_table.put_item(Item={
                    "jti": jti,
                    "subscriptionId": subscription_id,
                    "agentCardId": agent_card_id,
                    "userId": user_id_of_sub,
                    "revokedAt": revoked_at_iso,
                    "reason": "subscription_revoked",
                    "expiresAt": exp_int,
                    "revokedBy": revoker_id,
                })
                written += 1
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Failed to cascade-revoke jti: {e}")
        if written:
            logger.info({
                "event": "subscription_tokens_cascaded",
                "subscriptionId": subscription_id,
                "agentCardId": agent_card_id,
                "revokedCount": written,
            })

    def get_agent_token_endpoints(self) -> dict:
        """OAuth 2.0 엔드포인트(issuer, token, revoke, jwks) 반환.

        프론트엔드 및 A의 agent 개발자가 JWT 검증을 구성할 때 사용.
        TeamConfig SSM Parameter에서 배포 시 주입된 URL을 읽는다.
        """
        return {
            "issuer": self._team_config.get("agentTokenIssuer", "") or "",
            "tokenEndpoint": self._team_config.get("agentTokenEndpoint", "") or "",
            "jwksUri": self._team_config.get("agentTokenJwksUri", "") or "",
            "revocationEndpoint": self._team_config.get("agentTokenRevocationEndpoint", "") or "",
        }

    def list_all_subscriptions(self) -> list:
        """모든 구독 목록 반환 (admin용)."""
        if not self.subscriptions_table:
            raise ValueError("Subscriptions not configured")

        response = self.subscriptions_table.scan()
        return response.get("Items", [])

    def get_agent_access_info(self, user_id: str, agent_card_id: str) -> dict:
        """구독 확인 후 agent 접속 정보 + 임시 자격증명 반환. 외부 시스템 연동용.

        AgentCore agent: STS AssumeRole로 15분짜리 임시 credentials 발급
        외부 agent: endpoint + 인증 방식만 반환 (credentials 없음)
        """
        if not self.catalog_table or not self.subscriptions_table:
            raise ValueError("Catalog/Subscriptions not configured")

        # 1. 구독 상태 확인
        subs = self.subscriptions_table.query(
            IndexName="byUserId",
            KeyConditionExpression="userId = :uid",
            ExpressionAttributeValues={":uid": user_id},
        ).get("Items", [])
        active_sub = None
        for s in subs:
            if s.get("agentCardId") == agent_card_id and s.get("status") == "ACTIVE":
                active_sub = s
                break
        if not active_sub:
            raise ValueError("No active subscription for this agent")

        # 2. 카탈로그에서 agent 정보 조회
        card = self.get_agent_card(agent_card_id)
        ep = card.get("endpoint", {})
        if isinstance(ep, str):
            ep = json.loads(ep)

        deployment_type = card.get("deploymentType", "external")
        url = ep.get("url", "")
        protocol = ep.get("protocol", "MCP/1.0")

        # 3. 인증 방식 + 임시 자격증명
        if deployment_type in ("agentcore", "agent_team"):
            auth_info = {"method": "sigv4", "region": "us-west-2"}
            # STS AssumeRole로 15분짜리 임시 credentials 발급
            invocation_role_arn = self._team_config.get("agentInvocationRoleArn", "")
            if invocation_role_arn:
                try:
                    sts = boto3.client("sts")
                    assumed = sts.assume_role(
                        RoleArn=invocation_role_arn,
                        RoleSessionName=f"agent-access-{user_id[:8]}-{agent_card_id[:8]}",
                        DurationSeconds=900,  # 15분
                    )
                    creds = assumed["Credentials"]
                    auth_info["credentials"] = {
                        "accessKeyId": creds["AccessKeyId"],
                        "secretAccessKey": creds["SecretAccessKey"],
                        "sessionToken": creds["SessionToken"],
                        "expiration": creds["Expiration"].isoformat(),
                    }
                    logger.info(f"Issued temporary credentials for {user_id} → {agent_card_id}")
                except Exception as e:
                    logger.warning(f"Failed to issue temporary credentials: {e}")
        else:
            card_auth = card.get("authentication")
            if card_auth:
                if isinstance(card_auth, str):
                    card_auth = json.loads(card_auth)
                auth_info = {"method": card_auth.get("method", "none")}
            else:
                auth_info = {"method": "none"}
            # 외부 agent의 경우 OAuth 2.0 JWT 발급 엔드포인트 힌트 포함
            # → 사용자 B가 POST /oauth/token으로 토큰 발급 후 A의 agent에 Bearer 호출
            token_ep = self.get_agent_token_endpoints()
            if token_ep.get("tokenEndpoint"):
                auth_info["tokenEndpoint"] = token_ep["tokenEndpoint"]
                auth_info["issuer"] = token_ep["issuer"]
                auth_info["jwksUri"] = token_ep["jwksUri"]
                auth_info["expectedAudience"] = agent_card_id
                auth_info["recommendedMethod"] = "JWT_Bearer"

        self._log_audit_event("AGENT_ACCESS_INFO", user_id, {
            "agentCardId": agent_card_id, "agentName": card.get("name", ""),
            "deploymentType": deployment_type, "credentialsIssued": "credentials" in auth_info,
        })

        return {
            "agentName": card.get("name", ""),
            "agentCardId": agent_card_id,
            "deploymentType": deployment_type,
            "endpoint": url,
            "protocol": protocol,
            "authentication": auth_info,
        }

    def list_my_subscriptions(self, user_id: str) -> list:
        """사용자의 구독 목록 조회 (카탈로그 정보 포함)."""
        if not self.subscriptions_table:
            return []
        response = self.subscriptions_table.query(
            IndexName="byUserId",
            KeyConditionExpression="userId = :uid",
            ExpressionAttributeValues={":uid": user_id},
        )
        subs = response.get("Items", [])

        # 카탈로그 정보 보강
        if self.catalog_table and subs:
            for sub in subs:
                try:
                    card = self.catalog_table.get_item(
                        Key={"agentCardId": sub.get("agentCardId", "")},
                    ).get("Item")
                    if card:
                        sub["agentDescription"] = card.get("description", "")
                        sub["agentVersion"] = card.get("version", "")
                        sub["agentDeploymentType"] = card.get("deploymentType", "")
                except Exception:
                    pass

        return subs

    def list_my_active_tokens(
        self, user_id: str, agent_card_id: str | None = None
    ) -> list:
        """현재 사용자의 미만료 활성 JWT 요약 목록.

        AgentSubscriptionsTable의 activeJtis(token-issuer Lambda가 append하는
        [{jti, exp}, ...]) 에서 exp > now 인 항목만 반환.

        agent_card_id가 주어지면 해당 agent로 필터링.
        """
        if not self.subscriptions_table:
            return []

        from datetime import datetime, timezone
        now_epoch = int(datetime.now(timezone.utc).timestamp())

        response = self.subscriptions_table.query(
            IndexName="byUserId",
            KeyConditionExpression="userId = :uid",
            ExpressionAttributeValues={":uid": user_id},
        )
        subs = response.get("Items", [])

        # agent_name 해소: 구독 row에 없으면 카탈로그에서
        name_cache: dict = {}

        def _resolve_name(acid: str, sub_row: dict) -> str:
            if sub_row.get("agentName"):
                return str(sub_row.get("agentName") or "")
            if acid in name_cache:
                return name_cache[acid]
            if self.catalog_table and acid:
                try:
                    card = self.catalog_table.get_item(
                        Key={"agentCardId": acid}
                    ).get("Item")
                    name = str((card or {}).get("name", "")) if card else ""
                except Exception:
                    name = ""
            else:
                name = ""
            name_cache[acid] = name
            return name

        results: list = []
        for sub in subs:
            # ACTIVE 구독만 고려
            if sub.get("status") != "ACTIVE":
                continue
            acid = str(sub.get("agentCardId") or "")
            if agent_card_id and acid != agent_card_id:
                continue
            jtis = sub.get("activeJtis") or []
            subscription_id = str(sub.get("subscriptionId") or "")
            agent_name = _resolve_name(acid, sub)
            for entry in jtis:
                try:
                    if not isinstance(entry, dict):
                        continue
                    jti = entry.get("jti")
                    exp_val = entry.get("exp")
                    if not jti or not exp_val:
                        continue
                    exp_int = int(exp_val)
                    if exp_int <= now_epoch:
                        continue  # 자연 만료
                    exp_iso = datetime.fromtimestamp(
                        exp_int, tz=timezone.utc
                    ).strftime("%Y-%m-%dT%H:%M:%SZ")
                    results.append({
                        "jti": str(jti),
                        "agentCardId": acid,
                        "agentName": agent_name,
                        "subscriptionId": subscription_id,
                        "exp": exp_int,
                        "expIso": exp_iso,
                    })
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Skipping bad activeJtis entry: {e}")

        # 만료 임박순 정렬 (빠른 것이 먼저)
        results.sort(key=lambda r: r["exp"])
        return results

    def list_pending_subscriptions(self) -> list:
        """승인 대기 중인 구독 목록 (관리자용)."""
        if not self.subscriptions_table:
            return []
        response = self.subscriptions_table.scan(
            FilterExpression="#s = :pending",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":pending": "PENDING"},
        )
        return response.get("Items", [])

    # ====================================================================
    # Audit Log
    # ====================================================================

    def _log_audit_event(self, event_type: str, user_id: str, details: dict) -> None:
        """감사 이벤트를 AgentCatalogTable에 기록 (별도 테이블 없이 로깅)."""
        from datetime import datetime, timezone
        event = {
            "type": event_type,
            "userId": user_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **details,
        }
        logger.info(f"AUDIT: {json.dumps(event, default=str)}")

    # ====================================================================
    # Team-as-Agent: 카탈로그 자동 등록/제거
    # ====================================================================

    def _register_team_to_catalog(self, team: dict) -> None:
        """READY 상태의 team을 카탈로그에 agent_team으로 등록."""
        if not self.catalog_table:
            return
        try:
            from services.agent_card_schema import (
                validate_agent_card, create_catalog_record, DeploymentType,
            )
            team_id = team.get("teamId", "")
            team_name = team.get("teamName", team_id)
            runtime_arn = team.get("supervisorRuntimeArn", "")

            # 이미 등록되어 있으면 스킵
            existing = self.catalog_table.scan(
                FilterExpression="teamId = :tid",
                ExpressionAttributeValues={":tid": team_id},
                Limit=1,
            ).get("Items", [])
            if existing:
                return

            card_data = {
                "name": team_name,
                "version": "1.0.0",
                "description": team.get("description") or f"Agent Team: {team_name}",
                "endpoint": {"url": runtime_arn, "protocol": "MCP/1.0"},
                "skills": [],
                "dataClassification": "internal_data",
                "owner": {"team": team.get("userEmail") or team.get("userId", "unknown")},
                "tags": ["agent-team"],
            }
            card = validate_agent_card(card_data)
            record = create_catalog_record(card, DeploymentType.AGENT_TEAM, team_id=team_id)
            record["status"] = "ACTIVE"
            record["healthStatus"] = "HEALTHY"
            record["ownerId"] = team.get("userId", "")
            record["ownerTeam"] = team.get("userEmail") or team.get("userId", "unknown")
            self.catalog_table.put_item(Item=record)
            logger.info(f"Registered team {team_name} to catalog: {record['agentCardId']}")

            # 소유자 자동 구독
            user_id = team.get("userId", "")
            if user_id and self.subscriptions_table:
                try:
                    self.subscribe_to_agent(user_id, record["agentCardId"], user_role="admin",
                                           user_email=team.get("userEmail", ""))
                    logger.info(f"Auto-subscribed team owner {user_id} to {record['agentCardId']}")
                except Exception as sub_err:
                    logger.warning(f"Failed to auto-subscribe team owner: {sub_err}")
        except Exception as e:
            logger.warning(f"Failed to register team to catalog: {e}")

    def _remove_team_from_catalog(self, team_id: str) -> None:
        """team 삭제 시 카탈로그에서 제거."""
        if not self.catalog_table:
            return
        try:
            items = self.catalog_table.scan(
                FilterExpression="teamId = :tid",
                ExpressionAttributeValues={":tid": team_id},
            ).get("Items", [])
            for item in items:
                self.catalog_table.delete_item(Key={"agentCardId": item["agentCardId"]})
                logger.info(f"Removed team catalog entry: {item['agentCardId']}")
        except Exception as e:
            logger.warning(f"Failed to remove team from catalog: {e}")

    def _check_circular_reference(self, new_team_id: str, agent_arns: List[str], visited: set = None, depth: int = 0) -> None:
        """순환 참조 및 깊이 제한 검증. 재귀적으로 sub-agent team을 탐색."""
        if depth > 5:
            raise ValueError("Team nesting depth exceeds maximum (5)")
        if visited is None:
            visited = set()
        visited.add(new_team_id)

        if not self.teams_table:
            return

        for arn in agent_arns:
            # AgentTeamsTable에서 이 ARN을 supervisorRuntimeArn으로 가진 team 찾기
            teams = self.teams_table.scan(
                FilterExpression="supervisorRuntimeArn = :arn",
                ExpressionAttributeValues={":arn": arn},
                Limit=1,
            ).get("Items", [])

            for sub_team in teams:
                sub_id = sub_team.get("teamId", "")
                if sub_id in visited:
                    raise ValueError(f"Circular reference detected: team {sub_id} already in chain")
                sub_arns = sub_team.get("agentArns", [])
                if sub_arns:
                    self._check_circular_reference(new_team_id, sub_arns, visited, depth + 1)

    def _handle_sub_team_deletion(self, deleted_team: dict) -> None:
        """하위 team 삭제 시 상위 team에서 해당 sub-agent를 제거."""
        if not self.teams_table:
            return
        deleted_arn = deleted_team.get("supervisorRuntimeArn", "")
        if not deleted_arn:
            return

        try:
            all_teams = self.teams_table.scan().get("Items", [])
            for parent in all_teams:
                parent_arns = parent.get("agentArns", [])
                if deleted_arn in parent_arns:
                    parent_id = parent.get("teamId", "")
                    parent_name = parent.get("teamName", parent_id)
                    # Gateway에서 삭제된 sub-team의 target만 제거
                    parent_gw = parent.get("gatewayId", "")
                    if parent_gw:
                        try:
                            # 삭제된 team의 supervisor 이름에서 target name 추출
                            deleted_name = deleted_team.get("teamName", "")
                            deleted_supervisor = f"team_supervisor_{deleted_team.get('teamId', '')}"
                            deleted_target_name = deleted_supervisor.replace("_", "-")
                            
                            targets_resp = self.agentcore_control.list_gateway_targets(
                                gatewayIdentifier=parent_gw, maxResults=100
                            )
                            for t in targets_resp.get("items", []):
                                t_name = t.get("name", "")
                                if t_name == deleted_target_name:
                                    self.agentcore_control.delete_gateway_target(
                                        gatewayIdentifier=parent_gw, targetId=t["targetId"]
                                    )
                                    logger.info(f"Removed target {t_name} from parent gateway {parent_gw}")
                                    break
                        except Exception as e:
                            logger.warning(f"Failed to remove target from parent gateway {parent_gw}: {e}")

                    # agentArns에서 삭제된 ARN 제거
                    new_arns = [a for a in parent_arns if a != deleted_arn]
                    self.teams_table.update_item(
                        Key={"teamId": parent_id},
                        UpdateExpression="SET agentArns = :arns",
                        ExpressionAttributeValues={":arns": new_arns},
                    )
                    logger.info(f"Removed deleted sub-team from parent team {parent_name}")
                    self._log_audit_event("SUB_TEAM_REMOVED", "system", {
                        "parentTeamId": parent_id, "deletedTeamId": deleted_team.get("teamId", ""),
                    })
        except Exception as e:
            logger.warning(f"Failed to handle sub-team deletion: {e}")

    def sync_agents_to_catalog(self) -> int:
        """AgentsTable의 ACTIVE agent 중 카탈로그에 없는 것을 자동 등록. system agent 제외."""
        if not self.catalog_table:
            return 0

        from datetime import datetime, timezone
        import uuid as _uuid

        # 카탈로그에 이미 등록된 agentCoreAgentId 목록
        cat_items = self.catalog_table.scan(
            ProjectionExpression="agentCoreAgentId",
        ).get("Items", [])
        registered_ids = {item["agentCoreAgentId"] for item in cat_items if item.get("agentCoreAgentId")}

        # AgentsTable에서 ACTIVE + non-system agent 조회
        agents = self.agents_table.scan().get("Items", [])
        count = 0
        now = datetime.now(timezone.utc).isoformat()

        for agent in agents:
            if agent.get("isSystemAgent"):
                continue
            if agent.get("deploymentStatus") != "ACTIVE":
                continue
            agent_id = agent.get("agentId", "")
            if agent_id in registered_ids:
                continue

            record = {
                "agentCardId": str(_uuid.uuid4()),
                "name": agent.get("agentName", agent_id),
                "version": "1.0.0",
                "description": agent.get("description", f"AgentCore agent: {agent.get('agentName', '')}"),
                "endpoint": {"url": agent.get("agentRuntimeArn", ""), "protocol": "MCP/1.0"},
                "skills": [],
                "dataClassification": "internal_data",
                "owner": {"team": agent.get("userId", "unknown")},
                "ownerTeam": agent.get("userId", "unknown"),
                "tags": agent.get("tags", []) or [],
                "status": "ACTIVE",
                "healthStatus": "HEALTHY",
                "deploymentType": "agentcore",
                "agentCoreAgentId": agent_id,
                "defaultInputModes": ["text"],
                "defaultOutputModes": ["text"],
                "consecutiveFailures": 0,
                "versionHistory": [{"version": "1.0.0", "timestamp": now, "action": "synced"}],
                "createdAt": now,
                "updatedAt": now,
            }
            self.catalog_table.put_item(Item=record)
            count += 1
            logger.info(f"Synced agent to catalog: {agent.get('agentName')}")

        logger.info(f"Synced {count} agents to catalog")
        return count