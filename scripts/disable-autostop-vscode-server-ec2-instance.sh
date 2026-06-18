#!/bin/bash

# 기본값 설정
STACK_NAME="VSCodeServerStack"
PROFILE="default"
OUTPUT_KEY="VSCodeServerInstanceId"
REGION="ap-northeast-2"

# 파라미터 파싱
while [[ $# -gt 0 ]]; do
	case $1 in
		--stack-name)
			STACK_NAME="$2"
			shift 2
			;;
		--profile)
			PROFILE="$2"
			shift 2
			;;
		--output-key)
			OUTPUT_KEY="$2"
			shift 2
			;;
		--region)
			REGION="$2"
			shift 2
			;;
		*)
			echo "Unknown parameter: $1"
			echo "Usage: $0 [--stack-name STACK_NAME] [--profile PROFILE] [--output-key OUTPUT_KEY] [--region REGION]"
			exit 1
			;;
	esac
done

echo "Using configuration:"
echo "  Stack Name: $STACK_NAME"
echo "  Profile: $PROFILE"
echo "  Output Key: $OUTPUT_KEY"
echo "  Region: $REGION"
echo ""

# CloudFormation 스택에서 인스턴스 ID 조회
echo "Retrieving instance ID from CloudFormation stack..."
INSTANCE_ID=$(aws cloudformation describe-stacks \
	--stack-name "$STACK_NAME" \
	--profile "$PROFILE" \
	--region "$REGION" \
	--query "Stacks[0].Outputs[?OutputKey=='$OUTPUT_KEY'].OutputValue" \
	--output text)

# 인스턴스 ID가 조회되지 않으면 종료
if [ -z "$INSTANCE_ID" ] || [ "$INSTANCE_ID" = "None" ]; then
	echo "Error: Could not retrieve instance ID from stack '$STACK_NAME' with output key '$OUTPUT_KEY'"
	exit 1
fi

echo "Found instance ID: $INSTANCE_ID"
echo ""

# EC2 인스턴스 자동중지 비활성화
echo "Disabling auto-stop for EC2 instance..."
aws ec2 create-tags --resources "$INSTANCE_ID" \
	--tags Key=AutoStop,Value=disabled \
	--profile "$PROFILE" \
	--region "$REGION"

if [ $? -eq 0 ]; then
	echo ""
	echo "Successfully disabled auto-stop for instance $INSTANCE_ID"
else
	echo ""
	echo "Error: Failed to disable auto-stop for instance $INSTANCE_ID"
	exit 1
fi
