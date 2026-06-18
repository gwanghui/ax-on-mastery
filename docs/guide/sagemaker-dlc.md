❓ AWS DLC 이미지를 763104351884.dkr.ecr.ap-northeast-2.amazonaws.com/huggingface-pytorch-inference:2.6.0-transformers4.51.3-gpu-py312-cu124-ubuntu22.04에서 pull 받을 때 Access Denied가 납니다. AWS 계정이 AWS CLI에 설정된 상태입니다.

ℹ️ AWS DLC (Deep Learning Container) 이미지를 pull할 때 Access Denied 오류가 발생하는 것은 ECR(Elastic Container Registry) 인증 문제입니다. 다음 단계로 해결할 수 있습니다:

📕 관련 내용
* (아래에 비해 최신 내용 반영) https://huggingface.co/docs/sagemaker/dlcs/available
* (최신 내용이 아닐 수 있음) https://aws.github.io/deep-learning-containers/reference/available_images/#huggingface-pytorch-training

## 1. ECR 로그인

먼저 해당 리전의 ECR에 로그인해야 합니다:

```bash
aws ecr get-login-password --region ap-northeast-2 | docker login --username AWS --password-stdin 763104351884.dkr.ecr.ap-northeast-2.amazonaws.com
```

## 2. Docker pull 실행

로그인 후 이미지를 pull합니다:

```bash
docker pull 763104351884.dkr.ecr.ap-northeast-2.amazonaws.com/huggingface-pytorch-inference:2.6.0-transformers4.51.3-gpu-py312-cu124-ubuntu22.04
```

## 3. IAM 권한 확인

만약 여전히 Access Denied가 발생한다면, 사용 중인 IAM 사용자/역할에 필요한 권한이 있는지 확인하세요:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "ecr:GetAuthorizationToken",
                "ecr:BatchCheckLayerAvailability",
                "ecr:GetDownloadUrlForLayer",
                "ecr:BatchGetImage"
            ],
            "Resource": "*"
        }
    ]
}
```

## 4. AWS CLI 자격 증명 확인

현재 AWS 자격 증명이 올바른지 확인:

```bash
# 현재 사용 중인 AWS 계정 확인
aws sts get-caller-identity

# AWS CLI 설정 확인
aws configure list
```

## 5. 대안: Public ECR Gallery 사용

AWS DLC 이미지는 Public ECR Gallery에서도 제공됩니다:

```bash
# Public ECR 로그인 (리전 무관)
aws ecr-public get-login-password --region us-east-1 | docker login --username AWS --password-stdin public.ecr.aws

# Public 이미지 pull
docker pull public.ecr.aws/huggingface/pytorch-inference:2.6.0-transformers4.51.3-gpu-py312-cu124-ubuntu22.04
```

대부분의 경우 **1번 ECR 로그인 단계**만 수행하면 해결됩니다. ECR 인증 토큰은 12시간 동안 유효하므로, 주기적으로 재로그인이 필요할 수 있습니다.

Similar code found with 1 license type