"""
OpenDART Agent Lambda Function for Amazon Bedrock Agent
This function handles Action Group requests from Bedrock Agent.

원본 코드: /home/ubuntu/ax-on-mastery/src/lambda/model-interfaces/langchain/functions/request-handler/adapters/opendart_agent/opendart_agent.py
마이그레이션 날짜: 2026-01-12

주요 변경사항:
1. LangChain/genai_core 의존성 제거 → boto3만 사용
2. BedrockChatAdapter 상속 제거 → 순수 Lambda 함수
3. LangGraph 워크플로우 제거 → Bedrock Agent가 오케스트레이션
4. Bedrock Agent Action Group 응답 형식으로 변환
"""

import os
import json
import logging
import boto3
import requests
from typing import Dict, Any, List

# 로깅 설정
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# AWS 클라이언트 초기화
dynamodb = boto3.resource('dynamodb')
secrets_manager = boto3.client('secretsmanager')

# 환경 변수
CORPORATION_TABLE_NAME = os.environ.get('CORPORATION_TABLE_NAME', 'corporation')
OPENDART_API_KEY_SECRET_NAME = os.environ.get('OPENDART_API_KEY_SECRET_NAME', 'OPENDART_API_KEY')

# OpenDART API Key 캐싱
_opendart_api_key_cache = None


def get_opendart_api_key() -> str:
    """
    AWS Secrets Manager에서 OpenDART API Key를 가져옵니다.
    성능을 위해 첫 호출 후 캐싱합니다.
    """
    global _opendart_api_key_cache

    if _opendart_api_key_cache:
        return _opendart_api_key_cache

    try:
        response = secrets_manager.get_secret_value(SecretId=OPENDART_API_KEY_SECRET_NAME)

        if 'SecretString' in response:
            secret = response['SecretString']
            # JSON 형식인 경우 파싱
            try:
                secret_dict = json.loads(secret)
                api_key = secret_dict.get('OPENDART_API_KEY', secret)
            except json.JSONDecodeError:
                # 단순 문자열인 경우
                api_key = secret

            _opendart_api_key_cache = api_key
            logger.info("OpenDART API Key retrieved from Secrets Manager")
            return api_key
        else:
            raise ValueError("SecretString not found in Secrets Manager response")

    except Exception as e:
        logger.error(f"Error retrieving OpenDART API Key: {str(e)}")
        raise


def get_corp_code(corp_name: str) -> Dict[str, Any]:
    """
    DynamoDB에서 회사 이름으로 기업 코드를 조회합니다.

    Args:
        corp_name: 조회할 회사 이름 (예: "우리은행")

    Returns:
        {
            "corp_code": "00123456",
            "corp_name": "우리은행",
            "stock_code": "012345" (optional)
        }
    """
    logger.info(f"Retrieving corp_code for company: {corp_name}")

    try:
        table = dynamodb.Table(CORPORATION_TABLE_NAME)

        # GSI를 사용하여 회사명으로 조회
        response = table.query(
            IndexName='byCorpName',
            KeyConditionExpression='corp_name = :corp_name',
            ExpressionAttributeValues={
                ':corp_name': corp_name
            }
        )

        if not response['Items']:
            logger.warning(f"Company not found: {corp_name}")
            return {
                "success": False,
                "error": f"기업 정보를 찾을 수 없습니다: {corp_name}",
                "corp_code": None
            }

        item = response['Items'][0]
        result = {
            "success": True,
            "corp_code": item['corp_code'],
            "corp_name": item['corp_name']
        }

        # stock_code가 있는 경우 포함
        if 'stock_code' in item:
            result['stock_code'] = item['stock_code']

        logger.info(f"Found corp_code: {result['corp_code']} for {corp_name}")
        return result

    except Exception as e:
        logger.error(f"Error querying DynamoDB: {str(e)}", exc_info=True)
        return {
            "success": False,
            "error": f"데이터베이스 조회 중 오류 발생: {str(e)}",
            "corp_code": None
        }


def get_financial_data(corp_code: str, bsns_year: str) -> Dict[str, Any]:
    """
    OpenDART API를 호출하여 재무 정보를 조회합니다.

    Args:
        corp_code: 기업 코드 (8자리)
        bsns_year: 회계 연도 (예: "2024")

    Returns:
        OpenDART API 응답 (재무제표 데이터)
    """
    logger.info(f"Retrieving financial data for corp_code: {corp_code}, year: {bsns_year}")

    try:
        api_key = get_opendart_api_key()

        url = "https://opendart.fss.or.kr/api/fnlttSinglAcnt.json"
        params = {
            "crtfc_key": api_key,
            "corp_code": corp_code,
            "bsns_year": bsns_year,
            "reprt_code": "11011"  # 사업보고서
        }

        logger.info(f"Calling OpenDART API: {url}")
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()

        data = response.json()

        # OpenDART API 응답 상태 확인
        if data.get('status') != '000':
            error_msg = data.get('message', 'Unknown error from OpenDART API')
            logger.error(f"OpenDART API error: {error_msg}")
            return {
                "success": False,
                "error": f"OpenDART API 오류: {error_msg}",
                "data": None
            }

        logger.info(f"Successfully retrieved financial data, item count: {len(data.get('list', []))}")
        return {
            "success": True,
            "data": data,
            "corp_code": corp_code,
            "bsns_year": bsns_year
        }

    except requests.exceptions.Timeout:
        logger.error("OpenDART API request timeout")
        return {
            "success": False,
            "error": "OpenDART API 요청 시간 초과",
            "data": None
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"OpenDART API request error: {str(e)}", exc_info=True)
        return {
            "success": False,
            "error": f"OpenDART API 호출 중 오류 발생: {str(e)}",
            "data": None
        }
    except Exception as e:
        logger.error(f"Unexpected error in get_financial_data: {str(e)}", exc_info=True)
        return {
            "success": False,
            "error": f"재무 데이터 조회 중 예상치 못한 오류 발생: {str(e)}",
            "data": None
        }


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Bedrock Agent Action Group Lambda Handler

    Event 구조:
    {
        "messageVersion": "1.0",
        "agent": {...},
        "sessionId": "session-id",
        "sessionAttributes": {...},
        "promptSessionAttributes": {...},
        "inputText": "user query",
        "apiPath": "/get_corp_code" or "/get_financial_data",
        "parameters": [
            {"name": "corp_name", "value": "우리은행", "type": "string"}
        ]
    }

    Returns:
        Bedrock Agent Action Group Response Format
    """
    logger.info(f"Received event: {json.dumps(event, ensure_ascii=False)}")

    try:
        # API Path 추출
        api_path = event.get('apiPath', '')
        parameters = event.get('parameters', [])

        # 파라미터를 딕셔너리로 변환
        params_dict = {param['name']: param['value'] for param in parameters}

        logger.info(f"API Path: {api_path}, Parameters: {params_dict}")

        # Action에 따라 처리
        if api_path == '/get_corp_code':
            corp_name = params_dict.get('corp_name')

            if not corp_name:
                return create_error_response("corp_name 파라미터가 필요합니다")

            result = get_corp_code(corp_name)
            return create_success_response(result)

        elif api_path == '/get_financial_data':
            corp_code = params_dict.get('corp_code')
            bsns_year = params_dict.get('bsns_year')

            if not corp_code or not bsns_year:
                return create_error_response("corp_code와 bsns_year 파라미터가 필요합니다")

            result = get_financial_data(corp_code, bsns_year)
            return create_success_response(result)

        else:
            logger.error(f"Unknown API path: {api_path}")
            return create_error_response(f"지원하지 않는 API 경로: {api_path}")

    except Exception as e:
        logger.error(f"Error in lambda_handler: {str(e)}", exc_info=True)
        return create_error_response(f"Lambda 함수 실행 중 오류 발생: {str(e)}")


def create_success_response(data: Any) -> Dict[str, Any]:
    """
    Bedrock Agent Action Group 성공 응답 생성
    """
    return {
        "messageVersion": "1.0",
        "response": {
            "actionGroup": "OpenDARTActions",
            "apiPath": "",  # Bedrock Agent가 자동으로 채움
            "httpMethod": "POST",
            "httpStatusCode": 200,
            "responseBody": {
                "application/json": {
                    "body": json.dumps(data, ensure_ascii=False)
                }
            }
        }
    }


def create_error_response(error_message: str) -> Dict[str, Any]:
    """
    Bedrock Agent Action Group 에러 응답 생성
    """
    return {
        "messageVersion": "1.0",
        "response": {
            "actionGroup": "OpenDARTActions",
            "apiPath": "",
            "httpMethod": "POST",
            "httpStatusCode": 400,
            "responseBody": {
                "application/json": {
                    "body": json.dumps({
                        "success": False,
                        "error": error_message
                    }, ensure_ascii=False)
                }
            }
        }
    }


# 로컬 테스트용
if __name__ == "__main__":
    # 테스트 이벤트 1: get_corp_code
    test_event_1 = {
        "messageVersion": "1.0",
        "apiPath": "/get_corp_code",
        "parameters": [
            {"name": "corp_name", "value": "우리은행", "type": "string"}
        ]
    }

    # 테스트 이벤트 2: get_financial_data
    test_event_2 = {
        "messageVersion": "1.0",
        "apiPath": "/get_financial_data",
        "parameters": [
            {"name": "corp_code", "value": "00123456", "type": "string"},
            {"name": "bsns_year", "value": "2024", "type": "string"}
        ]
    }

    print("Test 1: get_corp_code")
    print(json.dumps(lambda_handler(test_event_1, None), indent=2, ensure_ascii=False))

    print("\nTest 2: get_financial_data")
    print(json.dumps(lambda_handler(test_event_2, None), indent=2, ensure_ascii=False))
