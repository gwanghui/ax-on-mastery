import sys
import os

here = os.path.dirname(__file__)
sys.path.append(here + "/../lib/chatbot-api/functions/api-handler")
sys.path.append(here + "/../lib/model-interfaces/langchain/functions/request-handler")
sys.path.append(here + "/../lib/shared/layers/python-sdk/python")
sys.path.append(here + "/../src/lambda/guardrails/functions")
sys.path.append(here + "/../src/lambda/python-sdk/python")

os.environ["AWS_REGION"] = "ap-northeast-2"
os.environ["AWS_DEFAULT_REGION"] = "ap-northeast-2"
os.environ["DOCUMENTS_TABLE_NAME"] = "DocumentTableName"
os.environ["SESSIONS_TABLE_NAME"] = "SessionsTableName"
os.environ["SESSIONS_BY_USER_ID_INDEX_NAME"] = "index"
os.environ["PROCESSING_BUCKET_NAME"] = "processing-bucket-axom"
os.environ["WEBSITE_BUCKET_NAME"] = "test-website-bucket"
os.environ["CLOUDFRONT_DISTRIBUTION_ID"] = "TEST123456789"
