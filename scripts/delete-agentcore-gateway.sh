#!/bin/bash

GATEWAY_NAME="caesar-multi-agent-gateway"
REGION="ap-northeast-2"

echo "Searching for gateway with name: $GATEWAY_NAME in region: $REGION"

# Gateway ID 찾기
GATEWAY_ID=$(aws bedrock-agentcore-control list-gateways \
    --region $REGION \
    --query "items[?name=='$GATEWAY_NAME'].gatewayId" \
    --output text)

echo "Gateway ID: '$GATEWAY_ID'"

# Gateway ID가 존재하는지 확인
if [ -z "$GATEWAY_ID" ] || [ "$GATEWAY_ID" == "None" ]; then
    echo "ERROR: Gateway with name '$GATEWAY_NAME' not found in region '$REGION'"
    exit 1
fi

echo "Found gateway ID: $GATEWAY_ID"

# Gateway의 모든 Target 조회
echo "Retrieving targets for gateway: $GATEWAY_ID"
TARGETS_JSON=$(aws bedrock-agentcore-control list-gateway-targets \
    --gateway-identifier "$GATEWAY_ID" \
    --region $REGION \
    --output json)

# Target ID들 추출
TARGET_IDS=$(echo "$TARGETS_JSON" | jq -r '.targets[]?.targetId // .items[]?.targetId // empty' 2>/dev/null)

if [ -z "$TARGET_IDS" ]; then
    echo "No targets found for this gateway."
else
    echo "Found targets:"
    echo "$TARGET_IDS"
    
    # 각 Target 삭제
    echo "Deleting all targets..."
    for TARGET_ID in $TARGET_IDS; do
        echo "Deleting target: $TARGET_ID"
        aws bedrock-agentcore-control delete-gateway-target \
            --gateway-identifier "$GATEWAY_ID" \
            --target-id "$TARGET_ID" \
            --region $REGION
        
        if [ $? -eq 0 ]; then
            echo "Successfully deleted target: $TARGET_ID"
        else
            echo "Failed to delete target: $TARGET_ID"
        fi
        
        # 잠시 대기 (API 제한 방지)
        sleep 2
    done
    
    echo "Waiting for targets to be fully deleted..."
    sleep 10
fi

# 사용자 확인
read -p "Are you sure you want to delete gateway '$GATEWAY_NAME' (ID: $GATEWAY_ID)? (y/N): " confirm

if [[ $confirm =~ ^[Yy]$ ]]; then
    echo "Deleting gateway..."
    
    # Gateway 삭제 실행
    aws bedrock-agentcore-control delete-gateway \
        --gateway-identifier "$GATEWAY_ID" \
        --region $REGION
    
    if [ $? -eq 0 ]; then
        echo "Successfully initiated deletion of gateway: $GATEWAY_NAME (ID: $GATEWAY_ID)"
        echo "Note: The deletion process may take some time to complete."
    else
        echo "ERROR: Failed to delete gateway: $GATEWAY_NAME (ID: $GATEWAY_ID)"
        echo "You may need to wait longer for targets to be fully deleted, then try again."
        exit 1
    fi
else
    echo "Gateway deletion cancelled."
    exit 0
fi