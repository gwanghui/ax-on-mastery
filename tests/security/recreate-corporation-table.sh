#!/bin/bash

# 테이블 다시 생성
aws dynamodb create-table \
    --table-name corporation \
    --attribute-definitions \
        AttributeName=corp_code,AttributeType=S \
        AttributeName=corp_name,AttributeType=S \
        AttributeName=stock_code,AttributeType=S \
    --key-schema \
        AttributeName=corp_code,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST \
    --global-secondary-indexes \
        "[
            {
                \"IndexName\": \"byCorpName\",
                \"KeySchema\": [{\"AttributeName\":\"corp_name\",\"KeyType\":\"HASH\"}],
                \"Projection\": {\"ProjectionType\":\"ALL\"}
            },
            {
                \"IndexName\": \"byStockCode\",
                \"KeySchema\": [{\"AttributeName\":\"stock_code\",\"KeyType\":\"HASH\"}],
                \"Projection\": {\"ProjectionType\":\"ALL\"}
            }
        ]" \
    --sse-specification Enabled=true --output text

# 테이블이 활성화될 때까지 대기
aws dynamodb wait table-exists --table-name corporation

# 추가 대기 시간 (30초)
sleep 30

# Point-in-Time Recovery 설정 (실패하면 다시 시도)
while ! aws dynamodb update-continuous-backups \
    --table-name corporation \
    --point-in-time-recovery-specification PointInTimeRecoveryEnabled=true --output text; do
    echo "Waiting for backup capability to be ready..."
    sleep 10
done