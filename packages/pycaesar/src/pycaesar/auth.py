import time
import logging
from typing import Optional

import boto3

from pycaesar.exceptions import AuthenticationError

logger = logging.getLogger(__name__)


class CognitoAuth:
    """Handles Cognito authentication and token management for AppSync API."""

    def __init__(
        self,
        username: str,
        password: str,
        user_pool_id: str,
        client_id: str,
        region: str = "ap-northeast-2",
        aws_profile: Optional[str] = None,
    ):
        self.username = username
        self.password = password
        self.user_pool_id = user_pool_id
        self.client_id = client_id
        self.region = region

        session = boto3.Session(profile_name=aws_profile, region_name=region)
        self._cognito_client = session.client("cognito-idp")

        self._id_token: Optional[str] = None
        self._access_token: Optional[str] = None
        self._refresh_token: Optional[str] = None
        self._token_expiry: float = 0

    @property
    def id_token(self) -> str:
        if self._id_token is None or time.time() >= self._token_expiry:
            self._authenticate()
        return self._id_token

    def _authenticate(self) -> None:
        try:
            if self._refresh_token:
                self._refresh()
                return
        except Exception:
            logger.debug("Refresh token failed, falling back to full auth")

        try:
            response = self._cognito_client.initiate_auth(
                AuthFlow="USER_PASSWORD_AUTH",
                ClientId=self.client_id,
                AuthParameters={
                    "USERNAME": self.username,
                    "PASSWORD": self.password,
                },
            )
        except self._cognito_client.exceptions.NotAuthorizedException as e:
            raise AuthenticationError(f"Invalid credentials: {e}")
        except Exception as e:
            raise AuthenticationError(f"Authentication failed: {e}")

        auth_result = response.get("AuthenticationResult")
        if not auth_result:
            raise AuthenticationError(
                f"Unexpected auth response (challenge?): {response.get('ChallengeName')}"
            )

        self._id_token = auth_result["IdToken"]
        self._access_token = auth_result.get("AccessToken")
        self._refresh_token = auth_result.get("RefreshToken")
        # Cognito tokens expire in 1 hour; refresh 5 minutes early
        self._token_expiry = time.time() + auth_result.get("ExpiresIn", 3600) - 300
        logger.info("Successfully authenticated with Cognito")

    def _refresh(self) -> None:
        response = self._cognito_client.initiate_auth(
            AuthFlow="REFRESH_TOKEN_AUTH",
            ClientId=self.client_id,
            AuthParameters={"REFRESH_TOKEN": self._refresh_token},
        )
        auth_result = response["AuthenticationResult"]
        self._id_token = auth_result["IdToken"]
        self._access_token = auth_result.get("AccessToken")
        self._token_expiry = time.time() + auth_result.get("ExpiresIn", 3600) - 300
        logger.info("Token refreshed successfully")


def resolve_stack_config(
    stack_name: str = "AxOnMasteryStack",
    region: str = "ap-northeast-2",
    aws_profile: Optional[str] = None,
    prefix: str = "",
) -> dict:
    """Resolve AppSync endpoint, Cognito User Pool ID, and Client ID from CloudFormation stack outputs."""
    session = boto3.Session(profile_name=aws_profile, region_name=region)
    cf_client = session.client("cloudformation")
    full_stack_name = f"{prefix}{stack_name}"

    try:
        response = cf_client.describe_stacks(StackName=full_stack_name)
    except Exception as e:
        raise AuthenticationError(
            f"Failed to describe stack '{full_stack_name}' in region '{region}': {e}"
        )

    outputs = {
        o["OutputKey"]: o["OutputValue"]
        for o in response["Stacks"][0].get("Outputs", [])
    }

    graphql_api_id = outputs.get("ChatbotApiGraphqlApiId")
    user_pool_id = outputs.get("AuthenticationUserPoolId")

    if not graphql_api_id or not user_pool_id:
        raise AuthenticationError(
            f"Required outputs not found in stack '{full_stack_name}'. "
            f"Found keys: {list(outputs.keys())}"
        )

    # Get GraphQL endpoint
    appsync_client = session.client("appsync")
    api_response = appsync_client.get_graphql_api(apiId=graphql_api_id)
    graphql_endpoint = api_response["graphqlApi"]["uris"]["GRAPHQL"]

    # Get Cognito app client ID
    cognito_client = session.client("cognito-idp")
    pool_clients = cognito_client.list_user_pool_clients(
        UserPoolId=user_pool_id, MaxResults=1
    )
    client_id = pool_clients["UserPoolClients"][0]["ClientId"]

    return {
        "graphql_endpoint": graphql_endpoint,
        "user_pool_id": user_pool_id,
        "client_id": client_id,
        "graphql_api_id": graphql_api_id,
    }
