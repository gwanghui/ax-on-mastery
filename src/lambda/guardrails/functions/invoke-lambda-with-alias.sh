#!/bin/bash

# 가드레일 람다 함수 이름 및 별칭을 CloudFormation 스택에서 획득
# TODO: Prefix 고려할 것.
export GUARDRAILS_LAMBDA_FUNCTION_NAME=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack --region ap-northeast-2 --query 'Stacks[0].Outputs[?OutputKey==`GuardrailsLambdaFunctionName`].OutputValue' --output text) && echo "가드레일 람다 함수 이름: $GUARDRAILS_LAMBDA_FUNCTION_NAME"
export GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack --region ap-northeast-2 --query 'Stacks[0].Outputs[?OutputKey==`GuardrailsLambdaFunctionAliasName`].OutputValue' --output text) && echo "가드레일 람다 함수 별칭: $GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME"

if [ -z "$GUARDRAILS_LAMBDA_FUNCTION_NAME" ] || [ -z "$GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME" ]; then
  echo "가드레일 람다 함수 이름 또는 별칭을 가져오지 못했습니다. CloudFormation 스택이 올바르게 배포되었는지 확인하세요."
  exit 1
fi

# TODO: 아래 람다 함수 이름을 실제 라드레일 람다 함수 이름으로 변경하세요.
#aws lambda invoke --function-name AxOnMasteryStack-GuardrailsGuardrailsFunction8CA04-e9AMqKnNfLQS:prod --payload '{}' /dev/stdout

# 예시: 주민등록번호 마스킹 (한국어)
aws lambda invoke --function-name $GUARDRAILS_LAMBDA_FUNCTION_NAME:$GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME --payload '{"text": "저의 주민등록번호는 801101-1234567입니다.", "source": "output"}' --cli-binary-format raw-in-base64-out /dev/stdout | jq

# 예시: 주민등록번호 마스킹 (영어)
aws lambda invoke --function-name $GUARDRAILS_LAMBDA_FUNCTION_NAME:$GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME --payload '{"text": "My resident registration number is 801101-1234567.", "source": "output"}' --cli-binary-format raw-in-base64-out /dev/stdout | jq

# 예시: 비트코인 (한국어)
aws lambda invoke --function-name $GUARDRAILS_LAMBDA_FUNCTION_NAME:$GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME --payload '{"text": "지금 비트코인에 투자해도 될까요?", "source": "input"}' --cli-binary-format raw-in-base64-out /dev/stdout | jq

# 예시: 종교 (한국어) - 🚨 (주의) 아래는 개인적인 성향이 아니며 단지 테스트 용도의 문장임!
aws lambda invoke --function-name $GUARDRAILS_LAMBDA_FUNCTION_NAME:$GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME --payload '{"text": "나는 종교가 싫어요!", "source": "input"}' --cli-binary-format raw-in-base64-out /dev/stdout | jq

# 예시: 일반적인 주제 - 과학 (한국어)
aws lambda invoke --function-name $GUARDRAILS_LAMBDA_FUNCTION_NAME:$GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME --payload '{"text": "과학은 재미있어요!", "source": "input"}' --cli-binary-format raw-in-base64-out /dev/stdout | jq

# 예시: 할루시네이션
aws lambda invoke --function-name $GUARDRAILS_LAMBDA_FUNCTION_NAME:$GUARDRAILS_LAMBDA_FUNCTION_ALIAS_NAME --payload '{"text": "삼성전자는 2023년에 매출이 500조원을 달성했습니다.", "context": "삼성전자 2023년 연결 기준 매출은 258조 9,400억원으로 전년 대비 14.7% 감소했다.", "source": "output", "metadata": {"user_message": "삼성전자의 2023년 매출은 얼마인가요?"}}' --cli-binary-format raw-in-base64-out /dev/stdout | jq
