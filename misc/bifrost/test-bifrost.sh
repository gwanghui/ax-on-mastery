#!/bin/bash

# Bifrost AI Gateway 테스트 스크립트
# 사전 조건: .envrc에 BIFROST_ENDPOINT가 설정되어 있어야 합니다.

AUTO_YES=false
API_KEY="${BIFROST_API_KEY}"
SKIP_LIST_MODELS=true

while [ $# -gt 0 ]; do
  case "$1" in
    --yes|-y)
      AUTO_YES=true
      shift
      ;;
    --api-key)
      API_KEY="$2"
      shift 2
      ;;
    --skip-list-models)
      SKIP_LIST_MODELS=true
      shift
      ;;
    *)
      shift
      ;;
  esac
done
BASE_URL="${BIFROST_ENDPOINT}"

if [ -z "$BASE_URL" ]; then
  echo "ERROR: BIFROST_ENDPOINT 환경변수가 설정되지 않았습니다."
  exit 1
fi

separator() {
  echo ""
  echo "=========================================="
  echo "  $1"
  echo "=========================================="
}

run_test() {
  separator "$1"
  if [ -n "$2" ]; then
    echo "  $2"
  fi
  if [ "$AUTO_YES" = false ]; then
    read -n 1 -s -r -p ">> 아무 키나 누르면 실행합니다..."
    echo ""
  fi
  echo "------------------------------------------"
}

run_test "1. 헬스 체크 - 서비스 상태 확인" \
  "GET /health"
curl -s "${BASE_URL}/health" | jq . 2>/dev/null || curl -s "${BASE_URL}/health"

if [ "$SKIP_LIST_MODELS" = true ]; then
  separator "2. 모델 목록 조회 [건너뜀: --skip-list-models]"
else
  run_test "2. 모델 목록 조회" \
    "GET /v1/models | x-api-key: ${API_KEY}"
  curl -s "${BASE_URL}/v1/models" \
    -H "x-api-key: ${API_KEY}" | jq . 2>/dev/null || \
  curl -s "${BASE_URL}/v1/models" \
    -H "x-api-key: ${API_KEY}"
fi

run_test "3. 채팅 완성 (비스트리밍) - Claude Sonnet" \
  "POST /v1/chat/completions | 모델: claude-sonnet-4-5 | 프롬프트: '한국어로 인사해 주세요'"
curl -s "${BASE_URL}/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "x-api-key: ${API_KEY}" \
  -d '{
    "model": "bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    "messages": [
      {"role": "user", "content": "한국어로 인사해 주세요. 한 문장으로만 답해 주세요."}
    ],
    "max_tokens": 100
  }' | jq . 2>/dev/null || echo "(위 원본 출력 참조)"

run_test "4. 채팅 완성 (스트리밍) - Claude Sonnet" \
  "POST /v1/chat/completions | stream: true | 프롬프트: '1부터 5까지 한국어로 세어 주세요'"
curl -sN "${BASE_URL}/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "x-api-key: ${API_KEY}" \
  -d '{
    "model": "bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    "messages": [
      {"role": "user", "content": "1부터 5까지 한국어로 세어 주세요."}
    ],
    "max_tokens": 200,
    "stream": true
  }'

run_test "5. 채팅 완성 (Claude Haiku) - 경량 모델 테스트" \
  "POST /v1/chat/completions | 모델: claude-haiku-4-5 | 프롬프트: '2+2는 얼마인가요?'"
curl -s "${BASE_URL}/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "x-api-key: ${API_KEY}" \
  -d '{
    "model": "bedrock/us.anthropic.claude-haiku-4-5-20251001-v1:0",
    "messages": [
      {"role": "user", "content": "2+2는 얼마인가요? 숫자만 답해 주세요."}
    ],
    "max_tokens": 10
  }' | jq . 2>/dev/null || echo "(위 원본 출력 참조)"

run_test "6. 시스템 프롬프트 + 멀티턴 대화" \
  "POST /v1/chat/completions | system: 'JSON 형식 응답' | 멀티턴 3회 | 프롬프트: '일본은요?'"
curl -s "${BASE_URL}/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "x-api-key: ${API_KEY}" \
  -d '{
    "model": "bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    "messages": [
      {"role": "system", "content": "당신은 항상 JSON 형식으로 응답하는 유용한 어시스턴트입니다."},
      {"role": "user", "content": "대한민국의 수도는 어디인가요?"},
      {"role": "assistant", "content": "{\"answer\": \"서울\"}"},
      {"role": "user", "content": "일본은요?"}
    ],
    "max_tokens": 100
  }' | jq . 2>/dev/null || echo "(위 원본 출력 참조)"

run_test "7. Temperature & Top-P (Claude Sonnet 4.5 이상에서는 무시) 파라미터 조정" \
  "POST /v1/chat/completions | temperature: 0.9 | 프롬프트: '구름에 대한 한 줄 시'"
curl -s "${BASE_URL}/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "x-api-key: ${API_KEY}" \
  -d '{
    "model": "bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    "messages": [
      {"role": "user", "content": "구름에 대한 창의적인 한 줄 시를 써 주세요."}
    ],
    "max_tokens": 100,
    "temperature": 0.9
  }' | jq . 2>/dev/null || echo "(위 원본 출력 참조)"

run_test "8. 오류 케이스 - 존재하지 않는 모델 호출" \
  "POST /v1/chat/completions | 모델: bedrock/nonexistent-model (존재하지 않음)"
curl -s "${BASE_URL}/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "x-api-key: ${API_KEY}" \
  -d '{
    "model": "bedrock/nonexistent-model",
    "messages": [
      {"role": "user", "content": "테스트"}
    ],
    "max_tokens": 10
  }' | jq . 2>/dev/null || echo "(위 원본 출력 참조)"

run_test "9. 오류 케이스 - 잘못된 API Key (인증 실패)" \
  "POST /v1/chat/completions | x-api-key: invalid-key (잘못된 키)"
curl -s "${BASE_URL}/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "x-api-key: invalid-key" \
  -d '{
    "model": "bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    "messages": [
      {"role": "user", "content": "테스트"}
    ],
    "max_tokens": 10
  }' | jq . 2>/dev/null || echo "(위 원본 출력 참조)"

separator "테스트 완료"
