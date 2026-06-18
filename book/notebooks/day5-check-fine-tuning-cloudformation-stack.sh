#!/bin/bash

# 파인튜닝 CloudFormation 스택 생성 완료 대기 스크립트

# 기본값
STACK_NAME="SageMakerResourcesStack"
REGION="us-west-2"

# 사용법
usage() {
    echo "사용법: $0 [옵션]"
    echo ""
    echo "옵션:"
    echo "  --stack-name NAME    CloudFormation 스택 이름 (기본값: $STACK_NAME)"
    echo "  --region REGION      AWS 리전 (기본값: $REGION)"
    echo "  -h, --help           도움말 표시"
    echo ""
    echo "예시:"
    echo "  $0"
    echo "  $0 --stack-name FineTuningEC2ResourcesStack --region us-west-2"
    exit 0
}

# 매개변수 파싱
while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            usage
            ;;
        --stack-name)
            STACK_NAME="$2"
            shift 2
            ;;
        --region)
            REGION="$2"
            shift 2
            ;;
        *)
            echo "알 수 없는 옵션: $1"
            usage
            ;;
    esac
done

echo "스택 $STACK_NAME (리전: $REGION) 완료 대기 중..."

while true; do
    # 스택 상태 확인
    STATUS=$(aws cloudformation describe-stacks \
        --region $REGION \
        --stack-name $STACK_NAME \
        --query 'Stacks[0].StackStatus' \
        --output text)

    echo "현재 상태: $STATUS"

    # 완료 상태 확인
    if [ "$STATUS" = "CREATE_COMPLETE" ] || [ "$STATUS" = "UPDATE_COMPLETE" ]; then
        echo "✅ 스택 생성/업데이트 완료!"
        break
    elif [ "$STATUS" = "CREATE_FAILED" ] || [ "$STATUS" = "ROLLBACK_COMPLETE" ] || [ "$STATUS" = "ROLLBACK_FAILED" ] || [ "$STATUS" = "UPDATE_ROLLBACK_COMPLETE" ]; then
        echo "❌ 스택 생성/업데이트 실패!"
        exit 1
    fi

    # 30초 대기
    sleep 30
done
