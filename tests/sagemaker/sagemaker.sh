#!/bin/bash

SAGEMAKER_RAG_MODELS_ENDPOINT="https://runtime.sagemaker.ap-northeast-2.amazonaws.com/endpoints/RagEnginesSageMakerModelMultiADBBFEndpointD2417F26-PZ9UoHgfFGOT/invocations"
MODEL_NAME="ko-reranker"
INPUT="프랑스의 수도는?"
PASSAGES=("파리는 프랑스의 수도입니다." "벨기에의 수도는 브뤼셀입니다.")

curl -X POST \
  "$SAGEMAKER_RAG_MODELS_ENDPOINT" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "cross-encoder",
    "model": "'"${MODEL_NAME}"'",
    "input": "'"${INPUT}"'",
    "passages": '"$(printf '%s\n' "${PASSAGES[@]}" | jq -R . | jq -s .)"'
  }'
