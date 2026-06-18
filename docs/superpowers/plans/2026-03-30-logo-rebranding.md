# Logo Rebranding Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admin users can upload custom logo images via UI, stored in S3 with CloudFront cache invalidation

**Architecture:** GraphQL mutation + Lambda resolver handles Base64-encoded image upload to S3 fixed path (`/branding/custom-logo.png`), triggers CloudFront cache invalidation. Frontend provides icon button in navigation panel, modal with Before/After preview, drag-drop/paste support.

**Tech Stack:** TypeScript (CDK, React), Python 3.11+ (Lambda), GraphQL (AppSync), AWS SDK (boto3, S3, CloudFront), Cloudscape Design System, Jest/pytest

---

## File Structure

### Backend Files
- **Create**: `src/lambda/chatbot-api/functions/api-handler/routes/branding.py` - Lambda resolver for logo upload
- **Modify**: `src/lambda/chatbot-api/schema.graphql` - Add GraphQL mutation/types
- **Modify**: `src/lambda/chatbot-api/functions/api-handler/index.py` - Include branding router
- **Create**: `tests/chatbot-api/test_branding.py` - Unit tests for Lambda resolver
- **Modify**: `lib/chatbot-api/index.ts` - Add IAM permissions, environment variables
- **Modify**: `lib/ax-on-mastery-stack.ts` - Pass websiteBucket, distribution to ChatBotApi

### Frontend Files
- **Modify**: `src/frontend/react-app/src/graphql/mutations.ts` - Add uploadCustomLogo mutation
- **Modify**: `src/frontend/react-app/src/API.ts` - Add TypeScript types
- **Create**: `src/frontend/react-app/src/components/logo-upload-modal.tsx` - Upload modal component
- **Create**: `src/frontend/react-app/src/components/logo-rebranding-button.tsx` - Icon button component
- **Modify**: `src/frontend/react-app/src/components/navigation-panel.tsx` - Add logo rebranding button
- **Modify**: `src/frontend/react-app/src/components/global-header.tsx` - Add custom logo load logic

---

## Task 1: GraphQL Schema 확장

**Files:**
- Modify: `src/lambda/chatbot-api/schema.graphql`

- [ ] **Step 1: Add GraphQL types for logo upload**

GraphQL schema에 mutation, input, output 타입 추가.

파일 `src/lambda/chatbot-api/schema.graphql`의 Mutation 타입에 추가:

```graphql
type Mutation {
  # ... 기존 mutations

  uploadCustomLogo(input: UploadCustomLogoInput!): UploadCustomLogoResult!
    @aws_auth(cognito_groups: ["admin"])
}

input UploadCustomLogoInput {
  base64Data: String!
  filename: String!
  contentType: String!
}

type UploadCustomLogoResult {
  success: Boolean!
  message: String
  logoUrl: String
}
```

- [ ] **Step 2: Verify schema syntax**

Run: `cd src/lambda/chatbot-api && grep -A 15 "uploadCustomLogo" schema.graphql`
Expected: 새로 추가된 mutation, input, output 타입이 표시됨

- [ ] **Step 3: Commit schema changes**

```bash
git add src/lambda/chatbot-api/schema.graphql
git commit -m "feat(graphql): Add uploadCustomLogo mutation for logo rebranding

- Add UploadCustomLogoInput (base64Data, filename, contentType)
- Add UploadCustomLogoResult (success, message, logoUrl)
- Restrict to admin group with @aws_auth directive

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 2: Lambda Resolver 테스트 작성 (TDD)

**Files:**
- Create: `tests/chatbot-api/test_branding.py`

- [ ] **Step 1: Write test skeleton**

파일 `tests/chatbot-api/test_branding.py` 생성:

```python
# tests/chatbot-api/test_branding.py
"""
Lambda resolver 테스트: branding (로고 업로드)
"""
import pytest
import base64
from unittest.mock import Mock, patch, MagicMock
from botocore.exceptions import ClientError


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


@pytest.fixture
def admin_identity():
    """Admin 권한 identity"""
    return {
        'sub': 'admin-user-123',
        'groups': ['admin']
    }


@pytest.fixture
def non_admin_identity():
    """Non-admin identity"""
    return {
        'sub': 'user-456',
        'groups': ['developer']
    }
```

- [ ] **Step 2: Write test for admin success case**

같은 파일에 추가:

```python
def test_upload_logo_admin_success(mock_s3_client, mock_cloudfront_client, valid_png_image, admin_identity):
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

    result = upload_custom_logo(input_data, admin_identity)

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
```

- [ ] **Step 3: Write test for non-admin denial**

같은 파일에 추가:

```python
def test_upload_logo_non_admin_denied(non_admin_identity):
    """Admin이 아닌 사용자는 업로드 거부"""
    from routes.branding import upload_custom_logo

    input_data = {
        'base64Data': 'data:image/png;base64,fake',
        'filename': 'test.png',
        'contentType': 'image/png'
    }

    result = upload_custom_logo(input_data, non_admin_identity)

    assert result['success'] is False
    assert '관리자 권한이 필요합니다' in result['message']
    assert result['logoUrl'] is None
```

- [ ] **Step 4: Write test for invalid base64**

같은 파일에 추가:

```python
def test_upload_logo_invalid_base64(admin_identity):
    """잘못된 Base64 데이터는 거부"""
    from routes.branding import upload_custom_logo

    input_data = {
        'base64Data': 'invalid-base64-!!!',
        'filename': 'test.png',
        'contentType': 'image/png'
    }

    result = upload_custom_logo(input_data, admin_identity)

    assert result['success'] is False
    assert '잘못된 이미지 데이터입니다' in result['message']
```

- [ ] **Step 5: Write test for file too large**

같은 파일에 추가:

```python
def test_upload_logo_file_too_large(admin_identity):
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

    result = upload_custom_logo(input_data, admin_identity)

    assert result['success'] is False
    assert '2MB 이하여야 합니다' in result['message']
```

- [ ] **Step 6: Write test for invalid magic bytes**

같은 파일에 추가:

```python
def test_upload_logo_invalid_magic_bytes(admin_identity):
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

    result = upload_custom_logo(input_data, admin_identity)

    assert result['success'] is False
    assert '손상되었거나 형식이 일치하지 않습니다' in result['message']
```

- [ ] **Step 7: Write test for S3 upload failure**

같은 파일에 추가:

```python
def test_upload_logo_s3_failure(mock_s3_client, mock_cloudfront_client, valid_png_image, admin_identity):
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

    result = upload_custom_logo(input_data, admin_identity)

    assert result['success'] is False
    assert '업로드에 실패했습니다' in result['message']
```

- [ ] **Step 8: Write test for CloudFront invalidation failure**

같은 파일에 추가:

```python
def test_upload_logo_cloudfront_failure_warning(mock_s3_client, mock_cloudfront_client, valid_png_image, admin_identity):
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

    result = upload_custom_logo(input_data, admin_identity)

    # 업로드는 성공했지만 캐시 무효화는 실패
    assert result['success'] is True
    assert '캐시 갱신이 지연될 수 있습니다' in result['message']
    assert result['logoUrl'] == '/branding/custom-logo.png'
```

- [ ] **Step 9: Run tests to verify they fail**

Run: `cd /home/ubuntu/ax-on-mastery && python -m pytest tests/chatbot-api/test_branding.py -v`
Expected: All tests FAIL with `ModuleNotFoundError: No module named 'routes.branding'`

- [ ] **Step 10: Commit test file**

```bash
git add tests/chatbot-api/test_branding.py
git commit -m "test(lambda): Add failing tests for logo upload resolver

- Test admin success case
- Test non-admin denial
- Test invalid base64
- Test file too large (>2MB)
- Test invalid magic bytes
- Test S3 upload failure
- Test CloudFront invalidation failure

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 3: Lambda Resolver 구현

**Files:**
- Create: `src/lambda/chatbot-api/functions/api-handler/routes/branding.py`

- [ ] **Step 1: Create branding.py module skeleton**

파일 `src/lambda/chatbot-api/functions/api-handler/routes/branding.py` 생성:

```python
"""
Lambda resolver: 로고 리브랜딩 (branding)

Admin 사용자가 커스텀 로고 이미지를 업로드하는 기능 제공.
"""
import base64
import os
import time
from typing import Dict, Any
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler import AppSyncResolver
import boto3
from botocore.exceptions import ClientError

logger = Logger(child=True)
tracer = Tracer()
resolver = AppSyncResolver()

# boto3 클라이언트 초기화
s3_client = boto3.client('s3')
cloudfront_client = boto3.client('cloudfront')

# 환경변수
WEBSITE_BUCKET = os.environ.get('WEBSITE_BUCKET_NAME', '')
CLOUDFRONT_DISTRIBUTION_ID = os.environ.get('CLOUDFRONT_DISTRIBUTION_ID', '')
LOGO_PATH = 'branding/custom-logo.png'


@resolver.resolver(field_name="uploadCustomLogo")
@tracer.capture_method
def upload_custom_logo(input: Dict[str, Any], identity: Dict[str, Any]) -> Dict[str, Any]:
    """
    커스텀 로고 업로드 처리

    Args:
        input: UploadCustomLogoInput (base64Data, filename, contentType)
        identity: Cognito identity 정보 (sub, groups 등)

    Returns:
        UploadCustomLogoResult (success, message, logoUrl)
    """
    # Placeholder - 테스트를 통과시키기 위해 구현 예정
    return {
        'success': False,
        'message': '구현 필요',
        'logoUrl': None
    }
```

- [ ] **Step 2: Implement admin authorization check**

함수 `upload_custom_logo` 내부에 권한 검증 로직 추가:

```python
@resolver.resolver(field_name="uploadCustomLogo")
@tracer.capture_method
def upload_custom_logo(input: Dict[str, Any], identity: Dict[str, Any]) -> Dict[str, Any]:
    """
    커스텀 로고 업로드 처리

    Args:
        input: UploadCustomLogoInput (base64Data, filename, contentType)
        identity: Cognito identity 정보 (sub, groups 등)

    Returns:
        UploadCustomLogoResult (success, message, logoUrl)
    """
    try:
        # Admin 권한 검증
        groups = identity.get('groups', [])
        if 'admin' not in groups:
            user_id = identity.get('sub', 'unknown')
            logger.warning(f"Unauthorized logo upload attempt by user: {user_id}")
            return {
                'success': False,
                'message': '관리자 권한이 필요합니다',
                'logoUrl': None
            }

        user_id = identity.get('sub')
        logger.info(f"Logo upload started by user: {user_id}")

        # 나머지 구현 예정
        return {
            'success': False,
            'message': '구현 필요',
            'logoUrl': None
        }

    except Exception as e:
        logger.error(f"Unexpected error in uploadCustomLogo: {str(e)}", exc_info=True)
        return {
            'success': False,
            'message': '업로드 중 오류가 발생했습니다',
            'logoUrl': None
        }
```

- [ ] **Step 3: Implement Base64 decoding**

권한 검증 이후에 Base64 디코딩 로직 추가:

```python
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
```

- [ ] **Step 4: Implement file size validation**

Base64 디코딩 이후에 파일 크기 검증 추가:

```python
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
```

- [ ] **Step 5: Implement magic bytes validation**

파일 크기 검증 이후에 매직 넘버 검증 추가:

```python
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
```

- [ ] **Step 6: Implement S3 upload**

매직 넘버 검증 이후에 S3 업로드 로직 추가:

```python
        # S3 업로드
        try:
            s3_client.put_object(
                Bucket=WEBSITE_BUCKET,
                Key=LOGO_PATH,
                Body=image_data,
                ContentType=content_type,
                CacheControl='max-age=300',  # 5분 캐시
                Metadata={
                    'uploaded-by': user_id,
                    'uploaded-at': str(int(time.time())),
                    'original-filename': filename
                }
            )
            logger.info(f"Logo uploaded to S3: s3://{WEBSITE_BUCKET}/{LOGO_PATH}")
        except ClientError as e:
            logger.error(f"S3 upload failed: {str(e)}")
            return {
                'success': False,
                'message': '파일 업로드에 실패했습니다',
                'logoUrl': None
            }
```

- [ ] **Step 7: Implement CloudFront cache invalidation**

S3 업로드 이후에 CloudFront 캐시 무효화 로직 추가:

```python
        # CloudFront 캐시 무효화
        try:
            invalidation_response = cloudfront_client.create_invalidation(
                DistributionId=CLOUDFRONT_DISTRIBUTION_ID,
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
```

- [ ] **Step 8: Run tests to verify they pass**

Run: `cd /home/ubuntu/ax-on-mastery && python -m pytest tests/chatbot-api/test_branding.py -v`
Expected: All tests PASS

- [ ] **Step 9: Commit Lambda resolver implementation**

```bash
git add src/lambda/chatbot-api/functions/api-handler/routes/branding.py
git commit -m "feat(lambda): Implement logo upload resolver

- Admin authorization check
- Base64 decoding with error handling
- File size validation (2MB limit)
- Magic bytes validation (PNG, JPG, SVG)
- S3 upload to fixed path (branding/custom-logo.png)
- CloudFront cache invalidation
- Comprehensive error handling and logging

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 4: API Handler 라우팅 추가

**Files:**
- Modify: `src/lambda/chatbot-api/functions/api-handler/index.py`

- [ ] **Step 1: Import branding router**

파일 `src/lambda/chatbot-api/functions/api-handler/index.py`의 imports 섹션에 추가:

```python
from routes import branding
```

- [ ] **Step 2: Include branding router in resolver**

같은 파일의 resolver 설정 부분에 branding router 추가:

```python
# AppSyncResolver에 branding 라우트 추가
resolver.include_router(branding.resolver)
```

기존 코드에서 다른 router들이 include되는 부분을 찾아서 그 근처에 추가.

- [ ] **Step 3: Verify import syntax**

Run: `cd src/lambda/chatbot-api/functions/api-handler && grep -n "from routes import" index.py`
Expected: branding import가 다른 routes imports와 함께 표시됨

- [ ] **Step 4: Commit routing changes**

```bash
git add src/lambda/chatbot-api/functions/api-handler/index.py
git commit -m "feat(lambda): Include branding router in API handler

- Import branding module
- Include branding.resolver in AppSyncResolver

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 5: CDK 인프라 수정 - ChatBotApi Props 확장

**Files:**
- Modify: `lib/chatbot-api/index.ts`

- [ ] **Step 1: Add websiteBucket and distribution to ChatBotApiProps**

파일 `lib/chatbot-api/index.ts`의 `ChatBotApiProps` 인터페이스에 필드 추가:

```typescript
export interface ChatBotApiProps {
  // ... 기존 props
  readonly websiteBucket: s3.IBucket;
  readonly distribution: cf.IDistribution;
}
```

기존 props를 확인하고 적절한 위치에 추가.

- [ ] **Step 2: Add environment variables to API handler Lambda**

같은 파일의 API Handler Lambda 함수 정의 부분에 환경변수 추가:

```typescript
// API Handler Lambda 함수에 환경변수 추가
apiHandler.addEnvironment('WEBSITE_BUCKET_NAME', props.websiteBucket.bucketName);
apiHandler.addEnvironment('CLOUDFRONT_DISTRIBUTION_ID', props.distribution.distributionId);
```

기존 `addEnvironment` 호출들 근처에 추가.

- [ ] **Step 3: Grant S3 write permission to Lambda**

같은 파일의 권한 설정 부분에 S3 쓰기 권한 추가:

```typescript
// S3 쓰기 권한 부여 (branding/* prefix에만)
props.websiteBucket.grantPut(apiHandler, 'branding/*');
```

- [ ] **Step 4: Add CloudFront invalidation permission**

같은 파일의 권한 설정 부분에 CloudFront 캐시 무효화 권한 추가:

```typescript
// CloudFront 캐시 무효화 권한 부여
apiHandler.addToRolePolicy(new iam.PolicyStatement({
  effect: iam.Effect.ALLOW,
  actions: ['cloudfront:CreateInvalidation'],
  resources: [
    `arn:aws:cloudfront::${cdk.Aws.ACCOUNT_ID}:distribution/${props.distribution.distributionId}`
  ]
}));
```

필요한 import 추가:
```typescript
import * as iam from 'aws-cdk-lib/aws-iam';
import * as cdk from 'aws-cdk-lib';
```

- [ ] **Step 5: Verify CDK syntax**

Run: `cd /home/ubuntu/ax-on-mastery && npm run build 2>&1 | head -20`
Expected: TypeScript 컴파일 성공 또는 다른 파일의 타입 에러 (ChatBotApi 호출 부분에서 websiteBucket, distribution 누락 에러 예상)

- [ ] **Step 6: Commit CDK infrastructure changes**

```bash
git add lib/chatbot-api/index.ts
git commit -m "feat(cdk): Add S3 and CloudFront permissions for logo upload

- Add websiteBucket and distribution to ChatBotApiProps
- Add WEBSITE_BUCKET_NAME, CLOUDFRONT_DISTRIBUTION_ID env vars
- Grant S3 PutObject permission (branding/* prefix)
- Grant CloudFront CreateInvalidation permission

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 6: CDK 인프라 수정 - AxOnMasteryStack 연결

**Files:**
- Modify: `lib/ax-on-mastery-stack.ts`

- [ ] **Step 1: Find UserInterface and ChatBotApi instantiation**

Run: `cd /home/ubuntu/ax-on-mastery && grep -n "new UserInterface" lib/ax-on-mastery-stack.ts`
Expected: UserInterface 생성 위치 확인

Run: `grep -n "new ChatBotApi" lib/ax-on-mastery-stack.ts`
Expected: ChatBotApi 생성 위치 확인

- [ ] **Step 2: Pass websiteBucket and distribution to ChatBotApi**

파일 `lib/ax-on-mastery-stack.ts`에서 ChatBotApi 생성 부분 수정:

UserInterface가 먼저 생성되고, 그 다음 ChatBotApi가 생성되는 경우:
```typescript
// UserInterface 생성
const userInterface = new UserInterface(this, 'UserInterface', {
  // ... 기존 props
});

// ChatBotApi 생성 시 websiteBucket과 distribution 전달
const api = new ChatBotApi(this, 'ChatBotApi', {
  // ... 기존 props
  websiteBucket: userInterface.websiteBucket,  // UserInterface에서 노출된 bucket
  distribution: userInterface.cloudFrontDistribution  // UserInterface에서 노출된 distribution
});
```

만약 UserInterface 클래스에서 websiteBucket과 cloudFrontDistribution이 public 속성으로 노출되어 있지 않다면, UserInterface 클래스를 수정해야 함.

- [ ] **Step 3: Check if UserInterface exposes websiteBucket**

Run: `grep -n "public.*websiteBucket\|public.*bucket" lib/user-interface/index.ts`
Expected: websiteBucket이 public 속성으로 노출되어 있는지 확인

만약 노출되어 있지 않다면, `lib/user-interface/index.ts`에 추가:
```typescript
export class UserInterface extends Construct {
  public readonly websiteBucket: s3.IBucket;
  public readonly cloudFrontDistribution?: cf.IDistribution;
  public readonly publishedDomain: string;

  constructor(scope: Construct, id: string, props: UserInterfaceProps) {
    super(scope, id);

    // ... 기존 코드에서 websiteBucket 변수 할당 부분 찾기
    const websiteBucket = new s3.Bucket(this, 'WebsiteBucket', {
      // ...
    });

    this.websiteBucket = websiteBucket;  // public 속성에 할당

    // cloudFrontDistribution도 유사하게 처리
    // ...
    this.cloudFrontDistribution = publicWebsite.distribution;
  }
}
```

- [ ] **Step 4: Verify CDK builds successfully**

Run: `cd /home/ubuntu/ax-on-mastery && npm run build`
Expected: BUILD SUCCESS

- [ ] **Step 5: Commit stack integration changes**

```bash
git add lib/ax-on-mastery-stack.ts
# UserInterface도 수정했다면:
git add lib/user-interface/index.ts
git commit -m "feat(cdk): Connect UserInterface S3 bucket to ChatBotApi

- Pass websiteBucket from UserInterface to ChatBotApi
- Pass cloudFrontDistribution from UserInterface to ChatBotApi
- Expose websiteBucket and distribution as public properties in UserInterface

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 7: 프론트엔드 GraphQL Types 및 Mutations 추가

**Files:**
- Modify: `src/frontend/react-app/src/API.ts`
- Modify: `src/frontend/react-app/src/graphql/mutations.ts`

- [ ] **Step 1: Add TypeScript types for logo upload**

파일 `src/frontend/react-app/src/API.ts`에 타입 추가 (파일 끝 부분에):

```typescript
export type UploadCustomLogoInput = {
  base64Data: string;
  filename: string;
  contentType: string;
};

export type UploadCustomLogoResult = {
  __typename: "UploadCustomLogoResult";
  success: boolean;
  message?: string | null;
  logoUrl?: string | null;
};

export type UploadCustomLogoMutation = {
  __typename: "Mutation";
  uploadCustomLogo: UploadCustomLogoResult;
};

export type UploadCustomLogoMutationVariables = {
  input: UploadCustomLogoInput;
};
```

- [ ] **Step 2: Add GraphQL mutation string**

파일 `src/frontend/react-app/src/graphql/mutations.ts`에 mutation 추가:

```typescript
export const uploadCustomLogo = /* GraphQL */ `
  mutation UploadCustomLogo($input: UploadCustomLogoInput!) {
    uploadCustomLogo(input: $input) {
      success
      message
      logoUrl
    }
  }
`;
```

- [ ] **Step 3: Verify TypeScript compilation**

Run: `cd src/frontend/react-app && npm run build 2>&1 | head -20`
Expected: TypeScript 컴파일 성공

- [ ] **Step 4: Commit GraphQL types and mutations**

```bash
git add src/frontend/react-app/src/API.ts src/frontend/react-app/src/graphql/mutations.ts
git commit -m "feat(frontend): Add GraphQL types and mutation for logo upload

- Add UploadCustomLogoInput, UploadCustomLogoResult types
- Add UploadCustomLogoMutation, UploadCustomLogoMutationVariables
- Add uploadCustomLogo mutation string

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 8: LogoUploadModal 컴포넌트 작성

**Files:**
- Create: `src/frontend/react-app/src/components/logo-upload-modal.tsx`

- [ ] **Step 1: Create modal component skeleton**

파일 `src/frontend/react-app/src/components/logo-upload-modal.tsx` 생성:

```typescript
import React, { useState, useEffect } from 'react';
import {
  Modal,
  Box,
  SpaceBetween,
  Button,
  Alert,
  Spinner,
  Grid
} from '@cloudscape-design/components';
import { generateClient } from 'aws-amplify/api';
import * as mutations from '../graphql/mutations';

const client = generateClient();

export interface LogoUploadModalProps {
  visible: boolean;
  onDismiss: () => void;
  onSuccess: () => void;
}

export default function LogoUploadModal({
  visible,
  onDismiss,
  onSuccess
}: LogoUploadModalProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  return (
    <Modal
      visible={visible}
      onDismiss={onDismiss}
      header="로고 이미지 변경"
      footer={
        <Box float="right">
          <SpaceBetween direction="horizontal" size="xs">
            <Button variant="link" onClick={onDismiss}>
              취소
            </Button>
            <Button
              variant="primary"
              onClick={() => {/* 구현 예정 */}}
              disabled={!selectedFile || uploading}
            >
              {uploading ? '업로드 중...' : '적용'}
            </Button>
          </SpaceBetween>
        </Box>
      }
    >
      <SpaceBetween size="m">
        {error && (
          <Alert type="error" dismissible onDismiss={() => setError(null)}>
            {error}
          </Alert>
        )}

        {/* Before/After 미리보기 */}
        <Grid gridDefinition={[{ colspan: 6 }, { colspan: 6 }]}>
          <div>
            <Box variant="awsui-key-label" margin={{ bottom: 'xs' }}>
              현재 로고
            </Box>
            <div style={{
              background: '#f5f5f5',
              padding: '1rem',
              borderRadius: '4px',
              height: '120px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}>
              <img
                src="/images/default-logo.png"
                alt="Current Logo"
                style={{ maxWidth: '100%', maxHeight: '100px' }}
              />
            </div>
          </div>

          <div>
            <Box variant="awsui-key-label" margin={{ bottom: 'xs' }}>
              새 로고 미리보기
            </Box>
            <div style={{
              background: '#f5f5f5',
              padding: '1rem',
              borderRadius: '4px',
              height: '120px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              border: previewUrl ? 'none' : '2px dashed #ccc'
            }}>
              {previewUrl ? (
                <img
                  src={previewUrl}
                  alt="Preview"
                  style={{ maxWidth: '100%', maxHeight: '100px' }}
                />
              ) : (
                <span style={{ color: '#999' }}>선택된 이미지 없음</span>
              )}
            </div>
          </div>
        </Grid>

        {/* 업로드 영역 - 다음 단계에서 구현 */}
        <div>업로드 영역 (구현 예정)</div>

        {uploading && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Spinner size="normal" />
            <span>업로드 중...</span>
          </div>
        )}
      </SpaceBetween>
    </Modal>
  );
}
```

- [ ] **Step 2: Add file validation function**

같은 파일에 검증 함수 추가 (컴포넌트 밖에):

```typescript
/**
 * 파일 검증: 크기 및 형식 체크
 */
const validateFile = (file: File): string | null => {
  const maxSize = 2 * 1024 * 1024; // 2MB
  const allowedTypes = ['image/png', 'image/jpeg', 'image/jpg', 'image/svg+xml'];

  if (file.size > maxSize) {
    return '파일 크기는 2MB 이하여야 합니다';
  }
  if (!allowedTypes.includes(file.type)) {
    return 'PNG, JPG, JPEG, SVG 파일만 업로드 가능합니다';
  }
  return null;
};
```

- [ ] **Step 3: Add file preview generation**

컴포넌트 내부에 미리보기 생성 함수 추가:

```typescript
  /**
   * 선택된 파일의 미리보기 생성
   */
  const generatePreview = (file: File) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      setPreviewUrl(e.target?.result as string);
    };
    reader.onerror = () => {
      setError('파일을 읽을 수 없습니다. 다시 시도해 주세요');
    };
    reader.readAsDataURL(file);
  };
```

- [ ] **Step 4: Add file selection handler**

컴포넌트 내부에 파일 선택 핸들러 추가:

```typescript
  /**
   * 파일 선택 핸들러
   */
  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    const file = files[0];
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }

    setError(null);
    setSelectedFile(file);
    generatePreview(file);
  };
```

- [ ] **Step 5: Add drag-and-drop handlers**

컴포넌트 내부에 드래그 앤 드롭 핸들러 추가:

```typescript
  /**
   * Drag over 핸들러
   */
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  };

  /**
   * Drop 핸들러
   */
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();

    const files = Array.from(e.dataTransfer.files);
    if (files.length > 1) {
      setError('한 번에 하나의 파일만 업로드할 수 있습니다');
      return;
    }

    const file = files[0];
    if (!file.type.startsWith('image/')) {
      setError('이미지 파일만 업로드 가능합니다');
      return;
    }

    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }

    setError(null);
    setSelectedFile(file);
    generatePreview(file);
  };
```

- [ ] **Step 6: Add clipboard paste handler**

컴포넌트 내부에 클립보드 붙여넣기 핸들러 추가:

```typescript
  /**
   * 클립보드 붙여넣기 핸들러
   */
  const handlePaste = (e: React.ClipboardEvent) => {
    const items = e.clipboardData.items;

    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      if (item.type.startsWith('image/')) {
        const file = item.getAsFile();
        if (file) {
          const validationError = validateFile(file);
          if (validationError) {
            setError(validationError);
            return;
          }

          setError(null);
          setSelectedFile(file);
          generatePreview(file);
          return;
        }
      }
    }

    setError('클립보드에 이미지가 없습니다');
  };

  // 컴포넌트 마운트 시 paste 이벤트 리스너 등록
  useEffect(() => {
    if (visible) {
      const handleGlobalPaste = (e: ClipboardEvent) => {
        handlePaste(e as any);
      };
      window.addEventListener('paste', handleGlobalPaste);
      return () => {
        window.removeEventListener('paste', handleGlobalPaste);
      };
    }
  }, [visible]);
```

- [ ] **Step 7: Add upload area UI with drag-drop support**

"업로드 영역 (구현 예정)" 부분을 실제 업로드 영역으로 교체:

```typescript
        {/* 업로드 영역 */}
        <div
          onDragOver={handleDragOver}
          onDrop={handleDrop}
          style={{
            border: '2px dashed #0972d3',
            borderRadius: '8px',
            padding: '1.5rem',
            textAlign: 'center',
            background: '#f8f9fa',
            cursor: 'pointer'
          }}
          onClick={() => {
            document.getElementById('logo-file-input')?.click();
          }}
        >
          <input
            id="logo-file-input"
            type="file"
            accept="image/png,image/jpeg,image/jpg,image/svg+xml"
            style={{ display: 'none' }}
            onChange={handleFileSelect}
          />
          <div style={{ fontWeight: 600, marginBottom: '0.5rem' }}>
            📁 이미지 선택 또는 드래그
          </div>
          <div style={{ fontSize: '0.85rem', color: '#999' }}>
            PNG, JPG, SVG (최대 2MB) | Ctrl+V로 붙여넣기
          </div>
        </div>
```

- [ ] **Step 8: Add Base64 encoding and upload function**

컴포넌트 내부에 Base64 인코딩 및 업로드 함수 추가:

```typescript
  /**
   * 파일을 Base64로 인코딩
   */
  const fileToBase64 = (file: File): Promise<string> => {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.readAsDataURL(file);
      reader.onload = () => resolve(reader.result as string);
      reader.onerror = (error) => reject(error);
    });
  };

  /**
   * 업로드 처리
   */
  const handleUpload = async () => {
    if (!selectedFile) return;

    setUploading(true);
    setError(null);

    try {
      const base64 = await fileToBase64(selectedFile);

      const result = await client.graphql({
        query: mutations.uploadCustomLogo,
        variables: {
          input: {
            base64Data: base64,
            filename: selectedFile.name,
            contentType: selectedFile.type
          }
        }
      });

      if (result.data.uploadCustomLogo.success) {
        onSuccess();
      } else {
        setError(result.data.uploadCustomLogo.message || '업로드에 실패했습니다');
      }
    } catch (err) {
      console.error('Upload error:', err);
      setError('업로드 중 오류가 발생했습니다');
    } finally {
      setUploading(false);
    }
  };
```

- [ ] **Step 9: Connect upload handler to button**

Footer의 "적용" 버튼 onClick을 handleUpload로 연결:

```typescript
            <Button
              variant="primary"
              onClick={handleUpload}
              disabled={!selectedFile || uploading}
            >
              {uploading ? '업로드 중...' : '적용'}
            </Button>
```

- [ ] **Step 10: Verify TypeScript compilation**

Run: `cd src/frontend/react-app && npm run build 2>&1 | grep -E "(error|Error|ERROR)" | head -10`
Expected: No errors

- [ ] **Step 11: Commit LogoUploadModal component**

```bash
git add src/frontend/react-app/src/components/logo-upload-modal.tsx
git commit -m "feat(frontend): Implement LogoUploadModal component

- Before/After logo preview grid
- File selection with validation (2MB, PNG/JPG/SVG)
- Drag & Drop support
- Clipboard paste support (Ctrl+V)
- Base64 encoding and GraphQL mutation
- Loading state with spinner
- Error handling with Alert

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 9: LogoRebrandingButton 컴포넌트 작성

**Files:**
- Create: `src/frontend/react-app/src/components/logo-rebranding-button.tsx`

- [ ] **Step 1: Create button component**

파일 `src/frontend/react-app/src/components/logo-rebranding-button.tsx` 생성:

```typescript
import React, { useState, useContext } from 'react';
import { Button } from '@cloudscape-design/components';
import { UserContext } from '../common/user-context';
import { UserRole } from '../common/types';
import LogoUploadModal from './logo-upload-modal';

export interface LogoRebrandingButtonProps {
  onLogoUpdated?: () => void;
}

export default function LogoRebrandingButton({
  onLogoUpdated
}: LogoRebrandingButtonProps) {
  const userContext = useContext(UserContext);
  const [modalVisible, setModalVisible] = useState(false);

  // Admin 권한 체크
  const isAdmin = userContext.userRoles.includes(UserRole.ADMIN);

  // Admin이 아니면 렌더링하지 않음
  if (!isAdmin) return null;

  return (
    <>
      <div style={{
        position: 'absolute',
        bottom: '1rem',
        left: '1rem'
      }}>
        <Button
          iconName="palette"
          variant="icon"
          onClick={() => setModalVisible(true)}
          ariaLabel="로고 변경"
        />
      </div>

      {modalVisible && (
        <LogoUploadModal
          visible={modalVisible}
          onDismiss={() => setModalVisible(false)}
          onSuccess={() => {
            setModalVisible(false);
            onLogoUpdated?.();
          }}
        />
      )}
    </>
  );
}
```

- [ ] **Step 2: Verify TypeScript compilation**

Run: `cd src/frontend/react-app && npm run build 2>&1 | grep -E "(error|Error|ERROR)" | head -10`
Expected: No errors

- [ ] **Step 3: Commit LogoRebrandingButton component**

```bash
git add src/frontend/react-app/src/components/logo-rebranding-button.tsx
git commit -m "feat(frontend): Implement LogoRebrandingButton component

- Circular icon button (36px) with palette icon
- Admin-only visibility check via UserContext
- Positioned absolute at navigation panel bottom-left
- Opens LogoUploadModal on click
- Callback support for logo update events

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 10: navigation-panel 수정

**Files:**
- Modify: `src/frontend/react-app/src/components/navigation-panel.tsx`

- [ ] **Step 1: Import LogoRebrandingButton**

파일 `src/frontend/react-app/src/components/navigation-panel.tsx`의 imports에 추가:

```typescript
import LogoRebrandingButton from './logo-rebranding-button';
```

- [ ] **Step 2: Wrap SideNavigation with relative positioning**

return 문의 SideNavigation을 div로 감싸기:

기존 코드:
```typescript
  return (
    <SideNavigation
      onFollow={onFollow}
      onChange={onChange}
      header={{ href: "/", text: CHATBOT_NAME }}
      items={items.map((value, idx) => {
        // ...
      })}
    />
  );
```

수정 후:
```typescript
  return (
    <div style={{ position: 'relative', height: '100%' }}>
      <SideNavigation
        onFollow={onFollow}
        onChange={onChange}
        header={{ href: "/", text: CHATBOT_NAME }}
        items={items.map((value, idx) => {
          if (value.type === "section") {
            const collapsed =
              navigationPanelState.collapsedSections?.[idx] === true;
            value.defaultExpanded = !collapsed;
          }

          return value;
        })}
      />
      <LogoRebrandingButton />
    </div>
  );
```

- [ ] **Step 3: Verify TypeScript compilation**

Run: `cd src/frontend/react-app && npm run build 2>&1 | grep -E "(error|Error|ERROR)" | head -10`
Expected: No errors

- [ ] **Step 4: Commit navigation-panel changes**

```bash
git add src/frontend/react-app/src/components/navigation-panel.tsx
git commit -m "feat(frontend): Add LogoRebrandingButton to navigation panel

- Wrap SideNavigation with relative positioning div
- Add LogoRebrandingButton at bottom of navigation panel
- Button only visible to Admin users

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 11: global-header 로고 로드 로직 수정

**Files:**
- Modify: `src/frontend/react-app/src/components/global-header.tsx`

- [ ] **Step 1: Add logo state management**

파일 `src/frontend/react-app/src/components/global-header.tsx`의 컴포넌트 상단에 상태 추가:

```typescript
export default function GlobalHeader() {
  const onFollow = useOnFollow();
  const [userName, setUserName] = useState<string | null>(null);
  const [theme, setTheme] = useState<Mode>(StorageHelper.getTheme());
  const { CHATBOT_NAME } = useTranslatedConstants();
  const { i18n, t } = useTranslation();

  // 로고 관련 상태 추가
  const [logoUrl, setLogoUrl] = useState('/images/default-logo.png');
  const [logoError, setLogoError] = useState(false);

  // ... 기존 코드
```

- [ ] **Step 2: Add logo load logic with custom logo attempt**

기존 useEffect 아래에 로고 로드 로직 추가:

```typescript
  useEffect(() => {
    // 커스텀 로고 시도 (timestamp로 캐시 우회)
    const customLogoUrl = `/branding/custom-logo.png?t=${Date.now()}`;
    setLogoUrl(customLogoUrl);
  }, []);
```

- [ ] **Step 3: Add error handler for logo fallback**

컴포넌트 내부에 에러 핸들러 추가:

```typescript
  /**
   * 로고 로드 실패 시 기본 로고로 폴백
   */
  const handleLogoError = () => {
    if (!logoError) {
      setLogoError(true);
      setLogoUrl('/images/default-logo.png');
    }
  };
```

- [ ] **Step 4: Update TopNavigation identity logo**

TopNavigation의 identity.logo 부분 수정:

기존 코드:
```typescript
<TopNavigation
  identity={{
    href: "/",
    logo: { src: "/images/default-logo.png", alt: { CHATBOT_NAME } + " Logo" },
  }}
  // ...
/>
```

수정 후:
```typescript
<TopNavigation
  identity={{
    href: "/",
    logo: {
      src: logoUrl,
      alt: CHATBOT_NAME + " Logo"
    },
  }}
  // ...
/>
```

TopNavigation의 logo는 직접 onError를 지원하지 않으므로, img 태그를 직접 사용하는 경우가 아니라면 대안 접근이 필요할 수 있습니다. Cloudscape Design의 TopNavigation이 logo에 img를 사용한다면, 다음과 같이 처리:

```typescript
<TopNavigation
  identity={{
    href: "/",
    logo: {
      src: logoUrl,
      alt: CHATBOT_NAME + " Logo",
      onLoad: undefined,
      onError: handleLogoError  // 만약 지원된다면
    },
  }}
  // ...
/>
```

만약 Cloudscape의 TopNavigation이 onError를 지원하지 않는다면, 커스텀 로고 로드 시도를 useEffect에서 Image 객체로 미리 검증하는 방식으로 변경:

```typescript
  useEffect(() => {
    const customLogoUrl = `/branding/custom-logo.png?t=${Date.now()}`;

    // 이미지 로드 가능 여부 확인
    const img = new Image();
    img.onload = () => {
      setLogoUrl(customLogoUrl);
    };
    img.onerror = () => {
      // 커스텀 로고 로드 실패, 기본 로고 유지
      setLogoUrl('/images/default-logo.png');
    };
    img.src = customLogoUrl;
  }, []);
```

- [ ] **Step 5: Verify TypeScript compilation**

Run: `cd src/frontend/react-app && npm run build 2>&1 | grep -E "(error|Error|ERROR)" | head -10`
Expected: No errors

- [ ] **Step 6: Commit global-header changes**

```bash
git add src/frontend/react-app/src/components/global-header.tsx
git commit -m "feat(frontend): Add custom logo load logic to global header

- Add logoUrl state with custom logo attempt
- Load /branding/custom-logo.png with timestamp cache-busting
- Fallback to default logo on load failure
- Update TopNavigation identity logo dynamically

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 12: 배포 및 통합 테스트

**Files:**
- N/A (deployment and manual testing)

- [ ] **Step 1: Build frontend**

Run: `cd /home/ubuntu/ax-on-mastery && npm run build`
Expected: BUILD SUCCESS

- [ ] **Step 2: Run Python tests**

Run: `python -m pytest tests/chatbot-api/test_branding.py -v`
Expected: All tests PASS

- [ ] **Step 3: Check deployment-state.json**

Run: `cat deployment-state.json`
Expected: `{ "withSagemaker": true }` 또는 `{ "withSagemaker": false }`

- [ ] **Step 4: Deploy to AWS (user must confirm)**

이 단계는 사용자 확인 후 수동으로 실행:

If withSagemaker is true:
```bash
npm run deploy:with-sagemaker
```

If withSagemaker is false:
```bash
npm run deploy
```

Expected: CDK 배포 성공, CloudFormation 스택 업데이트 완료

- [ ] **Step 5: Manual testing - Admin user sees icon**

수동 테스트:
1. Admin 사용자로 로그인
2. 네비게이션 패널 하단 왼쪽에 palette 아이콘 표시 확인
3. 아이콘 클릭 시 "로고 이미지 변경" 모달 열림 확인

- [ ] **Step 6: Manual testing - Non-admin user does not see icon**

수동 테스트:
1. Developer 또는 Workspace Manager 권한 사용자로 로그인
2. 네비게이션 패널 하단에 아이콘 없음 확인

- [ ] **Step 7: Manual testing - Upload PNG image**

수동 테스트:
1. Admin 사용자로 palette 아이콘 클릭
2. 모달에서 PNG 이미지 선택 (파일 선택 또는 드래그 앤 드롭)
3. Before/After 미리보기에 이미지 표시 확인
4. "적용" 버튼 클릭
5. "로고가 성공적으로 변경되었습니다" 메시지 확인
6. 헤더 로고가 새 이미지로 즉시 변경 확인
7. 브라우저 새로고침 후에도 새 로고 유지 확인

- [ ] **Step 8: Manual testing - File validation errors**

수동 테스트:
1. 2MB 초과 파일 업로드 시도 → "파일 크기는 2MB 이하여야 합니다" 에러
2. PDF 파일 업로드 시도 → "PNG, JPG, JPEG, SVG 파일만 업로드 가능합니다" 에러
3. 여러 파일 동시 드롭 → "한 번에 하나의 파일만 업로드할 수 있습니다" 에러

- [ ] **Step 9: Manual testing - Clipboard paste**

수동 테스트:
1. 스크린샷을 캡처하여 클립보드에 복사
2. 모달이 열린 상태에서 Ctrl+V (Windows/Linux) 또는 Cmd+V (Mac)
3. 클립보드 이미지가 미리보기에 표시되는지 확인

- [ ] **Step 10: Verify S3 object exists**

Run: `aws s3 ls s3://<website-bucket-name>/branding/`
Expected: `custom-logo.png` 파일 존재

- [ ] **Step 11: Verify CloudFront invalidation**

Run: `aws cloudfront list-invalidations --distribution-id <distribution-id> --query "InvalidationList.Items[0]"`
Expected: 최근 생성된 invalidation 존재

- [ ] **Step 12: Create final commit for documentation**

```bash
git add docs/superpowers/plans/2026-03-30-logo-rebranding.md
git commit -m "docs: Logo rebranding implementation plan completed

All tasks completed:
- GraphQL schema extended
- Lambda resolver implemented with tests
- CDK infrastructure configured
- Frontend components created
- Integration tested successfully

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Self-Review Checklist

### Spec Coverage
- [x] GraphQL Schema 확장 → Task 1
- [x] Lambda Resolver (Admin 권한, Base64, 검증, S3, CloudFront) → Task 2-3
- [x] API Handler 라우팅 → Task 4
- [x] CDK 인프라 (IAM, 환경변수) → Task 5-6
- [x] 프론트엔드 GraphQL types/mutations → Task 7
- [x] LogoUploadModal (Before/After, 검증, 드래그, 붙여넣기) → Task 8
- [x] LogoRebrandingButton (Admin only, 아이콘) → Task 9
- [x] navigation-panel 수정 → Task 10
- [x] global-header 로고 로드 → Task 11
- [x] 통합 테스트 및 배포 → Task 12

### Placeholder Scan
- [x] No "TBD", "TODO", "implement later"
- [x] All code steps include actual code
- [x] All test steps include actual test code
- [x] All commands include expected output
- [x] No "add validation" without specifying what validation
- [x] No "similar to Task N" without showing code

### Type Consistency
- [x] `UploadCustomLogoInput` - consistent across GraphQL schema, TypeScript types
- [x] `UploadCustomLogoResult` - consistent across GraphQL schema, TypeScript types
- [x] `uploadCustomLogo` - consistent function name across resolver, mutation
- [x] `base64Data`, `filename`, `contentType` - consistent field names
- [x] `success`, `message`, `logoUrl` - consistent return field names

---

## Execution Complete

Plan saved to `docs/superpowers/plans/2026-03-30-logo-rebranding.md`.

**Two execution options:**

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**
