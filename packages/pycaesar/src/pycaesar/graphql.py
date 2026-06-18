import json
import logging
from typing import Any, Optional

import requests

from pycaesar.exceptions import GraphQLError

logger = logging.getLogger(__name__)


class GraphQLClient:
    """HTTP client for AWS AppSync GraphQL API."""

    def __init__(self, endpoint: str, auth_provider):
        """
        Args:
            endpoint: AppSync GraphQL HTTP endpoint URL
            auth_provider: Object with `id_token` property (e.g., CognitoAuth)
        """
        self.endpoint = endpoint
        self._auth = auth_provider

    def execute(
        self,
        query: str,
        variables: Optional[dict] = None,
        operation_name: Optional[str] = None,
    ) -> dict:
        """Execute a GraphQL query/mutation and return the data.

        Args:
            query: GraphQL query or mutation string
            variables: Variables to pass to the query
            operation_name: Optional operation name

        Returns:
            The 'data' portion of the GraphQL response

        Raises:
            GraphQLError: If the response contains errors
        """
        payload: dict[str, Any] = {"query": query}
        if variables:
            payload["variables"] = variables
        if operation_name:
            payload["operationName"] = operation_name

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._auth.id_token}",
        }

        logger.debug("GraphQL request to %s: %s", self.endpoint, payload)
        response = requests.post(
            self.endpoint,
            headers=headers,
            data=json.dumps(payload),
            timeout=30,
        )
        response.raise_for_status()

        result = response.json()
        if "errors" in result:
            raise GraphQLError(result["errors"])

        return result.get("data", {})

    @property
    def api_host(self) -> str:
        """Extract the API host from the endpoint URL (for WebSocket connections)."""
        return self.endpoint.replace("https://", "").replace("/graphql", "")

    @property
    def realtime_endpoint(self) -> str:
        """Derive the AppSync realtime WebSocket endpoint from the HTTP endpoint."""
        return self.endpoint.replace(
            "https://", "wss://"
        ).replace(
            "appsync-api", "appsync-realtime-api"
        )
