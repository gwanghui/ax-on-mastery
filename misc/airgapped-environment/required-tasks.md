> 현재 프로젝트를 분석한 결과, 폐쇄망 배포 시 필요한 주요 변경사항들을 식별했습니다:

## 폐쇄망 배포 시 필요한 변경사항

### 1. Docker 이미지 및 컨테이너 관련

현재 코드:
typescript
// lib/shared/shared-asset-bundler.ts
DockerImage.fromBuild(path.posix.join(__dirname, "alpine-zip"))


변경 필요사항:
typescript
// 폐쇄망용 수정
const dockerImage = props.config.airgapped 
  ? DockerImage.fromRegistry("internal-registry.company.com/alpine-zip:latest")
  : DockerImage.fromBuild(path.posix.join(__dirname, "alpine-zip"));


### 2. Lambda Layer 빌드 프로세스

현재 코드:
typescript
// lib/layer/index.ts - pip install 과정
"pip install -r requirements.txt ${args.join(" ")}"


폐쇄망용 변경:
typescript
// 로컬 패키지 저장소 사용
const installCommand = props.config.airgapped
  ? `pip install -r requirements.txt ${args.join(" ")} --index-url http://internal-pypi.company.com/simple/ --trusted-host internal-pypi.company.com`
  : `pip install -r requirements.txt ${args.join(" ")}`;

혹은 단일 ZIP 파일로 모든 패키지 포함한 후 이를 지정
관련 내용: 
- https://aws.amazon.com/blogs/big-data/amazon-mwaa-best-practices-for-managing-python-dependencies/
- https://spectrum20.tistory.com/entry/python-%ED%8C%8C%EC%9D%B4%EC%8D%AC-%ED%8C%A8%ED%82%A4%EC%A7%80-Offline-%EC%84%A4%EC%B9%98-%EC%88%98%EB%8F%99-%EC%84%A4%EC%B9%98


### 3. ECR 이미지 참조

현재 발견된 ECR 사용:
typescript
// 여러 파일에서 ECR 이미지 참조
// 프라이빗 ECR 레지스트리로 변경 필요


변경 필요:
typescript
const ecrRepository = props.config.airgapped
  ? "123456789012.dkr.ecr.ap-northeast-2.amazonaws.com/private-repo"
  : "public.ecr.aws/lambda/python";


### 4. VPC 엔드포인트 설정

추가 필요한 VPC 엔드포인트:
typescript
// lib/shared/index.ts에 추가
const requiredEndpoints = [
  'ecr.dkr',
  'ecr.api', 
  'logs',
  'monitoring',
  'lambda',
  'sqs',
  'sns',
  'dynamodb',
  'bedrock-runtime'
];

requiredEndpoints.forEach(service => {
  this.vpc.addInterfaceEndpoint(`${service}Endpoint`, {
    service: ec2.InterfaceVpcEndpointAwsService[service.toUpperCase().replace('.', '_')]
  });
});


### 5. 패키지 의존성 관리

현재 requirements.txt 분석:
txt
# src/lambda/layers/common/requirements.txt
langchain==0.3.24
boto3==1.42.25
# 등등...


폐쇄망용 변경:
• 모든 Python 패키지를 내부 PyPI 서버에서 다운로드
• Node.js 패키지를 내부 npm 레지스트리에서 다운로드

### 6. CDK 부트스트랩 수정

현재 부트스트랩:
bash
# package.json
"bootstrap": "AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text) && npx cdk bootstrap aws://$AWS_ACCOUNT_ID/ap-northeast-2"


폐쇄망용 변경:
bash
cdk bootstrap --toolkit-stack-name CDKToolkit-Private \
  --bootstrap-bucket-name cdk-bootstrap-private-bucket \
  --qualifier private \
  --cloudformation-execution-policies arn:aws:iam::aws:policy/PowerUserAccess


### 7. 환경 변수 및 프록시 설정

Lambda 함수에 프록시 설정 추가:
(이 부분은 NAT 게이트웨이 없이 VPC 내에서 인터넷 접근이 불가능한 경우에 필요)
typescript
// 모든 Lambda 함수에 추가
environment: {
  HTTP_PROXY: 'http://proxy.company.com:8080',
  HTTPS_PROXY: 'http://proxy.company.com:8080',
  NO_PROXY: 'localhost,127.0.0.1,.company.com,.amazonaws.com'
}


### 8. Bedrock 및 외부 API 접근

현재 Bedrock 사용:
typescript
// lib/models/index.ts에서 Bedrock 모델 사용 확인됨


폐쇄망 대안:
• Bedrock 대신 SageMaker 자체 호스팅 모델 사용
• API 키 기반 외부 서비스 접근 차단

### 9. 프론트엔드 빌드 프로세스

React 앱 빌드 시 외부 CDN 의존성 제거:
typescript
// 모든 외부 리소스를 로컬 번들에 포함
// AWS Amplify UI 컴포넌트의 외부 의존성 확인 필요


### 10. 설정 파일 수정

새로운 설정 옵션 추가:
typescript
// lib/shared/types.ts에 추가
export interface SystemConfig {
  // 기존 설정...
  airgapped?: {
    enabled: boolean;
    internalRegistry: string;
    internalPyPI: string;
    internalNPM: string;
    proxyUrl: string;
  };
}
