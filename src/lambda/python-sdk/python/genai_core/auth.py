from functools import wraps


def get_user_id(router):
    user_id = router.current_event.get("identity", {}).get("sub")

    return user_id


def get_user_email(router):
    """Cognito AdminGetUser API로 사용자 이메일을 조회한다.
    AppSync는 Access Token을 사용하므로 claims에 email이 없다.
    identity의 sub(userId)와 issuer(User Pool ID)를 이용하여 Cognito API로 조회.
    """
    import boto3
    import os

    identity = router.current_event.get("identity", {})

    # claims에서 email 시도 (혹시 ID Token인 경우)
    claims = identity.get("claims", {}) or {}
    email = claims.get("email", "")
    if email:
        return email

    # Access Token: Cognito AdminGetUser로 조회
    sub = identity.get("sub", "")
    if not sub:
        return ""

    try:
        # issuer에서 user pool id 추출
        # issuer 형식: https://cognito-idp.{region}.amazonaws.com/{poolId}
        issuer = identity.get("issuer", "") or claims.get("iss", "")
        user_pool_id = issuer.split("/")[-1] if issuer else os.environ.get("USER_POOL_ID", "")
        username = identity.get("username", sub)

        if not user_pool_id:
            return ""

        region = user_pool_id.split("_")[0] if "_" in user_pool_id else os.environ.get("AWS_REGION", "ap-northeast-2")
        cognito = boto3.client("cognito-idp", region_name=region)
        resp = cognito.admin_get_user(
            UserPoolId=user_pool_id,
            Username=username,
        )
        for attr in resp.get("UserAttributes", []):
            if attr["Name"] == "email":
                return attr["Value"]
    except Exception:
        pass

    return ""


def list_cognito_users(router):
    """Cognito User Pool의 전체 user 목록을 조회한다 (admin only).
    userId, email, status, groups를 반환."""
    import boto3
    import os

    identity = router.current_event.get("identity", {})
    issuer = identity.get("issuer", "") or identity.get("claims", {}).get("iss", "")
    user_pool_id = issuer.split("/")[-1] if issuer else os.environ.get("USER_POOL_ID", "")
    if not user_pool_id:
        return []

    region = user_pool_id.split("_")[0] if "_" in user_pool_id else os.environ.get("AWS_REGION", "ap-northeast-2")
    cognito = boto3.client("cognito-idp", region_name=region)

    users = []
    params = {"UserPoolId": user_pool_id, "Limit": 60}
    while True:
        resp = cognito.list_users(**params)
        for u in resp.get("Users", []):
            attrs = {a["Name"]: a["Value"] for a in u.get("Attributes", [])}
            user_id = attrs.get("sub", "")
            email = attrs.get("email", u.get("Username", ""))
            # Get user groups
            groups = []
            try:
                g_resp = cognito.admin_list_groups_for_user(
                    UserPoolId=user_pool_id, Username=u["Username"], Limit=10
                )
                groups = [g["GroupName"] for g in g_resp.get("Groups", [])]
            except Exception:
                pass
            users.append({
                "userId": user_id,
                "email": email,
                "status": u.get("UserStatus", ""),
                "groups": groups,
            })
        token = resp.get("PaginationToken")
        if not token:
            break
        params["PaginationToken"] = token

    return users


def get_user_roles(router):
    user_groups = (
        router.current_event.get("identity", {}).get("claims").get("cognito:groups")
    )

    return user_groups


class UserPermissions:
    """Responsible for validating the user's permissions for API calls
    Args:
        router (aws_lambda_powertools.event_handler.api_gateway.Router): The lambda powertools router defined for the API endpoints
    Valid Roles:
        - `ADMIN_ROLE` = `admin`
        - `WORKSPACES_MANAGER_ROLE` = `workspace_manager`
        - `CHATBOT_USER_ROLE` = `chatbot_user`
    """  # noqa: E501

    ADMIN_ROLE = "admin"
    WORKSPACES_MANAGER_ROLE = "workspace_manager"
    DEVELOPER_ROLE = "developer"
    CHATBOT_USER_ROLE = "user"

    VALID_ROLES = [
        ADMIN_ROLE,
        WORKSPACES_MANAGER_ROLE,
        DEVELOPER_ROLE,
        CHATBOT_USER_ROLE,
    ]

    def __init__(self, router):
        self.router = router

    def __get_user_role(self):
        user_groups = get_user_roles(self.router)
        if user_groups is not None and len(user_groups) > 0:
            if self.ADMIN_ROLE in user_groups:
                return self.ADMIN_ROLE
            elif self.WORKSPACES_MANAGER_ROLE in user_groups:
                return self.WORKSPACES_MANAGER_ROLE
            elif self.DEVELOPER_ROLE in user_groups:
                return self.DEVELOPER_ROLE
            elif self.CHATBOT_USER_ROLE in user_groups:
                return self.CHATBOT_USER_ROLE
            else:
                return None

    def approved_roles(self, roles: []):
        """Validates the user calling the endpoint
        has a user role set that is approved for the endpoint
        Args:
            roles (list): list of roles that are approved for the endpoint
        Valid Roles:
            - `ADMIN_ROLE` = `chatbot_admin`
            - `WORKSPACES_MANAGER_ROLE` = `chatbot_workspace_manager`
            - `CHATBOT_USER_ROLE` = `chatbot_user`
        Returns:
            function: If the user is approved, the function being called will be returned for execution
            dict: If the user is not approved, a response of `{"ok": False, "error": "Unauthorized"}` will be returned
            as the response.
        Examples:
        ```
            from aws_lambda_powertools.event_handler.api_gateway import Router
            from genai_core.auth import UserPermissions
            router = Router()
            permissions = UserPermissions(router)
            @router.get("/sample/endpoint")
            @permissions.approved_roles(
                [
                    permissions.ADMIN_ROLE,
                    permissions.WORKSPACES_MANAGER_ROLE
                ]
            )
            def sample_endpoint():
                pass
        ```"""  # noqa: E501

        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kargs):
                user_role = self.__get_user_role()
                if user_role in roles:
                    return func(*args, **kargs)
                else:
                    return {"error": "Unauthorized"}

            return wrapper

        return decorator

    def admin_only(self, func):
        """Validates the user calling the endpoint is an admin
        and returns the function being called for execution
        Returns:
            function: If the user is an admin, the function being called will be returned for execution
            dict: If the user is not an admin, a response of `{"ok": False, "error": "Unauthorized"}` will be returned
            as the response."""  # noqa: E501
        return self.approved_roles([self.ADMIN_ROLE])(func)
