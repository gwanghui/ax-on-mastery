---
name: Logo Rebranding Feature
description: Admin users can update the site logo via a UI button that uploads custom images to S3 with CloudFront cache invalidation
type: feature-design
date: 2026-03-30
status: approved
---

# Logo Rebranding Feature Design

## 1. 시스템 개요 및 목표

### 목표
Admin 권한 사용자가 프론트엔드 UI 왼쪽 네비게이션 패널 하단의 작은 아이콘을 통해 사이트 로고를 변경할 수 있는 기능을 제공합니다.

### 선택된 사양

**UI 배치:**
- 아이콘 위치: 네비게이션 패널 하단 왼쪽에 작은 원형 아이콘 (36px)
- 아이콘 디자인: 🎨 이모지 또는 paint palette 아이콘
- 표시 조건: Admin 권한 사용자에게만 표시

**모달 디자인:**
- Before/After 미리보기 중심 레이아웃
- 2열 그리드: 현재 로고 | 새 로고 미리보기
- 간결한 업로드 영역 (파일 선택/드래그/붙여넣기)

**업로드 방식:**
- GraphQL Mutation + Lambda 직접 업로드
- Base64 인코딩 방식
- 단일 요청으로 완료

**저장 및 배포:**
- S3 고정 경로: `/branding/custom-logo.png`
- CloudFront 캐시 무효화 자동 트리거
- 사용자는 브라우저 새로고침으로 새 로고 확인

### 기능 범위

**지원 기능:**
- 이미지 파일 선택 (클릭)
- Drag & Drop 지원
- 클립보드 이미지 붙여넣기 (Ctrl+V / Cmd+V)
- 업로드 전 클라이언트 미리보기
- Admin 권한 검증 (클라이언트 및 서버)
- CloudFront 캐시 자동 무효화
- 실시간 로고 업데이트 (timestamp 쿼리 파라미터)

**제약 사항:**
- 파일 크기 제한: 2MB
- 지원 형식: PNG, JPG, JPEG, SVG
- Lambda payload 제한: 6MB (Base64 인코딩 고려 시 ~4.5MB 실제 파일)
- Admin 그룹 사용자만 접근 가능

**제외 범위:**
- 로고 변경 이력 관리
- 롤백 기능
- 다중 로고 관리 (다크 모드용 별도 로고 등)
- 이미지 편집 기능 (크롭, 리사이즈)

---

## 2. 아키텍처 및 컴포넌트

### 프론트엔드 컴포넌트

#### 2.1. LogoRebrandingButton
**파일:** `src/frontend/react-app/src/components/logo-rebranding-button.tsx`

**책임:**
- 네비게이션 패널 하단에 렌더링되는 원형 아이콘 버튼 (36px)
- Admin 권한 체크 (`UserContext`에서 `UserRole.ADMIN` 확인)
- 클릭 시 `LogoUploadModal` 표시

**Props:**
```typescript
interface LogoRebrandingButtonProps {
  onLogoUpdated?: () => void; // 로고 업데이트 성공 시 콜백
}
```

**상태:**
- `modalVisible: boolean` - 모달 표시 여부

**주요 로직:**
```typescript
const userContext = useContext(UserContext);
const isAdmin = userContext.userRoles.includes(UserRole.ADMIN);

if (!isAdmin) return null;

return (
  <div style={{ position: 'absolute', bottom: '1rem', left: '1rem' }}>
    <Button
      iconName="palette"
      variant="icon"
      onClick={() => setModalVisible(true)}
      ariaLabel="로고 변경"
    />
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
  </div>
);
```

#### 2.2. LogoUploadModal
**파일:** `src/frontend/react-app/src/components/logo-upload-modal.tsx`

**책임:**
- Cloudscape Design Modal 컴포넌트 사용
- Before/After 이미지 미리보기
- 파일 선택, Drag & Drop, 클립보드 붙여넣기 지원
- 파일 검증 (형식, 크기)
- Base64 인코딩 및 GraphQL mutation 호출
- 업로드 진행 상태 표시
- 성공/실패 메시지 표시

**Props:**
```typescript
interface LogoUploadModalProps {
  visible: boolean;
  onDismiss: () => void;
  onSuccess: () => void;
}
```

**상태:**
```typescript
const [selectedFile, setSelectedFile] = useState<File | null>(null);
const [previewUrl, setPreviewUrl] = useState<string | null>(null);
const [uploading, setUploading] = useState(false);
const [error, setError] = useState<string | null>(null);
```

**주요 로직:**
- 파일 선택 핸들러
- Drag & Drop 핸들러 (`onDragOver`, `onDrop`)
- 클립보드 붙여넣기 핸들러 (`onPaste`)
- 파일 검증 함수:
  ```typescript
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
- Base64 인코딩 및 업로드:
  ```typescript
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
      setError('업로드 중 오류가 발생했습니다');
    } finally {
      setUploading(false);
    }
  };
  ```

#### 2.3. navigation-panel.tsx 수정
**파일:** `src/frontend/react-app/src/components/navigation-panel.tsx`

**변경 사항:**
- `LogoRebrandingButton`을 네비게이션 하단에 추가
- SideNavigation 컴포넌트를 감싸는 div에 relative positioning 추가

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

#### 2.4. global-header.tsx 수정
**파일:** `src/frontend/react-app/src/components/global-header.tsx`

**변경 사항:**
- 커스텀 로고 경로 우선 확인
- 폴백 로직 추가

```typescript
const [logoUrl, setLogoUrl] = useState('/images/default-logo.png');
const [logoError, setLogoError] = useState(false);

useEffect(() => {
  // 커스텀 로고 시도 (timestamp로 캐시 우회)
  const customLogoUrl = `/branding/custom-logo.png?t=${Date.now()}`;
  setLogoUrl(customLogoUrl);
}, []);

const handleLogoError = () => {
  if (!logoError) {
    setLogoError(true);
    setLogoUrl('/images/default-logo.png');
  }
};

// TopNavigation에서
<TopNavigation
  identity={{
    href: "/",
    logo: {
      src: logoUrl,
      alt: CHATBOT_NAME + " Logo",
      onError: handleLogoError
    },
  }}
  // ... rest
/>
```

### 백엔드 컴포넌트

#### 2.5. GraphQL Schema 확장
**파일:** `src/lambda/chatbot-api/schema.graphql`

**추가 내용:**
```graphql
type Mutation {
  # 기존 mutations...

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

#### 2.6. Lambda Resolver
**파일:** `src/lambda/chatbot-api/functions/api-handler/routes/branding.py` (신규)

**책임:**
- GraphQL mutation resolver
- Admin 그룹 권한 검증
- Base64 디코딩
- 이미지 검증
- S3 업로드
- CloudFront 캐시 무효화
- 에러 처리 및 로깅

**주요 함수:**

```python
import base64
import os
import re
import time
from typing import Dict, Any
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler import AppSyncResolver
import boto3
from botocore.exceptions import ClientError

logger = Logger()
tracer = Tracer()
resolver = AppSyncResolver()

s3_client = boto3.client('s3')
cloudfront_client = boto3.client('cloudfront')

WEBSITE_BUCKET = os.environ['WEBSITE_BUCKET_NAME']
CLOUDFRONT_DISTRIBUTION_ID = os.environ['CLOUDFRONT_DISTRIBUTION_ID']
LOGO_PATH = 'branding/custom-logo.png'

@resolver.resolver(field_name="uploadCustomLogo")
@tracer.capture_method
def upload_custom_logo(input: Dict[str, Any], identity: Dict[str, Any]) -> Dict[str, Any]:
    """
    커스텀 로고 업로드 처리

    Args:
        input: UploadCustomLogoInput (base64Data, filename, contentType)
        identity: Cognito identity 정보

    Returns:
        UploadCustomLogoResult
    """
    try:
        # Admin 권한 검증
        groups = identity.get('groups', [])
        if 'admin' not in groups:
            logger.warning(f"Unauthorized logo upload attempt by user: {identity.get('sub')}")
            return {
                'success': False,
                'message': '관리자 권한이 필요합니다',
                'logoUrl': None
            }

        user_id = identity.get('sub')
        logger.info(f"Logo upload started by user: {user_id}")

        # Input 추출
        base64_data = input['base64Data']
        filename = input['filename']
        content_type = input['contentType']

        # Base64 디코딩
        # data:image/png;base64,... 형식 처리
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


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def lambda_handler(event, context):
    return resolver.resolve(event, context)
```

#### 2.7. API Handler 라우팅 수정
**파일:** `src/lambda/chatbot-api/functions/api-handler/index.py`

**변경 사항:**
```python
from routes import branding

# ... 기존 imports

# AppSyncResolver에 branding 라우트 추가
resolver.include_router(branding.resolver)
```

#### 2.8. CDK 인프라 수정
**파일:** `lib/chatbot-api/index.ts`

**변경 사항:**
```typescript
// API Handler Lambda 함수에 환경변수 추가
apiHandler.addEnvironment('WEBSITE_BUCKET_NAME', props.websiteBucket.bucketName);
apiHandler.addEnvironment('CLOUDFRONT_DISTRIBUTION_ID', props.distribution.distributionId);

// S3 쓰기 권한 부여
props.websiteBucket.grantPut(apiHandler, 'branding/*');

// CloudFront 캐시 무효화 권한 부여
apiHandler.addToRolePolicy(new iam.PolicyStatement({
  effect: iam.Effect.ALLOW,
  actions: ['cloudfront:CreateInvalidation'],
  resources: [
    `arn:aws:cloudfront::${cdk.Aws.ACCOUNT_ID}:distribution/${props.distribution.distributionId}`
  ]
}));
```

**Props 인터페이스 확장:**
```typescript
export interface ChatBotApiProps {
  // ... 기존 props
  websiteBucket: s3.IBucket;
  distribution: cf.IDistribution;
}
```

#### 2.9. User Interface Stack 수정
**파일:** `lib/user-interface/index.ts`

**변경 사항:**
```typescript
// ChatBotApi 생성 시 websiteBucket, distribution 전달
const api = new ChatBotApi(this, 'ChatBotApi', {
  // ... 기존 props
  websiteBucket: websiteBucket,
  distribution: this.cloudFrontDistribution
});
```

### 의존성 및 라이브러리

**프론트엔드:**
- 기존 `@cloudscape-design/components` 사용
- 기존 `aws-amplify` GraphQL client 사용
- 추가 설치 불필요

**백엔드:**
- 기존 `aws-lambda-powertools` 사용
- 기존 `boto3` 사용
- 추가 설치 불필요

---

## 3. 데이터 플로우

### 3.1. 업로드 플로우

```
[사용자] → [아이콘 클릭] → [모달 열림] → [이미지 선택] → [미리보기]
    ↓
[적용 버튼] → [Base64 인코딩] → [GraphQL Mutation]
    ↓
[AppSync] → [Cognito 검증] → [Lambda Resolver]
    ↓
[권한 검증] → [Base64 디코딩] → [이미지 검증] → [S3 업로드]
    ↓
[CloudFront 캐시 무효화] → [응답 반환]
    ↓
[모달 닫힌] → [헤더 로고 갱신] → [성공 메시지]
```

**상세 단계:**

1. **사용자 동작 → 모달 표시**
   - Admin 사용자가 네비게이션 하단 아이콘 클릭
   - `LogoRebrandingButton`이 `modalVisible` 상태를 `true`로 설정
   - `LogoUploadModal` 컴포넌트 렌더링
   - 현재 로고 표시 (`/branding/custom-logo.png` 또는 기본 로고)

2. **이미지 선택**
   - **파일 선택**: `<input type="file" />` 클릭
   - **Drag & Drop**: 모달 업로드 영역에 파일 드롭
   - **클립보드 붙여넣기**: 모달에 포커스 후 Ctrl+V / Cmd+V

   클라이언트 측 검증:
   ```typescript
   - 파일 크기: ≤ 2MB
   - MIME 타입: image/png, image/jpeg, image/jpg, image/svg+xml
   - 검증 실패 시: 에러 메시지 표시, 업로드 차단
   ```

3. **미리보기 표시**
   - `FileReader.readAsDataURL()`로 이미지를 Data URL로 변환
   - "새 로고 미리보기" 영역에 표시
   - "적용" 버튼 활성화

4. **업로드 요청**
   - 사용자가 "적용" 버튼 클릭
   - 로딩 상태 표시: Spinner + 버튼 비활성화
   - 이미지를 Base64로 인코딩:
     ```typescript
     const fileToBase64 = (file: File): Promise<string> => {
       return new Promise((resolve, reject) => {
         const reader = new FileReader();
         reader.readAsDataURL(file);
         reader.onload = () => resolve(reader.result as string);
         reader.onerror = (error) => reject(error);
       });
     };
     ```
   - GraphQL mutation 호출:
     ```typescript
     const result = await client.graphql({
       query: mutations.uploadCustomLogo,
       variables: {
         input: {
           base64Data: base64String, // "data:image/png;base64,..."
           filename: selectedFile.name,
           contentType: selectedFile.type
         }
       }
     });
     ```

5. **Lambda 처리**
   - **AppSync**: Cognito token 자동 검증
   - **Lambda Resolver 실행**:
     a. Admin 그룹 확인:
        ```python
        groups = identity.get('groups', [])
        if 'admin' not in groups:
            return {'success': False, 'message': '관리자 권한이 필요합니다'}
        ```
     b. Base64 디코딩:
        ```python
        # "data:image/png;base64," 프리픽스 제거
        if ',' in base64_data:
            base64_data = base64_data.split(',')[1]
        image_data = base64.b64decode(base64_data)
        ```
     c. 이미지 검증:
        - 파일 크기 재확인 (≤ 2MB)
        - 매직 넘버 확인 (PNG: `\x89PNG`, JPEG: `\xff\xd8\xff`, SVG: `<?xml`)
     d. S3 업로드:
        ```python
        s3_client.put_object(
            Bucket=WEBSITE_BUCKET,
            Key='branding/custom-logo.png',
            Body=image_data,
            ContentType=content_type,
            CacheControl='max-age=300',
            Metadata={
                'uploaded-by': user_id,
                'uploaded-at': str(int(time.time())),
                'original-filename': filename
            }
        )
        ```
     e. CloudFront 캐시 무효화:
        ```python
        cloudfront_client.create_invalidation(
            DistributionId=CLOUDFRONT_DISTRIBUTION_ID,
            InvalidationBatch={
                'Paths': {'Quantity': 1, 'Items': ['/branding/custom-logo.png']},
                'CallerReference': f'logo-upload-{int(time.time())}'
            }
        )
        ```

6. **응답 처리**
   - **성공 시**:
     - GraphQL 응답: `{success: true, message: "로고가 성공적으로 변경되었습니다", logoUrl: "/branding/custom-logo.png"}`
     - 프론트엔드:
       - 성공 메시지 표시 (Flashbar)
       - 모달 닫기
       - 헤더 로고 즉시 업데이트:
         ```typescript
         setLogoUrl(`/branding/custom-logo.png?t=${Date.now()}`);
         ```
       - timestamp 쿼리 파라미터로 브라우저 캐시 우회

   - **실패 시**:
     - GraphQL 응답: `{success: false, message: "구체적인 에러 메시지"}`
     - 프론트엔드:
       - 에러 메시지 표시 (Flashbar)
       - 모달은 열린 상태 유지
       - 재시도 가능

### 3.2. 로고 로드 플로우

```
[앱 시작] → [global-header 마운트] → [커스텀 로고 시도]
    ↓
[/branding/custom-logo.png?t=timestamp] → [CloudFront]
    ↓
    ├─ [로드 성공] → [커스텀 로고 표시]
    └─ [404 Not Found] → [img.onError] → [기본 로고로 폴백]
```

**상세 로직:**

1. **앱 시작 시**
   ```typescript
   const [logoUrl, setLogoUrl] = useState('/images/default-logo.png');
   const [logoError, setLogoError] = useState(false);

   useEffect(() => {
     // 커스텀 로고 시도 (timestamp로 캐시 우회)
     const customLogoUrl = `/branding/custom-logo.png?t=${Date.now()}`;
     setLogoUrl(customLogoUrl);
   }, []);
   ```

2. **폴백 처리**
   ```typescript
   const handleLogoError = () => {
     if (!logoError) {
       setLogoError(true);
       setLogoUrl('/images/default-logo.png');
     }
   };

   // JSX
   <img
     src={logoUrl}
     alt={CHATBOT_NAME + " Logo"}
     onError={handleLogoError}
   />
   ```

3. **캐시 무효화 후**
   - CloudFront는 `/branding/custom-logo.png` 경로에 대한 캐시를 무효화
   - 무효화 완료 시간: 일반적으로 5~15분
   - 사용자가 브라우저 새로고침 시 새 로고 즉시 확인 가능
   - timestamp 쿼리 파라미터 덕분에 브라우저 캐시도 우회

---

## 4. 에러 처리 및 검증

### 4.1. 클라이언트 측 검증

**파일 선택 시:**
```typescript
const validateFile = (file: File): string | null => {
  // 파일 크기 검증
  const maxSize = 2 * 1024 * 1024; // 2MB
  if (file.size > maxSize) {
    return '파일 크기는 2MB 이하여야 합니다';
  }

  // 파일 형식 검증
  const allowedTypes = ['image/png', 'image/jpeg', 'image/jpg', 'image/svg+xml'];
  if (!allowedTypes.includes(file.type)) {
    return 'PNG, JPG, JPEG, SVG 파일만 업로드 가능합니다';
  }

  return null; // 검증 통과
};
```

**Drag & Drop:**
```typescript
const handleDrop = (e: React.DragEvent) => {
  e.preventDefault();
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

  setSelectedFile(file);
  generatePreview(file);
};
```

**클립보드 붙여넣기:**
```typescript
const handlePaste = async (e: React.ClipboardEvent) => {
  const items = e.clipboardData.items;

  for (const item of items) {
    if (item.type.startsWith('image/')) {
      const file = item.getAsFile();
      if (file) {
        const validationError = validateFile(file);
        if (validationError) {
          setError(validationError);
          return;
        }

        setSelectedFile(file);
        generatePreview(file);
        return;
      }
    }
  }

  setError('클립보드에 이미지가 없습니다');
};
```

**에러 메시지 정리:**
| 상황 | 에러 메시지 |
|------|------------|
| 파일 크기 초과 (> 2MB) | "파일 크기는 2MB 이하여야 합니다" |
| 잘못된 형식 | "PNG, JPG, JPEG, SVG 파일만 업로드 가능합니다" |
| 여러 파일 드롭 | "한 번에 하나의 파일만 업로드할 수 있습니다" |
| 비이미지 파일 드롭 | "이미지 파일만 업로드 가능합니다" |
| 클립보드에 이미지 없음 | "클립보드에 이미지가 없습니다" |
| 파일 읽기 실패 | "파일을 읽을 수 없습니다. 다시 시도해 주세요" |

### 4.2. 서버 측 검증

**권한 검증:**
```python
groups = identity.get('groups', [])
if 'admin' not in groups:
    logger.warning(f"Unauthorized upload attempt by user: {identity.get('sub')}")
    return {
        'success': False,
        'message': '관리자 권한이 필요합니다',
        'logoUrl': None
    }
```

**데이터 검증:**
```python
# Base64 디코딩
try:
    if ',' in base64_data:
        base64_data = base64_data.split(',')[1]
    image_data = base64.b64decode(base64_data)
except Exception as e:
    logger.error(f"Base64 decode failed: {str(e)}")
    return {
        'success': False,
        'message': '잘못된 이미지 데이터입니다',
        'logoUrl': None
    }

# 파일 크기 재확인
image_size = len(image_data)
max_size = 2 * 1024 * 1024  # 2MB
if image_size > max_size:
    logger.warning(f"Image size too large: {image_size} bytes")
    return {
        'success': False,
        'message': '파일 크기는 2MB 이하여야 합니다',
        'logoUrl': None
    }

# 매직 넘버 검증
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
    logger.warning(f"Magic bytes mismatch for {content_type}")
    return {
        'success': False,
        'message': '이미지 파일이 손상되었거나 형식이 일치하지 않습니다',
        'logoUrl': None
    }
```

**S3 업로드 에러:**
```python
try:
    s3_client.put_object(...)
except ClientError as e:
    error_code = e.response['Error']['Code']
    logger.error(f"S3 upload failed: {error_code} - {str(e)}")

    if error_code == 'AccessDenied':
        return {
            'success': False,
            'message': '파일 업로드 권한이 없습니다',
            'logoUrl': None
        }
    else:
        return {
            'success': False,
            'message': '파일 업로드에 실패했습니다. 다시 시도해 주세요',
            'logoUrl': None
        }
```

**CloudFront 캐시 무효화 에러:**
```python
try:
    cloudfront_client.create_invalidation(...)
except ClientError as e:
    # 캐시 무효화 실패는 경고로 처리 (업로드는 성공)
    logger.warning(f"CloudFront invalidation failed: {str(e)}")
    return {
        'success': True,
        'message': '로고가 업로드되었으나 캐시 갱신이 지연될 수 있습니다',
        'logoUrl': f'/{LOGO_PATH}'
    }
```

**서버 측 에러 메시지 정리:**
| 상황 | HTTP Status | 에러 메시지 |
|------|------------|------------|
| Admin 그룹 미포함 | 200 (GraphQL) | "관리자 권한이 필요합니다" |
| 인증 실패 | 401 | (AppSync 자동 처리) |
| Base64 디코딩 실패 | 200 | "잘못된 이미지 데이터입니다" |
| 이미지 형식 불일치 | 200 | "지원하지 않는 이미지 형식입니다" |
| 파일 크기 초과 | 200 | "파일 크기는 2MB 이하여야 합니다" |
| 손상된 이미지 | 200 | "이미지 파일이 손상되었거나 형식이 일치하지 않습니다" |
| S3 업로드 실패 (권한) | 200 | "파일 업로드 권한이 없습니다" |
| S3 업로드 실패 (기타) | 200 | "파일 업로드에 실패했습니다. 다시 시도해 주세요" |
| CloudFront 무효화 실패 | 200 | "로고가 업로드되었으나 캐시 갱신이 지연될 수 있습니다" (경고) |

### 4.3. 사용자 피드백

**Flashbar 메시지:**
```typescript
// 성공
<Flashbar
  items={[{
    type: 'success',
    content: '로고가 성공적으로 변경되었습니다. 새로고침하면 적용됩니다.',
    dismissible: true
  }]}
/>

// 에러
<Flashbar
  items={[{
    type: 'error',
    content: errorMessage,
    dismissible: true
  }]}
/>

// 경고 (캐시 무효화 지연)
<Flashbar
  items={[{
    type: 'warning',
    content: '로고가 업로드되었으나 캐시 갱신이 지연될 수 있습니다.',
    dismissible: true
  }]}
/>
```

**로딩 상태:**
```typescript
{uploading && (
  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
    <Spinner size="normal" />
    <span>업로드 중...</span>
  </div>
)}

<Button
  variant="primary"
  onClick={handleUpload}
  disabled={!selectedFile || uploading}
>
  {uploading ? '업로드 중...' : '적용'}
</Button>
```

### 4.4. 로깅 전략

**Lambda CloudWatch Logs:**
```python
# 업로드 시도
logger.info(f"Logo upload started by user: {user_id}")

# 파일 메타데이터
logger.info(f"File metadata - size: {image_size} bytes, type: {content_type}, name: {filename}")

# S3 업로드 성공
logger.info(f"Logo uploaded to S3: s3://{WEBSITE_BUCKET}/{LOGO_PATH}")

# CloudFront 무효화 성공
logger.info(f"CloudFront invalidation created: {invalidation_id}")

# 경고
logger.warning(f"Unauthorized upload attempt by user: {user_id}")
logger.warning(f"Image size too large: {image_size} bytes")
logger.warning(f"CloudFront invalidation failed: {str(e)}")

# 에러
logger.error(f"Base64 decode failed: {str(e)}")
logger.error(f"S3 upload failed: {str(e)}")
logger.error(f"Unexpected error in uploadCustomLogo: {str(e)}", exc_info=True)
```

**로그 구조:**
```json
{
  "level": "INFO",
  "timestamp": "2026-03-30T12:34:56.789Z",
  "message": "Logo upload started by user: abc-123-def",
  "service": "chatbot-api",
  "function": "uploadCustomLogo",
  "user_id": "abc-123-def",
  "request_id": "xyz-789-uvw"
}
```

---

## 5. 테스팅 전략

### 5.1. 단위 테스트

#### 프론트엔드 컴포넌트 테스트
**파일:** `tests/frontend/components/test-logo-rebranding-button.tsx`

```typescript
import { render, screen } from '@testing-library/react';
import { UserContext } from '../../../src/common/user-context';
import { UserRole } from '../../../src/common/types';
import LogoRebrandingButton from '../../../src/components/logo-rebranding-button';

describe('LogoRebrandingButton', () => {
  it('should render button for admin users', () => {
    const adminContext = {
      userRoles: [UserRole.ADMIN],
      userEmail: 'admin@example.com'
    };

    render(
      <UserContext.Provider value={adminContext}>
        <LogoRebrandingButton />
      </UserContext.Provider>
    );

    expect(screen.getByLabelText('로고 변경')).toBeInTheDocument();
  });

  it('should not render button for non-admin users', () => {
    const userContext = {
      userRoles: [UserRole.DEVELOPER],
      userEmail: 'dev@example.com'
    };

    const { container } = render(
      <UserContext.Provider value={userContext}>
        <LogoRebrandingButton />
      </UserContext.Provider>
    );

    expect(container.firstChild).toBeNull();
  });

  it('should open modal on button click', () => {
    const adminContext = {
      userRoles: [UserRole.ADMIN],
      userEmail: 'admin@example.com'
    };

    render(
      <UserContext.Provider value={adminContext}>
        <LogoRebrandingButton />
      </UserContext.Provider>
    );

    const button = screen.getByLabelText('로고 변경');
    fireEvent.click(button);

    expect(screen.getByText('로고 이미지 변경')).toBeInTheDocument();
  });
});
```

**파일:** `tests/frontend/components/test-logo-upload-modal.tsx`

```typescript
describe('LogoUploadModal', () => {
  it('should validate file size', () => {
    // 2MB 초과 파일 테스트
    const largeFile = new File(['x'.repeat(3 * 1024 * 1024)], 'large.png', { type: 'image/png' });
    // ... 검증 로직 테스트
  });

  it('should validate file type', () => {
    // PDF 파일 테스트
    const pdfFile = new File(['content'], 'doc.pdf', { type: 'application/pdf' });
    // ... 검증 로직 테스트
  });

  it('should encode file to base64', async () => {
    // Base64 인코딩 테스트
  });

  it('should call GraphQL mutation on upload', async () => {
    // GraphQL mutation mock 및 호출 테스트
  });
});
```

#### Lambda Resolver 테스트
**파일:** `tests/chatbot-api/test_branding.py`

```python
import pytest
import base64
from unittest.mock import Mock, patch
from routes.branding import upload_custom_logo

@pytest.fixture
def mock_s3_client():
    with patch('routes.branding.s3_client') as mock:
        yield mock

@pytest.fixture
def mock_cloudfront_client():
    with patch('routes.branding.cloudfront_client') as mock:
        yield mock

def test_upload_custom_logo_admin_success(mock_s3_client, mock_cloudfront_client):
    """Admin 사용자가 유효한 이미지를 업로드하면 성공"""
    # PNG 이미지 (1x1 픽셀)
    png_data = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR...'
    base64_data = base64.b64encode(png_data).decode('utf-8')

    input_data = {
        'base64Data': f'data:image/png;base64,{base64_data}',
        'filename': 'test-logo.png',
        'contentType': 'image/png'
    }

    identity = {
        'sub': 'user-123',
        'groups': ['admin']
    }

    mock_s3_client.put_object.return_value = {}
    mock_cloudfront_client.create_invalidation.return_value = {'Invalidation': {'Id': 'inv-123'}}

    result = upload_custom_logo(input_data, identity)

    assert result['success'] is True
    assert result['logoUrl'] == '/branding/custom-logo.png'
    mock_s3_client.put_object.assert_called_once()
    mock_cloudfront_client.create_invalidation.assert_called_once()

def test_upload_custom_logo_non_admin_denied():
    """Admin이 아닌 사용자는 업로드 거부"""
    input_data = {'base64Data': '...', 'filename': 'test.png', 'contentType': 'image/png'}
    identity = {'sub': 'user-123', 'groups': ['developer']}

    result = upload_custom_logo(input_data, identity)

    assert result['success'] is False
    assert '관리자 권한' in result['message']

def test_upload_custom_logo_invalid_base64():
    """잘못된 Base64 데이터는 거부"""
    input_data = {
        'base64Data': 'invalid-base64!!!',
        'filename': 'test.png',
        'contentType': 'image/png'
    }
    identity = {'sub': 'user-123', 'groups': ['admin']}

    result = upload_custom_logo(input_data, identity)

    assert result['success'] is False
    assert '잘못된 이미지' in result['message']

def test_upload_custom_logo_file_too_large():
    """2MB 초과 파일은 거부"""
    large_data = b'x' * (3 * 1024 * 1024)  # 3MB
    base64_data = base64.b64encode(large_data).decode('utf-8')

    input_data = {
        'base64Data': base64_data,
        'filename': 'large.png',
        'contentType': 'image/png'
    }
    identity = {'sub': 'user-123', 'groups': ['admin']}

    result = upload_custom_logo(input_data, identity)

    assert result['success'] is False
    assert '2MB 이하' in result['message']

def test_upload_custom_logo_invalid_magic_bytes():
    """매직 넘버가 일치하지 않는 파일은 거부"""
    fake_png = b'FAKE_IMAGE_DATA'
    base64_data = base64.b64encode(fake_png).decode('utf-8')

    input_data = {
        'base64Data': base64_data,
        'filename': 'fake.png',
        'contentType': 'image/png'
    }
    identity = {'sub': 'user-123', 'groups': ['admin']}

    result = upload_custom_logo(input_data, identity)

    assert result['success'] is False
    assert '손상되었거나' in result['message']

def test_upload_custom_logo_s3_failure(mock_s3_client, mock_cloudfront_client):
    """S3 업로드 실패 시 에러 반환"""
    png_data = b'\x89PNG\r\n\x1a\n...'
    base64_data = base64.b64encode(png_data).decode('utf-8')

    input_data = {
        'base64Data': f'data:image/png;base64,{base64_data}',
        'filename': 'test.png',
        'contentType': 'image/png'
    }
    identity = {'sub': 'user-123', 'groups': ['admin']}

    from botocore.exceptions import ClientError
    mock_s3_client.put_object.side_effect = ClientError(
        {'Error': {'Code': 'AccessDenied'}},
        'PutObject'
    )

    result = upload_custom_logo(input_data, identity)

    assert result['success'] is False
    assert '업로드에 실패' in result['message']

def test_upload_custom_logo_cloudfront_failure_warning(mock_s3_client, mock_cloudfront_client):
    """CloudFront 무효화 실패는 경고로 처리"""
    png_data = b'\x89PNG\r\n\x1a\n...'
    base64_data = base64.b64encode(png_data).decode('utf-8')

    input_data = {
        'base64Data': f'data:image/png;base64,{base64_data}',
        'filename': 'test.png',
        'contentType': 'image/png'
    }
    identity = {'sub': 'user-123', 'groups': ['admin']}

    mock_s3_client.put_object.return_value = {}

    from botocore.exceptions import ClientError
    mock_cloudfront_client.create_invalidation.side_effect = ClientError(
        {'Error': {'Code': 'InvalidArgument'}},
        'CreateInvalidation'
    )

    result = upload_custom_logo(input_data, identity)

    assert result['success'] is True  # 업로드는 성공
    assert '캐시 갱신이 지연' in result['message']
```

### 5.2. 통합 테스트

**파일:** `integtests/test_logo_upload_integration.py`

```python
import pytest
import base64
import boto3
from aws_amplify import Amplify, GraphQL

@pytest.mark.integration
def test_logo_upload_e2e():
    """E2E 로고 업로드 테스트"""
    # 1. Admin 사용자로 로그인
    # 2. GraphQL mutation 호출
    # 3. S3에 파일 존재 확인
    # 4. CloudFront 무효화 요청 확인
    pass
```

### 5.3. 수동 테스트 체크리스트

#### 기능 테스트
- [ ] **Admin 사용자**: 네비게이션 패널 하단에 아이콘 표시 확인
- [ ] **비Admin 사용자** (Developer, Workspace Manager): 아이콘 숨김 확인
- [ ] **파일 선택**: 파일 선택 다이얼로그로 이미지 업로드 성공
- [ ] **Drag & Drop**: 이미지를 업로드 영역에 드롭하여 업로드 성공
- [ ] **클립보드 붙여넣기**: Ctrl+V (Windows/Linux) / Cmd+V (Mac)로 이미지 업로드 성공
- [ ] **Before/After 미리보기**: 현재 로고와 선택된 이미지가 나란히 표시
- [ ] **파일 크기 초과**: 2MB 이상 파일 업로드 시 "파일 크기는 2MB 이하여야 합니다" 에러 메시지
- [ ] **잘못된 형식**: PDF, DOCX 등 비이미지 파일 업로드 시 "PNG, JPG, JPEG, SVG 파일만 업로드 가능합니다" 에러 메시지
- [ ] **업로드 성공**: 업로드 후 "로고가 성공적으로 변경되었습니다" 성공 메시지
- [ ] **로고 즉시 변경**: 업로드 성공 후 헤더 로고가 즉시 새 이미지로 변경
- [ ] **브라우저 새로고침**: 새로고침 후에도 새 로고 유지
- [ ] **여러 파일 드롭**: 여러 파일을 동시에 드롭하면 "한 번에 하나의 파일만 업로드할 수 있습니다" 에러 메시지

#### UI/UX 테스트
- [ ] **아이콘 위치**: 네비게이션 패널 하단 왼쪽에 36px 원형 아이콘
- [ ] **아이콘 디자인**: 명확하게 "로고 변경" 기능을 나타냄
- [ ] **모달 크기**: 적절한 모달 크기 (너무 크지도 작지도 않음)
- [ ] **반응형 디자인**: 다양한 화면 크기에서 정상 동작 (1920px, 1366px, 1024px)
- [ ] **로딩 상태**: 업로드 중 Spinner와 "업로드 중..." 텍스트 표시
- [ ] **버튼 비활성화**: 업로드 중 "적용" 버튼 비활성화
- [ ] **에러 메시지**: 에러 메시지가 명확하고 이해하기 쉬움
- [ ] **다크 모드**: 다크 모드에서도 모든 요소가 정상적으로 표시
- [ ] **네비게이션 방해 없음**: 아이콘이 네비게이션 메뉴 항목을 가리지 않음

#### 브라우저 호환성
- [ ] **Chrome** (최신 버전)
- [ ] **Firefox** (최신 버전)
- [ ] **Safari** (최신 버전)
- [ ] **Edge** (최신 버전)

#### 권한 테스트
- [ ] **Admin 그룹**: 아이콘 표시, 전체 기능 접근 가능
- [ ] **Workspace Manager**: 아이콘 숨김
- [ ] **Developer**: 아이콘 숨김
- [ ] **로그아웃 상태**: 아이콘 숨김
- [ ] **GraphQL 직접 호출**: Admin 외 사용자가 mutation을 직접 호출하면 "관리자 권한이 필요합니다" 에러

#### 이미지 형식 테스트
- [ ] **PNG**: 정상 업로드 및 표시
- [ ] **JPG**: 정상 업로드 및 표시
- [ ] **JPEG**: 정상 업로드 및 표시
- [ ] **SVG**: 정상 업로드 및 표시
- [ ] **투명 배경 PNG**: 정상 업로드 및 표시
- [ ] **애니메이션 GIF**: 업로드 거부 (지원하지 않는 형식)

### 5.4. 성능 테스트

**파일 크기별 업로드 시간:**
- [ ] 100KB 파일: ~1초 이내
- [ ] 500KB 파일: ~2초 이내
- [ ] 1MB 파일: ~3초 이내
- [ ] 2MB 파일: ~5초 이내

**CloudFront 캐시 무효화:**
- [ ] 무효화 요청 생성: 즉시
- [ ] 캐시 무효화 완료: 5~15분 (AWS 표준)

### 5.5. 보안 테스트

- [ ] **권한 검증**: Admin 외 사용자가 GraphQL mutation 직접 호출 시 403 응답
- [ ] **파일 검증**: 악의적 파일 (`.exe` 등)을 `.png`로 확장자 변경 후 업로드 시 서버 측 매직 넘버 검증으로 차단
- [ ] **XSS 취약점**: 파일명에 `<script>` 태그 포함 시 에스케이프 처리
- [ ] **CSRF 보호**: Cognito token 검증으로 보호
- [ ] **SQL Injection**: 해당 없음 (DynamoDB 사용 안 함)
- [ ] **파일 경로 조작**: 고정 경로 사용으로 안전

---

## 6. 배포 및 롤아웃 전략

### 6.1. 배포 단계

1. **개발 환경 배포**
   - CDK 변경 사항 배포 (`npm run deploy`)
   - 프론트엔드 빌드 및 S3 업로드
   - 기능 테스트 수행

2. **스테이징 환경 배포**
   - 통합 테스트 수행
   - 수동 테스트 체크리스트 완료

3. **프로덕션 배포**
   - Blue/Green 배포 (CloudFront를 통한 점진적 롤아웃)
   - 모니터링 강화 (Lambda 에러율, CloudWatch Logs)

### 6.2. 롤백 계획

**프론트엔드 롤백:**
- CloudFront 배포 중단
- 이전 버전의 S3 객체로 복원

**백엔드 롤백:**
- Lambda 함수 이전 버전으로 롤백
- GraphQL 스키마 변경 사항 제거 (하위 호환성 유지)

### 6.3. 모니터링

**CloudWatch 메트릭:**
- `uploadCustomLogo` Lambda 실행 횟수
- Lambda 에러율
- Lambda 실행 시간 (p50, p99)
- S3 PutObject 성공/실패 횟수
- CloudFront 캐시 무효화 요청 횟수

**CloudWatch Logs Insights 쿼리:**
```
# 업로드 실패 추적
fields @timestamp, @message, user_id, error
| filter @message like /upload failed/
| sort @timestamp desc

# 권한 거부 추적
fields @timestamp, user_id, groups
| filter @message like /Unauthorized upload attempt/
| sort @timestamp desc
```

**알람 설정:**
- Lambda 에러율 > 5%: SNS 알림
- Lambda 실행 시간 > 10초: SNS 알림

---

## 7. 보안 고려사항

### 7.1. 인증 및 권한

- **Cognito 토큰 검증**: AppSync가 자동으로 Cognito JWT 토큰 검증
- **Admin 그룹 확인**: Lambda에서 `identity.groups`에 'admin' 포함 여부 확인
- **GraphQL 스키마 레벨 권한**: `@aws_auth(cognito_groups: ["admin"])` 디렉티브 사용

### 7.2. 파일 검증

- **클라이언트 측**: MIME 타입 및 파일 크기 검증
- **서버 측**:
  - Base64 디코딩 검증
  - 매직 넘버 확인 (실제 파일 형식 검증)
  - 파일 크기 재확인

### 7.3. S3 보안

- **버킷 정책**: Public 접근 차단, CloudFront를 통해서만 접근
- **객체 암호화**: S3 Managed Keys (SSE-S3) 사용
- **최소 권한 원칙**: Lambda는 `/branding/*` prefix에만 쓰기 권한

### 7.4. XSS 방어

- **파일명 에스케이프**: 사용자 입력(파일명)을 표시할 때 React가 자동 에스케이프
- **에러 메시지**: 사용자 입력을 그대로 반환하지 않음

### 7.5. CSRF 방어

- **Cognito 토큰**: 모든 GraphQL 요청에 JWT 토큰 필요
- **Same-Origin Policy**: CloudFront CORS 설정

---

## 8. 향후 개선 사항

### 우선순위: 낮음 (현재 범위 외)

1. **로고 변경 이력 관리**
   - DynamoDB에 이력 저장
   - Admin 페이지에서 이력 조회 및 롤백 기능

2. **다크 모드 전용 로고**
   - 밝은 배경용 로고와 어두운 배경용 로고 분리
   - 테마에 따라 자동 전환

3. **이미지 편집 기능**
   - 클라이언트 측 이미지 크롭, 리사이즈
   - Sharp 라이브러리를 Lambda에서 사용한 서버 측 최적화

4. **Favicon 동시 변경**
   - 로고 변경 시 Favicon도 함께 변경

5. **로고 미리보기 갤러리**
   - 여러 로고 템플릿 제공
   - 클릭으로 바로 적용

---

## 9. 의존성 및 제약사항

### 의존성
- **CloudFront Distribution**: User Interface Stack에서 생성
- **S3 Bucket**: User Interface Stack에서 생성 (websiteBucket)
- **Cognito User Pool**: Authentication Stack에서 생성
- **AppSync GraphQL API**: ChatBotApi Stack에서 생성

### 제약사항
- **Lambda Payload**: 6MB (Base64 인코딩 고려 시 ~4.5MB 실제 파일)
- **S3 최대 객체 크기**: 5TB (제약 없음)
- **CloudFront 캐시 무효화**: 1,000개 경로/월 무료, 이후 $0.005/경로
- **CloudFront 캐시 무효화 시간**: 5~15분 (AWS 표준)

### CDK 버전
- AWS CDK: v2.x
- TypeScript: ^5.0
- Python: 3.11+

---

## 10. 참고 자료

- AWS CloudFront Cache Invalidation: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Invalidation.html
- AWS S3 Object Metadata: https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingMetadata.html
- Cloudscape Design System: https://cloudscape.design/
- File Magic Numbers: https://en.wikipedia.org/wiki/List_of_file_signatures
- GraphQL AppSync Directives: https://docs.aws.amazon.com/appsync/latest/devguide/security-authz.html
