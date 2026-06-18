from enum import Enum
from pydantic import Field


MAX_STR_INPUT_LENGTH = 1000000
# SAFE_STR_REGEX = r"^[A-Za-z0-9-_. ]*$"
# (2025-02-12) KSH: Support Unicode characters in the input text.
# SAFE_STR_REGEX = r"^[\w\-. ]*$"
# SAFE_STR_REGEX = r"^[가-힣A-Za-z0-9-_.:/]*$"
SAFE_STR_REGEX = r"^[\w\u0020-\u9fff-_.:/]*$"
# SAFE_PROMPT_STR_REGEX = r"^[A-Za-z0-9-_., !?]*$"  # Allow for punctuation
# (2025-02-12) KSH: Support Unicode characters in the input text.
# SAFE_PROMPT_STR_REGEX = r"^[\w\u0020-\u9fff-_., !?]*$"  # Allow for punctuation
# (2025-06-17) KSH: Allow complete whitespace in the prompt string - Space, tab, newline, carriage return, form feed, vertical tab.
# (CAUTION: This may allow empty strings, which may not be desired in some cases.)
SAFE_PROMPT_STR_REGEX = r"^[\w\u0020-\u9fff-_., !?\s]*$"
SAFE_HTTP_STR_REGEX = r"^[A-Za-z0-9-_.:/]*$"
# Add colon to the model name regex to support the model name with colon, e.g. amazon-titan-embed:v2
SAFE_STR_MODEL_NAME_REGEX = r"^[A-Za-z0-9-_.: /]*$"
# Enhanced regex to support AWS Bedrock Inference Profiles
# Supports both formats:
# - Regular model: provider.model:version (e.g., cohere.embed-multilingual-v3)
# - Inference profile: region.provider.model:version (e.g., us.cohere.embed-v4:0, global.cohere.embed-v4:0)
SAFE_STR_MODEL_NAME_WITH_INFERENCE_PROFILE_REGEX = r"^[A-Za-z0-9][A-Za-z0-9-_.: /]*$"
ID_FIELD_VALIDATION = Field(min_length=1, max_length=100, pattern=SAFE_STR_REGEX)
ID_FIELD_VALIDATION_OPTIONAL = Field(
    min_length=1, max_length=100, pattern=SAFE_STR_REGEX, default=None
)
SAFE_SHORT_STR_VALIDATION = Field(min_length=1, max_length=100, pattern=SAFE_STR_REGEX)

class UserRole(Enum):
    ADMIN = "admin"
    WORKSPACE_MANAGER = "workspace_manager"

SAFE_SHORT_STR_VALIDATION_OPTIONAL = Field(
    min_length=1, max_length=100, pattern=SAFE_STR_REGEX, default=None
)
SAFE_FILE_NAME_REGEX = r"^[A-Za-z0-9-_./\\ ]*$"
