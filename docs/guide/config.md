# 구성
프로젝트를 배포할 때 구성 파일을 생성하게 됩니다. 이 페이지는 옵션들을 설명하는 것을 목표로 합니다.

시작하기 전에 [주의사항](../documentation/precautions.md)과 [보안](../documentation/security.md) 페이지를 읽어주세요.

구성을 통해 어떤 AWS 리소스를 생성할지 정의할 수 있습니다. 어떤 리소스가 필수이고 선택적인지 개요를 보려면 [리소스 페이지](../about/aws-resources-deployed.md)를 참조하세요.

### 접두사
CloudFormation 스택 이름을 포함한 리소스 이름에 접두사를 설정합니다. 동일한 AWS 계정과 리전에 이 프로젝트를 여러 번 배포할 계획이라면 유용합니다.

### 기존 Amazon VPC 사용
프로젝트를 기존 [Amazon Virtual Private Cloud (Amazon VPC)](https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html)에 추가합니다. VPC에는 인터넷에 연결할 수 있는 프라이빗 서브넷이 있어야 합니다. (예: RAG 워크스페이스에 채우기 위해 웹사이트를 크롤링할 때)

활성화하면 VpcID를 지정해야 합니다. ([콘솔](https://us-east-1.console.aws.amazon.com/vpcconsole/home#vpcs:)에서 또는 [CLI](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpcs.html)를 사용하여 찾을 수 있음)

비활성화하면 [NAT Gateway](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html) 하나와 [VPC Flow 로그](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs.html)가 활성화된 새로운 VPC를 생성합니다.

### KMS 고객 관리 키(CMK) 생성
활성화되면 프로젝트는 저장 데이터를 암호화하는 데 사용할 수 있는 2개의 [고객 관리 키](https://docs.aws.amazon.com/kms/latest/developerguide/concepts.html#key-mgmt)를 생성합니다.

### 삭제 시 유지
활성화되면 데이터를 저장하는 모든 리소스가 [삭제 시 유지](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/aws-attribute-deletionpolicy.html)됩니다 (예: 로그 그룹, S3 버킷, 테이블 등). 이는 정리 시 이러한 AWS 리소스의 삭제를 건너뛴다는 의미입니다.

이 기능은 데이터 삭제를 방지하기 위해 권장됩니다.

### Amazon Bedrock 활성화
[Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/what-is-bedrock.html)이 활성화되면 Bedrock에서 사용 가능한 기초 모델을 사용할 수 있습니다. 사용하려면 모델을 [활성화해야](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access-modify.html) 합니다. 자세한 내용은 [모델 요구사항](../documentation/model-requirements.md)을 참조하세요.

### Amazon Bedrock 가드레일 활성화
[Amazon Bedrock 가드레일](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html)을 활용하여 Amazon Bedrock이 제공하는 기능적 모델을 사용할 때 안전장치를 구현할 수 있습니다. 이 기능을 사용하려면 먼저 [가드레일](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-create.html)을 생성하고 구성해야 합니다.

현재 가드레일 구성은 프로젝트에서 생성되지 않습니다. [콘솔](https://aws.amazon.com/blogs/machine-learning/introducing-guardrails-in-knowledge-bases-for-amazon-bedrock/)을 사용하거나 [CDK를 사용하여 자체 구성](https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_bedrock.CfnGuardrail.html)을 생성하세요.

구성되면 가드레일의 ID와 버전을 제공해야 합니다. [DRAFT를 버전으로 선택](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-test.html)하면 새로운 배포가 필요 없이 변경할 수 있는 작업 중인 초안을 사용합니다.

### Amazon SageMaker 모델 사용
[Amazon SageMaker](https://docs.aws.amazon.com/sagemaker/latest/dg/whatis.html)를 활성화하면 선택한 각 모델에 대해 SageMaker 엔드포인트를 배포합니다. 이 기능에 대한 자세한 내용은 [자체 호스팅 모델 문서](../documentation/self-hosted-models.md)와 [모델 요구사항](../documentation/model-requirements.md)을 참조하세요.

SageMaker 엔드포인트 생성은 서버리스 리소스가 아니기 때문에 비용이 발생하며 사용하려는 모델의 라이선스 요구사항을 확인해야 합니다.

비용 절감 옵션으로 구성에서 일정에 따라 엔드포인트를 실행할 수 있습니다. 자세한 내용은 [다음 페이지](../documentation/sagemaker-schedule.md)를 참조하세요. 엔드포인트가 실행되지 않는 동안 재배포를 시도하면 실패가 발생할 수 있습니다.

또한 모델 소스가 HuggingFace인 경우 인증이 필요할 수 있습니다. 자세한 내용은 [모델 요구사항](../documentation/model-requirements.md)을 참조하세요.

AWS에서 관리하는 대안으로, 이 프로젝트는 `Mistral-7B-Instruct-v0.3`와 `meta-LLama2-13b-chat` 모델에 대해 [AWS Jumpstart](https://aws.amazon.com/sagemaker/jumpstart/)를 지원합니다.

## 검색 증강 생성(RAG) 활성화
이 옵션을 활성화하면 워크스페이스를 생성하고 문서와 웹사이트를 업로드할 수 있습니다. 챗봇을 사용할 때 워크스페이스를 사용하여 모델에 더 많은 정보를 제공할 수 있습니다.

### SageMaker를 통해 기본 임베딩 및 크로스 인코더 모델 배포

RAG가 활성화되면 이 옵션을 활성화하여 재순위 지정 기능과 임베딩 생성을 제공하는 Amazon SageMaker 엔드포인트를 배포할 수 있습니다.

기본 엔드포인트 배포 시 사용 가능한 모델은 [intfloat/multilingual-e5-large](https://huggingface.co/intfloat/multilingual-e5-large), [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), [cross-encoder/ms-marco-MiniLM-L12-v2](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L12-v2)입니다. 활성화하는 경우 SageMaker 사용 비용과 [모델 요구사항](../documentation/model-requirements.md)을 고려하세요.

이 기본 엔드포인트와 모델 업데이트 방법에 대한 자세한 내용은 [다음 페이지](../documentation/inference-script.md)를 참조하세요.

### RAG 워크스페이스 엔진 선택
기본적으로 네 가지 엔진을 사용할 수 있습니다(각각 선택 사항)
* [Amazon Kendra](https://docs.aws.amazon.com/kendra/latest/dg/what-is-kendra.html)
  * 새로 생성하는 대신 기존 인덱스를 사용할 수 있습니다.
  * 새 인덱스를 생성하는 경우 [엔터프라이즈 에디션](https://docs.aws.amazon.com/kendra/latest/dg/what-is-kendra.html#kendra-editions)을 선택할 수 있습니다. 선택하지 않으면 개발자 에디션을 사용합니다.
  * 인덱스 이름은 프론트엔드 애플리케이션에 표시하는 데 사용됩니다.
* pgvector 데이터 저장소가 있는 Amazon Aurora PostgreSQL. 이 옵션은 [Aurora Serverless v2 클러스터](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html)를 생성합니다.
* [Amazon OpenSearch Serverless Service](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/serverless.html)
* [Amazon Bedrock Knowledge Base]. 선택하면 [문서](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-resource.html)에 정의된 대로 지식 기반을 생성하고 ID를 제공해야 합니다. 이 프로젝트는 이미 생성된 Amazon Bedrock Knowledge Base만 지원합니다. (수동으로 또는 예를 들어 [CDK로 프로그래밍 방식](https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_bedrock.CfnKnowledgeBase.html)으로)

Amazon Aurora 또는 OpenSearch를 선택하면 벡터를 생성하기 위한 기본 임베딩 모델도 선택해야 합니다. 서버리스 옵션을 사용하려면 Amazon Bedrock이 [Titan 임베딩 모델](https://docs.aws.amazon.com/bedrock/latest/userguide/titan-embedding-models.html)을 지원합니다.

자세한 내용은 추가 엔진을 추가하는 방법을 설명하는 [문서 검색](../documentation/retriever.md)을 참조하세요.

## 고급 설정
### API 스로틀링
갑작스러운 트래픽 증가로부터 환경을 보호하기 위해 프로젝트는 [AWS WAF 속도 제한 규칙](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html)을 사용하여 IP별로 들어오는 요청을 제한합니다. 구성의 일부로 2가지 임계값을 선택할 수 있습니다:
* 대규모 언어 모델을 호출하는 `SendQuery` 뮤테이션에 대한 IP당 속도 제한
* 모든 GraphQL API에 대한 IP당 속도 제한

스로틀링 규칙은 IP를 기반으로 한다는 점에 유의하세요. 사용자가 모두 동일한 IP를 사용하는 경우 이러한 제한이 문제가 될 수 있습니다.

### 로그 보존
애플리케이션 및 접근 로그가 보존되는 기간을 정의합니다. [로깅에 대한](https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/sec_detect_investigate_events_app_service_logging.html) 자세한 정보.

### 고급 모니터링
활성화되면 경보, 모델 지표를 생성하고 AWS X-Ray를 활성화합니다. 자세한 내용은 [모니터링 페이지](../documentation/monitoring.md)를 참조하세요.

### VPC 엔드포인트 생성
[VPC 엔드포인트](https://docs.aws.amazon.com/whitepapers/latest/aws-privatelink/what-are-vpc-endpoints.html)를 사용하면 VPC를 지원되는 AWS 서비스에 비공개로 연결할 수 있습니다. 이 옵션을 활성화하면 다음 AWS 서비스에 대한 VPC 엔드포인트가 생성됩니다: S3, DynamoDB, Secret Manager, SageMaker, AppSync, Lambda, SNS, Step Functions, SSM, KMS, Bedrock, Kendra, RDS, ECS, Batch, EC2.

이 기능을 사용하면 보안이 향상되고 [사용량에 따라 비용을 절감](https://aws.amazon.com/blogs/architecture/reduce-cost-and-increase-security-with-amazon-vpc-endpoints/)할 수 있습니다. 그러나 VPC 엔드포인트는 영구적인 리소스이므로 이 기능을 사용할 때 [비용](https://aws.amazon.com/privatelink/pricing/)을 고려하세요.

### 비공개 웹사이트(프론트엔드만)
이 설정을 활성화하면 내부 애플리케이션 로드 밸런서를 사용하여 VPC 내에 프론트엔드를 배포합니다 [여기에 설명된 솔루션과 유사](https://aws.amazon.com/blogs/networking-and-content-delivery/hosting-internal-https-static-websites-with-alb-s3-and-privatelink/). 챗봇에 비공개로 접근할 계획이라면(예: VPN을 통해) 이 옵션이 적절할 수 있습니다.

비활성화되면 프론트엔드를 [Amazon CloudFront](https://aws.amazon.com/cloudfront/)에 배포합니다.

이 기능과 설정 방법에 대한 자세한 내용은 [다음 페이지](../documentation/private-chatbot.md)를 참조하세요.

### 사용자 정의 도메인
이 변경을 사용하면 Amazon CloudFront 배포 또는 애플리케이션 로드 밸런서(비공개 웹사이트를 사용하는 경우)에 인증서를 첨부합니다.

이 기능을 사용하려면 먼저 [인증서](https://docs.aws.amazon.com/acm/latest/userguide/gs.html)를 생성하고 활성화된 후 ARN을 제공해야 합니다.

그런 다음 리소스를 가리키는 DNS 레코드를 생성해야 합니다. Amazon CloudFront를 사용하는 경우 [문서](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-cloudfront-distribution.html#routing-to-cloudfront-distribution-config)를 참조하세요. 비공개 웹사이트를 사용하는 경우 이 [문서](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-elb-load-balancer.html#routing-to-elb-load-balancer-configuring)를 참조하세요.

자세한 내용은 [문서](../documentation/custom-public-domain.md)를 참조하세요.

### 지역 제한
'비공개 웹사이트'가 비활성화된 경우 [Amazon CloudFront 기능](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/georestrictions.html#georestrictions-cloudfront)을 사용하여 위치별로 접근을 제한할 수 있습니다. 자세한 내용은 [지역 제한 페이지](../documentation/cf-geo-restriction.md)를 참조하세요.

### Cognito 페더레이션
이 프로젝트는 Amazon Cognito에 의존하며 외부 ID 공급자를 사용한 페더레이션을 지원합니다(OpenID Connect(OIDC) 및 SAML 2.0 사용). 이 기능을 활성화하려면 [페더레이션 페이지](../documentation/cognito/overview.md)를 참조하세요.
