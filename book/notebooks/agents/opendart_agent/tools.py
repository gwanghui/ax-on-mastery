"""
OpenDART 에이전트를 위한 도구 함수들
- DynamoDB 기업 코드 조회
- OpenDART API 호출
- Secrets Manager에서 API 키 조회
- 권한 검증
"""
import os
import logging
import boto3
import requests
from typing import Dict, List, Optional

# 로깅 설정
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def get_opendart_api_key() -> str:
    """
    AWS Secrets Manager에서 OpenDART API 키를 조회합니다.
    환경 변수에 이미 설정되어 있으면 그것을 사용합니다.

    Returns:
        str: OpenDART API 키

    Raises:
        ValueError: API 키를 찾을 수 없는 경우
    """
    # 환경 변수에 이미 있으면 사용
    if "OPENDART_API_KEY" in os.environ:
        return os.environ["OPENDART_API_KEY"]

    # Secrets Manager에서 조회
    # Use full ARN to avoid ambiguity
    # OPENDART_API_KEY_SECRET → API_KEYS_SECRETS_ARN (루트 .env) 순으로 fallback
    secret_name = os.environ.get(
        "OPENDART_API_KEY_SECRET",
        os.environ.get("API_KEYS_SECRETS_ARN", "")
    )
    if not secret_name:
        raise ValueError("OPENDART_API_KEY_SECRET 또는 API_KEYS_SECRETS_ARN 환경변수가 설정되지 않았습니다.")
    region_name = "ap-northeast-2"

    try:
        session = boto3.session.Session()
        client = session.client(
            service_name='secretsmanager',
            region_name=region_name
        )

        get_secret_value_response = client.get_secret_value(SecretId=secret_name)

        # JSON 형식이면 파싱, 아니면 그대로 사용
        import json
        try:
            secret = json.loads(get_secret_value_response['SecretString'])
            api_key = secret.get('OPENDART_API_KEY', '')
        except json.JSONDecodeError:
            api_key = get_secret_value_response['SecretString']

        if not api_key:
            raise ValueError(f"OPENDART_API_KEY not found in secret {secret_name}")

        # 환경 변수에 캐싱
        os.environ["OPENDART_API_KEY"] = api_key
        return api_key

    except Exception as e:
        import traceback
        logger.error(f"Error retrieving OPENDART_API_KEY from Secrets Manager secret {secret_name}: {str(e)}")
        logger.error(traceback.format_exc())
        raise ValueError(f"OPENDART_API_KEY를 찾을 수 없습니다: {str(e)}")


def get_corp_code(corp_name: str) -> str:
    """
    DynamoDB에서 회사 이름으로 회사 코드를 조회합니다.

    Args:
        corp_name (str): 회사 이름 (예: "우리은행")

    Returns:
        str: 회사 코드 (예: "00123456")

    Raises:
        ValueError: 회사 정보를 찾을 수 없는 경우
    """
    table_name = os.environ.get("DYNAMODB_TABLE_NAME", "corporation")
    region_name = "ap-northeast-2"

    try:
        dynamodb = boto3.resource('dynamodb', region_name=region_name)
        table = dynamodb.Table(table_name)

        # GSI를 사용하여 회사명으로 조회
        response = table.query(
            IndexName='byCorpName',
            KeyConditionExpression='corp_name = :corp_name',
            ExpressionAttributeValues={
                ':corp_name': corp_name
            }
        )

        if not response['Items']:
            raise ValueError(f"기업 정보를 찾을 수 없습니다: {corp_name}")

        corp_code = response['Items'][0]['corp_code']
        logger.info(f"기업 코드 조회 성공: {corp_name} -> {corp_code}")
        return corp_code

    except Exception as e:
        import traceback
        logger.error(f"DynamoDB 조회 중 오류 발생 - 조회 회사 이름: {corp_name}, 오류: {str(e)}")
        logger.error(traceback.format_exc())
        raise ValueError(f"기업 코드 조회 실패 ({corp_name}): {str(e)}")


def call_dart_api(corp_code: str, bsns_year: str) -> Dict:
    """
    OpenDART API를 호출하여 재무 정보를 조회합니다.

    Args:
        corp_code (str): 회사 코드
        bsns_year (str): 사업 연도 (예: "2024")

    Returns:
        Dict: OpenDART API 응답 (재무제표 데이터)

    Raises:
        ValueError: API 호출 실패 시
    """
    url = "https://opendart.fss.or.kr/api/fnlttSinglAcnt.json"

    # API 키 조회
    api_key = get_opendart_api_key()

    params = {
        "crtfc_key": api_key,
        "corp_code": corp_code,
        "bsns_year": bsns_year,
        "reprt_code": "11011"  # 사업보고서
    }

    try:
        logger.info(f"OpenDART API 호출: corp_code={corp_code}, year={bsns_year}")
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()

        data = response.json()

        # 오류 응답 체크
        if data.get('status') == '013':
            raise ValueError(f"OpenDART API 오류: 해당 기업의 {bsns_year}년도 재무 데이터가 없습니다.")
        elif data.get('status') != '000':
            raise ValueError(f"OpenDART API 오류: {data.get('message', 'Unknown error')}")

        logger.info(f"OpenDART API 호출 성공: {len(data.get('list', []))}개 항목 조회")
        return data

    except requests.RequestException as e:
        logger.error(f"OpenDART API 호출 실패: {str(e)}")
        raise ValueError(f"재무 데이터 조회 실패: {str(e)}")


def check_authorization(user_groups: List[str], corp_code: Optional[str] = None) -> bool:
    """
    사용자의 재무 정보 접근 권한을 확인합니다.

    Args:
        user_groups (List[str]): 사용자가 속한 그룹 목록
        corp_code (Optional[str]): 회사 코드 (회사별 권한 체크 시 사용)

    Returns:
        bool: 권한이 있으면 True, 없으면 False
    """
    # 기본 권한 체크: admin 그룹에 속해있는지 확인
    if "admin" in user_groups:
        logger.info(f"권한 확인 성공: admin 그룹 사용자")
        return True

    # 추가 권한 로직 구현 가능
    # 예: 특정 회사에 대한 접근 권한 체크
    # if corp_code:
    #     # Amazon Verified Permissions API 호출 등
    #     pass

    logger.warning(f"권한 확인 실패: 사용자 그룹 {user_groups}")
    return False


def log_access(user_id: str, company: str, action: str) -> None:
    """
    재무 정보 접근 로그를 기록합니다.

    Args:
        user_id (str): 사용자 ID
        company (str): 회사명
        action (str): 수행한 작업
    """
    from datetime import datetime
    logger.info(f"Access Log: User={user_id}, Company={company}, Action={action}, Timestamp={datetime.now()}")
