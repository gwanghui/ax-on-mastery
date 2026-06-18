import os
from aws_lambda_powertools.utilities import parameters

X_ORIGIN_VERIFY_SECRET_ARN = os.environ.get("X_ORIGIN_VERIFY_SECRET_ARN")
API_KEYS_SECRETS_ARN = os.environ.get("API_KEYS_SECRETS_ARN")
CONFIG_PARAMETER_NAME = os.environ.get("CONFIG_PARAMETER_NAME")
MODELS_PARAMETER_NAME = os.environ.get("MODELS_PARAMETER_NAME")


def get_external_api_key(name: str):
    # (2025-03-13) KSH: Re-read the name of the parameter from the environment variable.
    api_keys_secrets_arn = API_KEYS_SECRETS_ARN
    if api_keys_secrets_arn is None:
        api_keys_secrets_arn = os.environ.get("API_KEYS_SECRETS_ARN")
    # (2025-05-11) KSH: 간헐적으로 예기치 않은 ":" => "\x3a"로 파싱되는 문제 해결 ("\x3a"는 콜론(:)의 16진수 ASCII 표현형)
    api_keys_secrets_arn = bytes(api_keys_secrets_arn, 'utf-8').decode('unicode_escape')
    api_keys = parameters.get_secret(api_keys_secrets_arn, transform="json", max_age=60)

    key_value = api_keys.get(name)
    return key_value


def get_origin_verify_header_value():
    # (2025-03-13) KSH: Re-read the name of the parameter from the environment variable.
    x_origin_verify_secret_arn = X_ORIGIN_VERIFY_SECRET_ARN
    if x_origin_verify_secret_arn is None:
        x_origin_verify_secret_arn = os.environ.get("X_ORIGIN_VERIFY_SECRET_ARN")
    origin_verify_header_value = parameters.get_secret(
        x_origin_verify_secret_arn, transform="json", max_age=60
    )["headerValue"]

    return origin_verify_header_value


def get_config():
    # (2025-03-13) KSH: Re-read the name of the parameter from the environment variable.
    config_parameter_name = CONFIG_PARAMETER_NAME
    if config_parameter_name is None:
        config_parameter_name = os.environ.get("CONFIG_PARAMETER_NAME")
    config = parameters.get_parameter(
        config_parameter_name, transform="json", max_age=60 * 5
    )

    return config


def get_sagemaker_models():
    # (2025-03-13) KSH: Re-read the name of the parameter from the environment variable.
    models_parameter_name = MODELS_PARAMETER_NAME
    if models_parameter_name is None:
        models_parameter_name = os.environ.get("MODELS_PARAMETER_NAME")
    return parameters.get_parameter(models_parameter_name, transform="json", max_age=30)
