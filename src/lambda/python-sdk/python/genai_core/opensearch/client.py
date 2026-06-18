import os
import boto3
import urllib.parse
from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth

# (2025-05-14) KSH: VS Code 최신 버전에 이해하기 힘든 오류가 있음
# See: https://github.com/microsoft/vscode-python/issues/25048
# 하지만 이를 계기로 ASCII 인코딩된 Unicode Escape 문자를 디코딩함.
OPEN_SEARCH_COLLECTION_ENDPOINT = bytes(os.environ.get("OPEN_SEARCH_COLLECTION_ENDPOINT"), 'utf-8').decode('unicode_escape') if os.environ.get("OPEN_SEARCH_COLLECTION_ENDPOINT") else None

port = 443
timeout = 300


def get_open_search_client():
    print("Using OpenSearch Endpoint: ", OPEN_SEARCH_COLLECTION_ENDPOINT)

    service = "aoss"
    session = boto3.Session()
    credentials = session.get_credentials()
    host = urllib.parse.urlparse(OPEN_SEARCH_COLLECTION_ENDPOINT).hostname

    awsauth = AWS4Auth(
        credentials.access_key,
        credentials.secret_key,
        session.region_name,
        service,
        session_token=credentials.token,
    )

    opensearch = OpenSearch(
        hosts=[{"host": host, "port": port}],
        http_auth=awsauth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        timeout=timeout,
        # (2025-09-21) KSH: (Experimental) 연결 풀 크기 증가
        pool_maxsize=10
    )

    return opensearch
