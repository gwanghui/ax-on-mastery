# ***`테라폼`을 통한 자원 배포***

---

## **디렉토리 구조**

```plaintext
aws-llm-chatbot-terraform/
│── modules/
│   ├── sns/
│   │   ├── main.tf
│   │   ├── outputs.tf
│   │   ├── variables.tf
│   ├── sqs/
│   │   ├── main.tf
│   │   ├── outputs.tf
│   │   ├── variables.tf
│   ├── lambda/
│   │   ├── main.tf
│   │   ├── outputs.tf
│   │   ├── variables.tf
│   │   ├── files/
│   │   │   ├── lambda_function.zip
│   ├── cognito/
│   │   ├── main.tf
│   │   ├── outputs.tf
│   │   ├── variables.tf
│   ├── apigateway/
│   │   ├── main.tf
│   │   ├── outputs.tf
│   │   ├── variables.tf
│   ├── s3/
│   │   ├── main.tf
│   │   ├── outputs.tf
│   │   ├── variables.tf
│   ├── cloudwatch/
│   │   ├── main.tf
│   │   ├── outputs.tf
│   │   ├── variables.tf
│   ├── rag/  # RAG 엔진 관련 리소스 (Aurora, OpenSearch, Kendra 등)
│   │   ├── main.tf
│   │   ├── outputs.tf
│   │   ├── variables.tf
│
├── environments/
│   ├── dev/
│   │   ├── main.tf
│   │   ├── terraform.tfvars
│   │   ├── backend.tf
│   ├── prod/
│       ├── main.tf
│       ├── terraform.tfvars
│       ├── backend.tf
│
├── global/
│   ├── provider.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── backend.tf
│
├── common.tfvars    # 공통 변수 정의
├── main.tf
├── outputs.tf
├── providers.tf     # 프로바이더 설정
├── terragrunt.hcl   # Terragrunt 글로벌 설정 파일
├── terraform.tfvars
├── variables.tf
└── README.md
```

1. `modules/`

    * 개별 AWS 서비스별로 Terraform 모듈을 구성하여 재사용성을 높입니다.
    * SNS, SQS, Lambda, Cognito, API Gateway, S3, CloudWatch 등을 모듈화하여 확장성을 고려합니다.
    * 향후 RAG 엔진 관련 리소스(Aurora, OpenSearch, Kendra 등)를 modules/rag/에 포함할 수 있습니다.

2. `environments/`

    * `dev/`, `prod/` 환경별 디렉토리를 만들어 환경별 설정을 관리합니다.
    * terraform.tfvars에서 각 환경에 맞는 변수 값을 정의합니다.

3. `global/`

    * 모든 환경에서 공통으로 사용되는 프로바이더 설정, 백엔드 설정(S3 상태 관리), 변수 및 출력 정의가 포함됩니다.

4. 루트 디렉토리

    * `main.tf`: 주요 Terraform 리소스를 정의하는 파일
    * `variables.tf`: 주요 변수 정의
    * `outputs.tf`: Terraform 실행 후 출력될 정보 정의
    * `terraform.tfvars`: 프로젝트 전체의 공통 변수 값 저장
    * `README.md`: 프로젝트 설명 및 실행 방법

---

## **Terragrunt** 설치

### `Windows`에서 `Terragrunt` 설치

1. `Chocolatey`를 이용한 설치 (권장)

`Windows`에서는 `Chocolatey` 패키지 관리자를 이용하면 쉽게 설치할 수 있습니다.

* 설치 명령어

```bash
choco install terragrunt -y
```

* 설치 확인
```bash
terragrunt --version
```

2. 수동 설치

* [[Terragrunt 공식 릴리즈 페이지]](https://github.com/gruntwork-io/terragrunt/releases)에서 최신 버전을 다운로드합니다.

* `.zip` 파일을 다운로드한 후, 압축을 풀고 `terragrunt.exe`를 `C:\Program Files\Terragrunt\`와 같은 경로에 저장합니다.

* 환경 변수(PATH)에 해당 경로를 추가합니다:
  * 제어판 → 시스템 속성 → 고급 시스템 설정 → 환경 변수 → 시스템 변수에서 `Path`를 선택 후 편집 → `"C:\Program Files\Terragrunt\"` 추가

* 설치 확인

```bash
terragrunt --version
```

### `MacOS`에서 `Terragrunt` 설치

1. `Homebrew`를 이용한 설치 (권장)

`MacOS`에서는 `Homebrew`를 이용하면 간단하게 설치할 수 있습니다.

* 설치 명령어

```bash
brew install terragrunt
```

* 설치 확인
```bash
terragrunt --version
```

2. 수동 설치

* [[Terragrunt 공식 릴리즈 페이지]](https://github.com/gruntwork-io/terragrunt/releases)에서 MacOS용 terragrunt 바이너리를 다운로드합니다.

* 터미널을 열고 다운로드한 파일을 실행 가능하도록 권한을 부여합니다.

```bash
chmod +x terragrunt
```

* 실행 파일을 /usr/local/bin/ 또는 $HOME/bin/에 이동하여 시스템에서 실행 가능하게 설정합니다.
```bash
mv terragrunt /usr/local/bin/
```

* 설치 확인

```bash
terragrunt --version
```

### `Linux`에서 `Terragrunt` 설치

- Terragrunt는 공식 `yum` 저장소에서 제공되지 않아 직접 다운로드 방식을 사용
- 최신 버전은 GitHub 릴리스 페이지(https://github.com/gruntwork-io/terragrunt/releases)에서 확인

1. 직접 다운로드 설치
```bash
# 최신 버전 다운로드
wget https://github.com/gruntwork-io/terragrunt/releases/download/v0.73.14/terragrunt_linux_amd64

# 실행 권한 부여
chmod +x terragrunt_linux_amd64

# /usr/local/bin으로 이동 (시스템 경로)
sudo mv terragrunt_linux_amd64 /usr/local/bin/terragrunt

# 설치 확인
terragrunt --version
```

2. Terraform 설치 (필수)

`Amazon CodeCatalyst` 개발 환경에는 기본적으로 설치되어 있으므로 아래 실행 불필요

```bash
# HashiCorp 저장소 추가
sudo yum install -y yum-utils
sudo yum-config-manager --add-repo https://rpm.releases.hashicorp.com/AmazonLinux/hashicorp.repo

# Terraform 설치
sudo yum -y install terraform

# 버전 확인
terraform --version
```

설치 후 확인:

```bash
# Terraform 버전 확인
terraform --version

# Terragrunt 버전 확인
terragrunt --version
```

---

## **테라폼 백엔드 설정**
Terraform은 자체적으로 원격 상태 저장소를 만들지 않으므로, 이를 수동으로 생성해야 합니다.
`S3 버킷`과 `DynamoDB 테이블`을 아래 명령을 통해 생성합니다.

### **1. S3 버킷 생성**

```bash
# 환경 변수 설정
# DEPLOYEE_AWS_ACCOUNT_ID
# - Cross-account 배포 시, 배포 대상 AWS 계정 ID를 설정합니다. 지금은 현재 계정 ID를 사용합니다.
# - See: https://aws.amazon.com/ko/blogs/infrastructure-and-automation/manage-multiaccount-multi-region-infrastructure-terraform-aws-cloud9/
export AWS_PAGER=''
export DEPLOYER_AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text) && echo "Deployer AWS Account ID: $DEPLOYER_AWS_ACCOUNT_ID"
export DEPLOYEE_AWS_ACCOUNT_ID=${DEPLOYER_AWS_ACCOUNT_ID} && echo "Deployee AWS Account ID: $DEPLOYEE_AWS_ACCOUNT_ID"
export AWS_REGION="ap-northeast-2" && echo "AWS Regions: $AWS_REGION"
export AWS_BEDROCK_REGION="us-west-2" && echo "AWS Bedrock Region: $AWS_BEDROCK_REGION"
export AXOG_TF_LOCK_TABLE=ax-on-mastery-terraform-lock && echo "Terraform lock table: $AXOG_TF_LOCK_TABLE"
```

```bash
# S3 버킷 이름 설정
export TF_STATE_BUCKET_NAME=ax-on-mastery-terraform-state-${DEPLOYER_AWS_ACCOUNT_ID} && echo "Terraform state bucket name: $TF_STATE_BUCKET_NAME"

# S3 버킷 생성 (Terraform 상태 저장소)
aws s3api create-bucket --bucket ${TF_STATE_BUCKET_NAME} --region ${AWS_REGION} --create-bucket-configuration LocationConstraint=${AWS_REGION}

# S3 버킷 버전 관리 활성화
aws s3api put-bucket-versioning --bucket ${TF_STATE_BUCKET_NAME} --versioning-configuration Status=Enabled

# S3 서버 측 암호화 활성화 (AES256 사용)
aws s3api put-bucket-encryption --bucket ${TF_STATE_BUCKET_NAME} --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "AES256"
      }
    }]
  }'
  
# 루트 계정 접근 차단
aws s3api put-public-access-block --bucket ${TF_STATE_BUCKET_NAME} --public-access-block-configuration '{
    "BlockPublicAcls": true,
    "IgnorePublicAcls": true,
    "BlockPublicPolicy": true,
    "RestrictPublicBuckets": true
  }'
  
# TLS(HTTPS) 강제 적용을 위해 정책 추가
aws s3api put-bucket-policy --bucket ${TF_STATE_BUCKET_NAME} --policy '{
    "Version": "2012-10-17",
    "Statement": [{
      "Sid": "EnforceTLS",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::'${TF_STATE_BUCKET_NAME}'",
        "arn:aws:s3:::'${TF_STATE_BUCKET_NAME}'/*"
      ],
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    }]
  }'
```

### **2. DynamoDB 테이블 생성**

```bash
# DynamoDB 테이블 생성 (Terraform 상태 잠금)
aws dynamodb create-table --table-name ${AXOG_TF_LOCK_TABLE} --region ${AWS_REGION} --attribute-definitions AttributeName=LockID,AttributeType=S --key-schema AttributeName=LockID,KeyType=HASH --billing-mode PAY_PER_REQUEST
```

## **자원 배포**

### **1. Terragrunt 환경 확인**

먼저 terragrunt.hcl 파일이 올바르게 설정되었는지 확인합니다.

* **remote_state**가 올바르게 설정되었는지 (S3 버킷, DynamoDB)
* **inputs**에 환경변수 (region, environment)가 적절히 정의되었는지

```bash
echo "Terragrunt root configuration:"
cat root.hcl

echo "\nTerragrunt environment (dev) configuration:"
cat environments/dev/terragrunt.hcl

echo "\nTerragrunt environment (prod) configuration:"
cat environments/prod/terragrunt.hcl
```

### **2. Terragrunt 초기화**

Terraform이 원격 상태를 인식하고 필요한 provider를 다운로드하도록 초기화합니다.

```bash
terragrunt run-all init
```

### **3. Terragrunt로 배포**

아래 명령어를 사용하여 환경별로 배포합니다.

1. 루트 (`./infrastructure/terraform`) 디렉토리에서 실행

```bash
terragrunt run-all plan
terragrunt run-all apply
```

2. 개별 모듈 (환경)에 대해 실행 - 여기서는 `prod` 환경을 예로 들었습니다.'

```bash
terragrunt run-all apply --queue-include-dir environments/prod --auto-approve --non-interactive
```
