from datetime import datetime

import boto3
import requests
from requests_aws4auth import AWS4Auth

import curlify  # pip install curlify

def print_curl_examples(auth_header, endpoint):
    # 클러스터 상태 확인
    print("# 클러스터 상태 확인")
    print(f"curl -X GET \\")
    print(f"-H 'Authorization: {auth_header}' \\")
    print(f"-H 'Content-Type: application/json' \\")
    print(f"{endpoint}/_cluster/health")
    print()

    # 검색 예시
    print("# 검색 예시")
    print(f"curl -X GET \\")
    print(f"-H 'Authorization: {auth_header}' \\")
    print(f"-H 'Content-Type: application/json' \\")
    print(f"{endpoint}/_search \\")
    print("-d '{")
    print('  "query": {')
    print('    "match_all": {}')
    print('  }')
    print("}'")
    print()

    # 특정 인덱스 검색
    print("# 특정 인덱스 검색")
    print(f"curl -X GET \\")
    print(f"-H 'Authorization: {auth_header}' \\")
    print(f"-H 'Content-Type: application/json' \\")
    print(f"{endpoint}/your-index/_search \\")
    print("-d '{")
    print('  "query": {')
    print('    "match": {')
    print('      "field": "value"')
    print('    }')
    print('  }')
    print("}'")

def main():
    # AWS 자격 증명 생성
    session = boto3.Session()
    credentials = session.get_credentials()

    # AWS4Auth 객체 생성
    awsauth = AWS4Auth(
        credentials.access_key,
        credentials.secret_key,
        'ap-northeast-2',
        'aoss',
        session_token=credentials.token
    )

    # 인증 헤더 출력
    print(f"Authorization: {awsauth}")

    # 테스트 요청을 보내서 Authorization 헤더 얻기
    endpoint = 'https://jxwd5dp6d9ftsa9mac9b.ap-northeast-2.aoss.amazonaws.com'  # 여러분의 OpenSearch 엔드포인트
    headers = {'Content-Type': 'application/json'}
    data = {
        "query": {
            "match_all": {}
        }
    }

    # # test_response = requests.get(f"{endpoint}/_cluster/health", auth=awsauth)
    # test_response = requests.get(f"{endpoint}", auth=awsauth)

    # POST 요청으로 변경
    test_response = requests.post(
        f"{endpoint}/_search",
        auth=awsauth,
        headers=headers,
        json=data
    )

    # 실제 요청을 CURL 명령어로 변환
    curl_command = curlify.to_curl(test_response.request)
    print(curl_command + " --output -")

    # Authorization 헤더 가져오기
    auth_header = test_response.request.headers['Authorization']


    # CURL 명령어 생성
    timestamp = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    date = datetime.utcnow().strftime('%Y%m%d')

    # print("=== CURL 명령어 ===")
    # print(f"curl -X POST \\")
    # print(f"-H 'Authorization: {test_response.request.headers['Authorization']}' \\")
    # print(f"-H 'Content-Type: application/json' \\")
    # if 'X-Amz-Security-Token' in test_response.request.headers:
    #     print(f"-H 'X-Amz-Security-Token: {test_response.request.headers['X-Amz-Security-Token']}' \\")
    # print(f"{endpoint}/_search \\")
    # print("-d '{")
    # print('  "query": {')
    # print('    "match_all": {}')
    # print('  }')
    # print("}'")

    print("=== CURL 명령어 ===")
    print(f"curl -X POST \\")
    print(f"-H 'Authorization: {test_response.request.headers['Authorization']}' \\")
    print(f"-H 'Content-Type: application/json' \\")
    print(f"-H 'x-amz-date: {timestamp}' \\")
    # print(f"-H 'x-amz-security-token: {credentials.token}' \\")
    # print(f"-H 'x-amz-content-sha256: UNSIGNED-PAYLOAD' \\")
    print(f"{endpoint}/_search \\")
    print("-d '{")
    print('  "query": {')
    print('    "match_all": {}')
    print('  }')
    print("}'")
    print("=== CURL 명령어 끝 ===\n\n")


    # Authorization 헤더 출력
    print("=== CURL 사용법 시작 ===")
    print(f"curl -X GET \\")
    print(f"-H 'Authorization: {auth_header}' \\")
    print(f"-H 'Content-Type: application/json' \\")
    print(f"{endpoint}/_cluster/health")
    print("=== CURL 사용법 끝 ===")

    # 사용 예시
    print("\n\n=== CURL 예시 출력 ===")
    print_curl_examples(auth_header, endpoint)
    print("=== CURL 예시 출력 끝 ===")

if __name__ == "__main__":
    main()
