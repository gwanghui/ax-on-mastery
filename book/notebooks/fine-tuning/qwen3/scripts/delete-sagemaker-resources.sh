#!/bin/bash

# SageMaker 리소스 삭제 스크립트
# Day 5 Fine-tuning Qwen3 실습에서 생성된 리소스들을 정리

set -e

echo "=========================================="
echo "SageMaker 리소스 삭제 시작"
echo "=========================================="

# AWS Region 설정 (필요시 수정)
REGION="${AWS_REGION:-ap-northeast-2}"

echo ""
echo "리전: $REGION"
echo ""

# 1. Inference Component 삭제 (base-qwen3-로 시작하는 것들)
echo "----------------------------------------"
echo "1. Inference Components 삭제 중..."
echo "----------------------------------------"

INFERENCE_COMPONENTS=$(aws sagemaker list-inference-components \
    --region "$REGION" \
    --query 'InferenceComponents[?starts_with(InferenceComponentName, `base-qwen3-`)].InferenceComponentName' \
    --output text)

if [ -z "$INFERENCE_COMPONENTS" ]; then
    echo "삭제할 Inference Component가 없습니다."
else
    for IC_NAME in $INFERENCE_COMPONENTS; do
        echo "  삭제 중: $IC_NAME"
        aws sagemaker delete-inference-component \
            --inference-component-name "$IC_NAME" \
            --region "$REGION" || true
        echo "  ✓ $IC_NAME 삭제 완료"
    done

    # Inference Component 삭제 완료 대기
    echo "  Inference Component 삭제 완료 대기 중..."
    sleep 10
fi

# 2. Endpoint 삭제 (qwen3-로 시작하는 것들)
echo ""
echo "----------------------------------------"
echo "2. Endpoints 삭제 중..."
echo "----------------------------------------"

ENDPOINTS=$(aws sagemaker list-endpoints \
    --region "$REGION" \
    --query 'Endpoints[?starts_with(EndpointName, `qwen3-`)].EndpointName' \
    --output text)

if [ -z "$ENDPOINTS" ]; then
    echo "삭제할 Endpoint가 없습니다."
else
    for EP_NAME in $ENDPOINTS; do
        echo "  삭제 중: $EP_NAME"
        aws sagemaker delete-endpoint \
            --endpoint-name "$EP_NAME" \
            --region "$REGION" || true
        echo "  ✓ $EP_NAME 삭제 완료"
    done

    # Endpoint 삭제 완료 대기
    echo "  Endpoint 삭제 완료 대기 중..."
    sleep 10
fi

# 3. Endpoint Configuration 삭제 (qwen3-로 시작하는 것들)
echo ""
echo "----------------------------------------"
echo "3. Endpoint Configurations 삭제 중..."
echo "----------------------------------------"

ENDPOINT_CONFIGS=$(aws sagemaker list-endpoint-configs \
    --region "$REGION" \
    --query 'EndpointConfigs[?starts_with(EndpointConfigName, `qwen3-`)].EndpointConfigName' \
    --output text)

if [ -z "$ENDPOINT_CONFIGS" ]; then
    echo "삭제할 Endpoint Configuration이 없습니다."
else
    for EC_NAME in $ENDPOINT_CONFIGS; do
        echo "  삭제 중: $EC_NAME"
        aws sagemaker delete-endpoint-config \
            --endpoint-config-name "$EC_NAME" \
            --region "$REGION" || true
        echo "  ✓ $EC_NAME 삭제 완료"
    done
fi

# 4. Model 삭제 (qwen3-로 시작하는 것들)
echo ""
echo "----------------------------------------"
echo "4. Models 삭제 중..."
echo "----------------------------------------"

MODELS=$(aws sagemaker list-models \
    --region "$REGION" \
    --query 'Models[?starts_with(ModelName, `qwen3-`)].ModelName' \
    --output text)

if [ -z "$MODELS" ]; then
    echo "삭제할 Model이 없습니다."
else
    for MODEL_NAME in $MODELS; do
        echo "  삭제 중: $MODEL_NAME"
        aws sagemaker delete-model \
            --model-name "$MODEL_NAME" \
            --region "$REGION" || true
        echo "  ✓ $MODEL_NAME 삭제 완료"
    done
fi

echo ""
echo "=========================================="
echo "모든 SageMaker 리소스 삭제 완료!"
echo "=========================================="
echo ""
echo "참고: S3 버킷의 모델 아티팩트는 별도로 삭제해야 합니다."
echo ""
