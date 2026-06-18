"""
Lambda resolver 테스트: branding (로고 업로드)
"""
import pytest
import base64
from unittest.mock import Mock, patch, MagicMock
from botocore.exceptions import ClientError


@pytest.fixture(autouse=True)
def mock_branding_config():
    """SSM에서 읽어오는 브랜딩 설정 mock"""
    with patch('routes.branding._get_branding_config') as mock:
        mock.return_value = {
            'bucketName': 'test-website-bucket',
            'distributionId': 'TEST123456789'
        }
        yield mock


@pytest.fixture
def mock_s3_client():
    """S3 client mock"""
    with patch('routes.branding.s3_client') as mock:
        yield mock


@pytest.fixture
def mock_cloudfront_client():
    """CloudFront client mock"""
    with patch('routes.branding.cloudfront_client') as mock:
        yield mock


@pytest.fixture
def mock_auth():
    """genai_core.auth mock"""
    from routes.branding import permissions

    with patch('routes.branding.genai_core.auth.get_user_id') as mock_get_user_id:
        # 기본적으로 admin 사용자로 설정
        mock_get_user_id.return_value = 'admin-user-123'

        # permissions.router의 current_event를 mock하여 admin 권한 시뮬레이션
        mock_current_event = {
            'identity': {
                'sub': 'admin-user-123',
                'claims': {
                    'cognito:groups': ['admin']
                }
            }
        }

        # permissions.router.current_event를 mock
        with patch.object(permissions.router, 'current_event', mock_current_event):
            yield {
                'get_user_id': mock_get_user_id
            }


@pytest.fixture
def valid_png_image():
    """유효한 PNG 이미지 데이터 (1x1 픽셀)"""
    # PNG 매직 넘버 + 최소 구조
    png_data = (
        b'\x89PNG\r\n\x1a\n'  # PNG 시그니처
        b'\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
        b'\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
        b'\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01'
        b'\r\n-\xb4'
        b'\x00\x00\x00\x00IEND\xaeB`\x82'
    )
    return png_data


def test_upload_logo_admin_success(mock_s3_client, mock_cloudfront_client, valid_png_image, mock_auth):
    """Admin 사용자가 유효한 PNG 이미지를 업로드하면 성공"""
    from routes.branding import upload_custom_logo

    base64_data = base64.b64encode(valid_png_image).decode('utf-8')

    input_data = {
        'base64Data': f'data:image/png;base64,{base64_data}',
        'filename': 'test-logo.png',
        'contentType': 'image/png'
    }

    mock_s3_client.put_object.return_value = {}
    mock_cloudfront_client.create_invalidation.return_value = {
        'Invalidation': {'Id': 'test-invalidation-123'}
    }

    result = upload_custom_logo(input_data)

    assert result['success'] is True
    assert result['logoUrl'] == '/branding/custom-logo.png'
    assert '성공적으로 변경되었습니다' in result['message']

    # S3 업로드 호출 검증
    mock_s3_client.put_object.assert_called_once()
    call_args = mock_s3_client.put_object.call_args
    assert call_args[1]['Key'] == 'branding/custom-logo.png'
    assert call_args[1]['ContentType'] == 'image/png'
    assert call_args[1]['Body'] == valid_png_image

    # CloudFront 무효화 호출 검증
    mock_cloudfront_client.create_invalidation.assert_called_once()


def test_upload_logo_non_admin_denied():
    """Admin이 아닌 사용자는 업로드 거부 (데코레이터에서 처리)"""
    from routes.branding import upload_custom_logo, permissions

    with patch('routes.branding.genai_core.auth.get_user_id') as mock_get_user_id:
        # developer 권한만 있는 사용자 설정
        mock_get_user_id.return_value = 'user-456'

        mock_current_event = {
            'identity': {
                'sub': 'user-456',
                'claims': {
                    'cognito:groups': ['developer']
                }
            }
        }

        with patch.object(permissions.router, 'current_event', mock_current_event):
            input_data = {
                'base64Data': 'data:image/png;base64,fake',
                'filename': 'test.png',
                'contentType': 'image/png'
            }

            # 데코레이터가 Unauthorized를 반환해야 함
            result = upload_custom_logo(input_data)
            assert result == {"error": "Unauthorized"}


def test_upload_logo_invalid_base64(mock_auth):
    """잘못된 Base64 데이터는 거부"""
    from routes.branding import upload_custom_logo

    input_data = {
        'base64Data': 'invalid-base64-!!!',
        'filename': 'test.png',
        'contentType': 'image/png'
    }

    result = upload_custom_logo(input_data)

    assert result['success'] is False
    assert '잘못된 이미지 데이터입니다' in result['message']


def test_upload_logo_file_too_large(mock_auth):
    """2MB 초과 파일은 거부"""
    from routes.branding import upload_custom_logo

    # 3MB 파일 생성
    large_data = b'x' * (3 * 1024 * 1024)
    base64_data = base64.b64encode(large_data).decode('utf-8')

    input_data = {
        'base64Data': f'data:image/png;base64,{base64_data}',
        'filename': 'large.png',
        'contentType': 'image/png'
    }

    result = upload_custom_logo(input_data)

    assert result['success'] is False
    assert '2MB 이하여야 합니다' in result['message']


def test_upload_logo_invalid_magic_bytes(mock_auth):
    """매직 넘버가 일치하지 않는 파일은 거부"""
    from routes.branding import upload_custom_logo

    # PNG라고 주장하지만 실제로는 가짜 데이터
    fake_data = b'FAKE_IMAGE_DATA'
    base64_data = base64.b64encode(fake_data).decode('utf-8')

    input_data = {
        'base64Data': f'data:image/png;base64,{base64_data}',
        'filename': 'fake.png',
        'contentType': 'image/png'
    }

    result = upload_custom_logo(input_data)

    assert result['success'] is False
    assert '손상되었거나 형식이 일치하지 않습니다' in result['message']


def test_upload_logo_s3_failure(mock_s3_client, mock_cloudfront_client, valid_png_image, mock_auth):
    """S3 업로드 실패 시 에러 반환"""
    from routes.branding import upload_custom_logo

    base64_data = base64.b64encode(valid_png_image).decode('utf-8')

    input_data = {
        'base64Data': f'data:image/png;base64,{base64_data}',
        'filename': 'test.png',
        'contentType': 'image/png'
    }

    mock_s3_client.put_object.side_effect = ClientError(
        {'Error': {'Code': 'AccessDenied', 'Message': 'Access Denied'}},
        'PutObject'
    )

    result = upload_custom_logo(input_data)

    assert result['success'] is False
    assert '업로드에 실패했습니다' in result['message']


def test_upload_logo_cloudfront_failure_warning(mock_s3_client, mock_cloudfront_client, valid_png_image, mock_auth):
    """CloudFront 무효화 실패는 경고로 처리 (업로드는 성공)"""
    from routes.branding import upload_custom_logo

    base64_data = base64.b64encode(valid_png_image).decode('utf-8')

    input_data = {
        'base64Data': f'data:image/png;base64,{base64_data}',
        'filename': 'test.png',
        'contentType': 'image/png'
    }

    mock_s3_client.put_object.return_value = {}
    mock_cloudfront_client.create_invalidation.side_effect = ClientError(
        {'Error': {'Code': 'InvalidArgument', 'Message': 'Invalid'}},
        'CreateInvalidation'
    )

    result = upload_custom_logo(input_data)

    # 업로드는 성공했지만 캐시 무효화는 실패
    assert result['success'] is True
    assert '캐시 갱신이 지연될 수 있습니다' in result['message']
    assert result['logoUrl'] == '/branding/custom-logo.png'
