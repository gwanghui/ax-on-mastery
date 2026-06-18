# 보안

AWS 인프라에서 시스템을 구축할 때 보안 책임은 귀하와 AWS 간에 공유됩니다. [이 공동 책임 모델](https://aws.amazon.com/compliance/shared-responsibility-model/)은 AWS가 호스트 운영 체제, 가상화 계층, 서비스가 운영되는 시설의 물리적 보안을 포함한 구성 요소를 운영, 관리 및 제어하기 때문에 귀하의 운영 부담을 줄여줍니다. AWS 보안에 대한 자세한 내용은 [AWS 클라우드 보안](https://aws.amazon.com/security/)을 참조하세요.

## 면책 조항
샘플 코드, 소프트웨어 라이브러리, 명령줄 도구, 개념 증명, 템플릿 또는 기타 관련 기술은 AWS 고객 계약 또는 귀하와 AWS 간의 관련 서면 계약(해당하는 것)에 따라 AWS 콘텐츠 또는 제3자 콘텐츠로 제공됩니다. 이 AWS 콘텐츠 또는 제3자 콘텐츠를 프로덕션 계정이나 프로덕션 또는 기타 중요한 데이터에 사용해서는 안 됩니다. 귀하는 특정 품질 관리 관행 및 표준에 기반한 프로덕션급 사용에 적합하도록 샘플 코드와 같은 AWS 콘텐츠 또는 제3자 콘텐츠를 테스트, 보안 및 최적화할 책임이 있습니다. AWS 콘텐츠 또는 제3자 콘텐츠를 배포하면 Amazon EC2 인스턴스 실행 또는 Amazon S3 스토리지 사용과 같은 AWS 과금 가능한 리소스를 생성하거나 사용하는 데 AWS 요금이 발생할 수 있습니다.

## 보안 모범 사례

이 프로젝트는 보안 모범 사례를 염두에 두고 설계되었습니다. 그러나 솔루션의 보안은 사용 사례와 사용된 구성에 따라 다릅니다.

애플리케이션 보안에 대한 추가 지침은 [AWS Well-Architected Framework의 보안 기둥](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/welcome.html)과 [인공 지능, 기계 학습 및 생성형 AI를 위한 AWS 클라우드 도입 프레임워크](https://docs.aws.amazon.com/whitepapers/latest/aws-caf-for-ai/security-perspective-compliance-and-assurance-of-aiml-systems.html)를 참조하세요.

배포된 솔루션의 보안 태세를 강화하기 위한 추가 권장 사항은 다음과 같습니다:

### 네트워크 구성
기존 Amazon VPC를 사용할 계획이라면 [모범 사례 문서](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-best-practices.html)를 참조하세요.

### 암호화
[구성](../guide/config.md)의 일부로 KMS 고객 관리 키(CMK)를 사용하여 저장된 데이터를 암호화할 수 있습니다. 이 기능의 사용을 권장합니다. [모범 사례 문서](https://docs.aws.amazon.com/prescriptive-guidance/latest/encryption-best-practices/general-encryption-best-practices.html)를 참조하세요.

**Amazon Aurora의 저장 데이터 암호화에 대한 참고 사항**
pgvector가 있는 Amazon Aurora를 RAG 소스로 사용하는 경우, 구성에서 KMS 고객 관리 키(CMK)가 활성화되어 있지 않으면 암호화가 **활성화되지 않습니다**. 암호화는 기본 저장소에 대한 무단 액세스로부터 데이터를 보호하여 추가적인 데이터 보호 계층을 제공합니다.

Amazon Aurora를 사용할 때 암호화를 활성화하기 위해 CMK 옵션을 활성화하는 것이 강력히 권장됩니다.

암호화되지 않은 Aurora DB 클러스터를 암호화된 클러스터로 변환할 수 없습니다. 기존 클러스터를 마이그레이션하려면 데이터를 내보내고, 암호화를 활성화(새 클러스터 생성)한 다음 데이터를 로드해야 합니다. 자세한 내용은 RDS의 [가져오기](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Procedural.Importing.html) 및 [내보내기](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/postgresql-s3-export.html) 문서를 참조하세요.

### 로깅 및 리소스 보존
[구성](../guide/config.md)의 일부로 정리 시 데이터 손실을 방지하기 위해 리소스를 유지할지와 로그를 저장할 기간을 정의할 수 있습니다. 로깅에 대한 자세한 내용은 [문서](https://docs.aws.amazon.com/wellarchitected/2023-04-10/framework/sec_detect_investigate_events_app_service_logging.html)를 참조하세요.

### 기초 모델 및 공급자
모든 모델을 사용하기 전에 라이선스, 보안 및 비용을 검토하는 것이 좋습니다. 자세한 내용은 [모델 사용 페이지](./self-hosted-models.md)를 참조하세요. `Mistral-7B-Instruct-v0.3`을 제외한 모든 SageMaker 모델을 활성화하면 제3자 공급자 HuggingFace에서 가져온다는 점에 유의하세요.

### Amazon Bedrock 가드레일 활성화
사용 사례와 책임 있는 AI 정책에 기반하여 생성형 AI 애플리케이션에 대한 안전장치를 구현하기 위해 [구성](../guide/config.md)의 일부로 가드레일을 활성화하는 것이 좋습니다. 자세한 내용은 [문서를 참조](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html)하세요.

### 문서 처리
이 프로젝트는 PDF와 같은 문서를 처리하기 위해 [Unstructured Docker 이미지](https://docs.unstructured.io/open-source/introduction/overview)를 활용합니다. Amazon Aurora 또는 Amazon OpenSearch RAG 엔진을 사용하기 전에 이 프로젝트의 사용을 검토하세요.

대안으로, 문서 처리를 위해 관리형 AWS 서비스를 엔진으로 사용할 수 있습니다. 이를 위해 프로젝트 [구성](../guide/config.md) 중에 Amazon Kendra 또는 Amazon Bedrock Knowledge RAG 엔진만 활성화하세요.

### 스로틀링
갑작스러운 트래픽 증가로부터 환경을 보호하기 위해 프로젝트는 [AWS WAF 속도 제한 규칙](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html)을 사용하여 IP별로 들어오는 요청을 제한합니다. 프로젝트 [구성](../guide/config.md)의 일부로 속도를 설정할 수 있습니다. 이 주제에 대한 자세한 내용은 [모범 사례](https://docs.aws.amazon.com/whitepapers/latest/aws-best-practices-ddos-resiliency/aws-best-practices-ddos-resiliency.html)를 참조하세요.

### Cognito 구성
이 솔루션은 Cognito 사용자 풀을 생성합니다. MFA는 기본적으로 활성화되어 있지 않지만, 프로덕션 워크로드에서 더 강력한 보안 태세를 위해 Cognito에서 사용자에 대한 MFA를 사용하는 것이 좋습니다.

[페더레이션](../documentation/cognito/overview.md)을 사용할 계획이라면, 프로젝트는 사용자 속성에 기반하여 사용자 역할을 할당합니다. 설정하기 전에 [Cognito 문서](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools-identity-federation.html)를 읽어보세요.

Cognito 보안 기능에 대한 자세한 내용은 [다음 문서](https://docs.aws.amazon.com/cognito/latest/developerguide/managing-security.html)를 참조하세요.

### 사용자 정의 CloudFront 도메인
[구성](../guide/config.md)의 일부로 사용자 정의 도메인을 설정하는 것이 좋습니다. CloudFront 배포 기본 엔드포인트는 보안 정책을 TLS v1로 설정합니다. 더 안전한 TLS v1.2 2021 정책으로 구성의 일부로 사용자 정의 도메인을 설정하는 것이 좋습니다. 자세한 내용은 [문서](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-values-specify.html#DownloadDistValues-security-policy)를 참조하세요.

[구성](../guide/config.md)에서 비공개 웹사이트를 활성화할 때, Amazon CloudFront 배포 대신 프론트엔드를 제공하기 위해 내부 애플리케이션 로드 밸런서를 생성합니다. 보안 표준을 충족하는지 확인하기 위해 비공개 웹사이트 설정의 구성을 검토하는 것이 좋습니다. 자세한 내용은 [문서](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/infrastructure-security.html)를 참조하세요.

## 자동화된 스캔
프로젝트의 보안을 보장하기 위해 여러 자동화 도구가 사용되었습니다. 각각에 대한 정보는 아래에서 찾을 수 있습니다.

이러한 스캔은 github 액션으로 실행되며 풀 리퀘스트를 병합하기 위해서는 통과해야 합니다.

### JavaScript/TypeScript

#### npm-audit
npm의 감사 명령(`npm audit`)은 프로젝트에 구성된 종속성의 알려진 취약점을 보고합니다.

### Python
#### Bandit
[Bandit](https://bandit.readthedocs.io/en/latest/)은 Python 코드에서 일반적인 보안 문제를 찾기 위해 설계된 도구입니다. Bandit은 이 프로젝트를 위해 작성된 Python 파일에 대해 실행되었습니다.

#### pip-audit
pip의 감사 명령은 프로젝트에 구성된 종속성의 알려진 취약점을 보고합니다.

### CDK 템플릿
#### cdk_nag
[cdk_nag](https://github.com/cdklabs/cdk-nag/)는 사용 가능한 규칙 팩의 조합을 사용하여 CDK 애플리케이션의 모범 사례를 검사합니다.

이 중에 보안 수준을 유지하면서 배포의 용이성을 위해 여러 규칙이 제외되었습니다. 각 제외에는 이유가 함께 제시되어 있습니다.
