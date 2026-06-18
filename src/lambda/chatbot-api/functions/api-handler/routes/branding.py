"""
Lambda resolver: 로고 리브랜딩 (branding)

Admin 사용자가 커스텀 로고 이미지를 업로드하는 기능 제공.
"""
import base64
import json
import os
import time
from typing import Dict, Any
from urllib.parse import quote
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler.appsync import Router
import boto3
from botocore.exceptions import ClientError
import genai_core.auth

logger = Logger(child=True)
tracer = Tracer()
router = Router()
permissions = genai_core.auth.UserPermissions(router)

# boto3 클라이언트 초기화
s3_client = boto3.client('s3')
cloudfront_client = boto3.client('cloudfront')
ssm_client = boto3.client('ssm')

# SSM 파라미터 경로 (환경변수 4KB 제한 우회)
BRANDING_CONFIG_SSM_PATH = '/axonmastery/branding/config'
LOGO_PATH = 'branding/custom-logo.png'

# SSM 캐시
_branding_config_cache = None
_branding_config_cache_time = 0
CACHE_TTL = 300  # 5분


def _get_branding_config() -> Dict[str, str]:
    """SSM Parameter Store에서 브랜딩 설정 조회 (캐시 적용)"""
    global _branding_config_cache, _branding_config_cache_time
    now = time.time()
    if _branding_config_cache and (now - _branding_config_cache_time) < CACHE_TTL:
        return _branding_config_cache

    try:
        response = ssm_client.get_parameter(Name=BRANDING_CONFIG_SSM_PATH)
        _branding_config_cache = json.loads(response['Parameter']['Value'])
        _branding_config_cache_time = now
        return _branding_config_cache
    except Exception as e:
        logger.error(f"Failed to read branding config from SSM: {str(e)}")
        return {'bucketName': '', 'distributionId': ''}


@router.resolver(field_name="uploadCustomLogo")
@tracer.capture_method
@permissions.admin_only
def upload_custom_logo(input: Dict[str, Any]) -> Dict[str, Any]:
    """
    커스텀 로고 업로드 처리

    Args:
        input: UploadCustomLogoInput (base64Data, filename, contentType)

    Returns:
        UploadCustomLogoResult (success, message, logoUrl)
    """
    try:
        # 사용자 ID 조회
        user_id = genai_core.auth.get_user_id(router)
        logger.info(f"Logo upload started by user: {user_id}")

        # Input 추출
        base64_data = input['base64Data']
        filename = input['filename']
        content_type = input['contentType']

        # Base64 디코딩
        # "data:image/png;base64," 프리픽스 제거
        if ',' in base64_data:
            base64_data = base64_data.split(',')[1]

        try:
            image_data = base64.b64decode(base64_data)
        except Exception as e:
            logger.error(f"Base64 decode failed: {str(e)}")
            return {
                'success': False,
                'message': '잘못된 이미지 데이터입니다',
                'logoUrl': None
            }

        # 이미지 크기 검증
        image_size = len(image_data)
        max_size = 2 * 1024 * 1024  # 2MB
        if image_size > max_size:
            logger.warning(f"Image size too large: {image_size} bytes")
            return {
                'success': False,
                'message': '파일 크기는 2MB 이하여야 합니다',
                'logoUrl': None
            }

        logger.info(f"File metadata - size: {image_size} bytes, type: {content_type}, name: {filename}")

        # 이미지 형식 검증 (매직 넘버 확인)
        allowed_types = {
            'image/png': b'\x89PNG',
            'image/jpeg': b'\xff\xd8\xff',
            'image/jpg': b'\xff\xd8\xff',
            'image/svg+xml': b'<?xml'
        }

        if content_type not in allowed_types:
            return {
                'success': False,
                'message': '지원하지 않는 이미지 형식입니다',
                'logoUrl': None
            }

        magic_bytes = allowed_types[content_type]
        if not image_data.startswith(magic_bytes):
            logger.warning(f"Image magic bytes mismatch for type: {content_type}")
            return {
                'success': False,
                'message': '이미지 파일이 손상되었거나 형식이 일치하지 않습니다',
                'logoUrl': None
            }

        # SSM에서 브랜딩 설정 조회
        branding_config = _get_branding_config()
        website_bucket = branding_config.get('bucketName', '')
        distribution_id = branding_config.get('distributionId', '')

        # S3 업로드
        try:
            s3_client.put_object(
                Bucket=website_bucket,
                Key=LOGO_PATH,
                Body=image_data,
                ContentType=content_type,
                CacheControl='max-age=300',  # 5분 캐시
                Metadata={
                    'uploaded-by': user_id or '',
                    'uploaded-at': str(int(time.time())),
                    'original-filename': quote(filename, safe='')
                }
            )
            logger.info(f"Logo uploaded to S3: s3://{website_bucket}/{LOGO_PATH}")
        except ClientError as e:
            logger.error(f"S3 upload failed: {str(e)}")
            return {
                'success': False,
                'message': '파일 업로드에 실패했습니다',
                'logoUrl': None
            }

        # CloudFront 캐시 무효화
        try:
            invalidation_response = cloudfront_client.create_invalidation(
                DistributionId=distribution_id,
                InvalidationBatch={
                    'Paths': {
                        'Quantity': 1,
                        'Items': [f'/{LOGO_PATH}']
                    },
                    'CallerReference': f'logo-upload-{int(time.time())}'
                }
            )
            invalidation_id = invalidation_response['Invalidation']['Id']
            logger.info(f"CloudFront invalidation created: {invalidation_id}")
        except ClientError as e:
            # 캐시 무효화 실패는 경고로 처리 (업로드는 성공)
            logger.warning(f"CloudFront invalidation failed: {str(e)}")
            return {
                'success': True,
                'message': '로고가 업로드되었으나 캐시 갱신이 지연될 수 있습니다',
                'logoUrl': f'/{LOGO_PATH}'
            }

        # 성공 응답
        return {
            'success': True,
            'message': '로고가 성공적으로 변경되었습니다',
            'logoUrl': f'/{LOGO_PATH}'
        }

    except Exception as e:
        logger.error(f"Unexpected error in uploadCustomLogo: {str(e)}", exc_info=True)
        return {
            'success': False,
            'message': '업로드 중 오류가 발생했습니다',
            'logoUrl': None
        }
