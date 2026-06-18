#!/bin/bash

aws dynamodb scan \
    --table-name corporation \
    --attributes-to-get "corp_code" \
    --query "Items[*].corp_code.S" \
    --output text | \
tr '\t' '\n' | \
xargs -t -I {} \
aws dynamodb delete-item \
    --table-name corporation \
    --key '{"corp_code": {"S": "{}"}}'
