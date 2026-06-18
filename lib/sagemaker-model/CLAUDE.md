# SageMaker Model

ML 모델 SageMaker 배포 CDK 구성. Custom Inference Script 타입만 지원.

## Directory Structure

```
lib/sagemaker-model/
├── index.ts                      — 메인 Construct (배포 타입 라우팅)
├── deploy-custom-script-model.ts — HuggingFaceCustomScriptModel 팩토리
├── types.ts                      — 설정 타입 정의
├── container-images.ts           — HuggingFace 추론 컨테이너 URI 레지스트리
├── image-repository-mapping.ts   — ECR 계정 ID 리전 매핑 (63개 리전)
└── hf-custom-script-model/
    └── index.ts                  — 배포 클래스 (~1000+ LOC)
```

## Symlink

- `src/sagemaker-model/hf-custom-script-model/` — 추론 코드/빌드 스크립트

## 배포 Flow

```
추론 코드 S3 업로드 → CodeBuild 패키징 → Lambda Custom Resource
  → SageMaker Model + Endpoint Configuration 생성
```

## 지원 컨테이너

- HuggingFace PyTorch Inference: 4.26.0 ~ 4.51.3
- HuggingFace PyTorch LLM TGI: 0.6.0 ~ 1.3.3
- DJL Inference DeepSpeed: 0.8.3, 0.9.2

## Configuration

```typescript
interface ModelCustomScriptConfig {
  modelId: string | string[];     // 단일 또는 멀티모델
  codeFolder: string;             // 추론 코드 경로
  instanceType: string;           // ml.g4dn.xlarge 등
  container?: string;             // 컨테이너 오버라이드
  env?: Record<string, string>;
}
```

## Key Patterns

- **멀티모델 엔드포인트**: 콤마 구분 modelId → MD5 해싱 (10자 제한)
- **KMS 선택적 암호화**: S3/SageMaker 엔드포인트
- **Auto Scaling**: EventBridge 스케줄 기반 엔드포인트 스케일링
- **VPC 배포**: 프라이빗 서브넷 + VPC 엔드포인트

## Gotchas

- **Scale to Zero 미구현**: InferenceComponent 기반 스케일링은 실험적, 현재 비활성화
- **Container/ModelPackage 미구현**: generative-ai-cdk-constructs 사용 권장
- **GPU KMS 미지원**: ml.g4dn 등 GPU 인스턴스는 하드웨어 암호화 사용
- **엔드포인트명 MD5**: 멀티모델 시 modelId 배열의 MD5 해시로 생성 (최대 10자)
