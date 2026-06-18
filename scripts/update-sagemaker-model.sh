#!/bin/bash

# 아래의 명령어를 실행하기 전에, 아래의 변수들을 각자의 환경에 맞게 수정해주세요.
# 그리고 우선 2개의 단계가 선행되어야 합니다.
# 1. SageMaker 커스텀 추론 스크립트 수정 (inference.py) 후 CDK 재배포
# 2. CodeBuild 재수행
# 3. 아래 명령 실행

# Create the SageMaker model with the updated model
aws sagemaker create-model \
  --model-name "RagEnginesSageMakerModelMulti6ACCEModel823979BF-v2" \
  --execution-role-arn "arn:aws:iam::058384207838:role/AxOnMasteryStack-RagEnginesSageMakerModelMulti6ACCE-FXLmkNc4bcmG" \
  --primary-container '{
    "Image": "763104351884.dkr.ecr.ap-northeast-2.amazonaws.com/huggingface-pytorch-inference:2.0.0-transformers4.28.1-gpu-py310-cu118-ubuntu20.04",
    "ModelDataUrl": "s3://axonmasterystack-ragenginessagemakermodelmulti6acc-daj68yfc7xup/out/model.tar.gz",
    "Environment": {
      "SAGEMAKER_CONTAINER_LOG_LEVEL": "20",
      "SAGEMAKER_REGION": "ap-northeast-2"
    }
  }' \
  --region ap-northeast-2

# Update the SageMaker endpoint configuration
aws sagemaker create-endpoint-config \
  --endpoint-config-name "RagEnginesSageMakerModelMulti6ACCEModel823979BF-config-v2" \
  --production-variants \
      "VariantName=AllTraffic,
      ModelName=RagEnginesSageMakerModelMulti6ACCEModel823979BF-v2,
      InstanceType=ml.g4dn.xlarge,
      InitialInstanceCount=1" \
  --region ap-northeast-2

# Update the SageMaker endpoint
aws sagemaker update-endpoint \
  --endpoint-name "RagEnginesSageMakerModelMulti6ACCEEndpointCB7B6CF0-7jjO3rvJy1hU" \
  --endpoint-config-name "RagEnginesSageMakerModelMulti6ACCEModel823979BF-config-v2" \
  --region ap-northeast-2
