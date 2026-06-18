# AWS 인증 확인
import os
from typing import Dict, Optional, List, Union
from getpass import getpass
import boto3


class AWSAuthManager:
    def __init__(self):
        self.session = None
        self.credentials = {}

    def check_auth(self):
        try:
            self.session = boto3.Session()
            sts = self.session.client('sts')
            response = sts.get_caller_identity()
            print("AWS authentication check succeeded: ", response)
            return True

        except Exception as e:
            print("AWS authentication check failed: ", str(e))
            return self.request_new_credentials()

    def request_new_credentials(self):
        try:
            self.credentials = {
                'aws_access_key_id': getpass("AWS_ACCESS_KEY_ID: "),
                'aws_secret_access_key': getpass("AWS_SECRET_ACCESS_KEY: "),
                'aws_session_token': getpass("AWS_SESSION_TOKEN: ")
            }

            # 환경 변수 설정
            for key, value in self.credentials.items():
                os.environ[key.upper()] = value

            # 새 세션 생성
            self.session = boto3.Session(**self.credentials)
            sts = self.session.client('sts')
            response = sts.get_caller_identity()
            print("AWS authentication re-check succeeded: ", response)
            return True

        except Exception as e:
            print("AWS authentication re-check failed: ", str(e))
            return False

class AWSEnvironmentEnsurer:
    # 환경 변수 매핑 정의
    ENV_MAPPINGS = {
        "config_parameter_name": {
            "env_var": "CONFIG_PARAMETER_NAME",
            "prompt": "Configuration parameter name in AWS parameter store"
        },
        "workspaces_table_name": {
            "env_var": "WORKSPACES_TABLE_NAME",
            "prompt": "Workspaces table name"
        },
        "documents_table_name": {
            "env_var": "DOCUMENTS_TABLE_NAME",
            "prompt": "Documents table name"
        },
        "sessions_table_name": {
            "env_var": "SESSIONS_TABLE_NAME",
            "prompt": "Sessions table name"
        },
        "api_keys_secrets_arn": {
            "env_var": "API_KEYS_SECRETS_ARN",
            "prompt": "API keys secrets ARN"
        },
        "sagemaker_rag_models_endpoint": {
            "env_var": "SAGEMAKER_RAG_MODELS_ENDPOINT",
            "prompt": "SageMaker RAG models endpoint"
        },
        "workspace_id": {
            "env_var": "WORKSPACE_ID",
            "prompt": "Workspace ID to be used for source data retrieval"
        },
        "cohere_api_key": {
            "env_var": "COHERE_API_KEY",
            "prompt": "Cohere API key"
        },
        "aws_bedrock_region_name": {
            "env_var": "AWS_BEDROCK_REGION_NAME",
            "prompt": "AWS Bedrock region name (e.g., us-west-2)"
        },
        "anthropic_api_key": {
            "env_var": "ANTHROPIC_API_KEY",
            "prompt": "Anthropic API key"
        },
        "langsmith_api_key": {
            "env_var": "LANGSMITH_API_KEY",
            "prompt": "LangSmith API Key"
        }
    }

    def __init__(self):
        # 클래스 속성 초기화
        for attr in self.ENV_MAPPINGS.keys():
            setattr(self, attr, None)

    def set_environment_variable(self, attr_name: str, mapping: Dict, reset: bool) -> bool:
        """환경 변수 설정을 처리하는 헬퍼 메서드"""
        env_var = mapping["env_var"]

        if not reset and env_var in os.environ:
            value = os.environ[env_var]
            print(f"Using existing {attr_name}: {value}")
        else:
            # 환경 변수 초기화
            os.environ.pop(env_var, None)

            value = input(f"{mapping['prompt']}: ")
            if not value:
                print(f"{env_var} set cancelled due to empty input.")
                return False

            os.environ[env_var] = value
            print(f"{env_var} set successfully: {value}")

        setattr(self, attr_name, value)
        return True

    def ensure_aws_environment(self, reset: bool = False) -> None:
        """AWS 환경 변수 설정"""
        try:
            for attr_name, mapping in self.ENV_MAPPINGS.items():
                self.set_environment_variable(attr_name, mapping, reset)

            print("AWS environment setup completed successfully!")

        except Exception as e:
            print(f"AWS environment setting failed: {str(e)}")

    def get_current_config(self) -> Dict[str, Optional[str]]:
        """현재 설정된 환경 변수 값들을 반환"""
        return {
            attr: getattr(self, attr)
            for attr in self.ENV_MAPPINGS.keys()
        }

    def set_specific_environments(self, env_names: Union[str, List[str]], reset: bool = False) -> None:
        """
        특정 환경 변수만 설정하는 메서드

        Args:
            env_names: 설정할 환경 변수 이름 (문자열 또는 문자열 리스트)
            reset: 기존 환경 변수를 재설정할지 여부
        """
        try:
            # 단일 문자열인 경우 리스트로 변환
            if isinstance(env_names, str):
                env_names = [env_names]

            # 유효한 환경 변수 이름인지 확인
            invalid_names = [name for name in env_names if name not in self.ENV_MAPPINGS]
            if invalid_names:
                raise ValueError(f"Invalid environment names: {invalid_names}")

            # 지정된 환경 변수만 설정
            for env_name in env_names:
                mapping = self.ENV_MAPPINGS[env_name]
                if self.set_environment_variable(env_name, mapping, reset):
                    print(f"Successfully set environment variables: {env_names}")
                else:
                    print(f"Setting environment variable {env_name} was cancelled.")

        except Exception as e:
            print(f"Failed to set specific environments: {str(e)}")

    def get_specific_environment(self, env_names: Union[str, List[str]]) -> Dict[str, Optional[str]]:
        """
        특정 환경 변수의 현재 설정값만 반환

        Args:
            env_names: 조회할 환경 변수 이름 (문자열 또는 문자열 리스트)
        """
        if isinstance(env_names, str):
            env_names = [env_names]

        return {
            attr: getattr(self, attr)
            for attr in env_names
            if attr in self.ENV_MAPPINGS
        }

class WorkspaceIdEnsurer:
    def __init__(self):
        self.workspace_id = None

    def ensure_workspace_id(self, reset=False):
        try:
            if not reset and "WORKSPACE_ID" in os.environ and os.environ["WORKSPACE_ID"].strip():
                print(f"Using existing workspace ID: {os.environ['WORKSPACE_ID']}")
                self.workspace_id = os.environ['WORKSPACE_ID']
                return self.workspace_id
            else:
                self.workspace_id = input("Workspace ID: ")
                os.environ['WORKSPACE_ID'] = self.workspace_id
                print("Workspace ID set successfully: ", self.workspace_id)
                return self.workspace_id
        except Exception as e:
            print("Workspace ID setting failed: ", str(e))
            raise e

class CognitoAuthManager:
    def __init__(self):
        self.username = None
        self.password = None

    def ensure_cognito_auth(self, reset=False):
        try:
            if not reset and "COGNITO_USERNAME" in os.environ and "COGNITO_PASSWORD" in os.environ:
                print(f"Using existing Cognito username: {os.environ['COGNITO_USERNAME']}")
                self.username = os.environ['COGNITO_USERNAME']
                self.password = os.environ['COGNITO_PASSWORD']
                return self.username, self.password
            else:
                self.username = input("사용자를 ID 입력하세요 (예: user1@example.com): ")
                self.password = getpass("사용자 비밀번호를 입력하세요 (예: mypassword): ")
                os.environ['COGNITO_USERNAME'] = self.username
                os.environ['COGNITO_PASSWORD'] = self.password
                print("Cognito credentials set successfully for user: ", self.username)
                return self.username, self.password
        except Exception as e:
            print("Cognito authentication setting failed: ", str(e))
            raise e

# 사용
# if __name__ == "__main__":
#     auth_manager = AWSAuthManager()
#     auth_manager.check_auth()
