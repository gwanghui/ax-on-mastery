# AWS Secrets Manager에서 기존 Hugging Face API 토큰 참조
data "aws_secretsmanager_secret" "hf_token_secret" {
  count = var.huggingface_api_secret_arn != "" ? 1 : 0
  arn = var.huggingface_api_secret_arn
}

data "aws_secretsmanager_secret_version" "hf_token_secret_version" {
  count = var.huggingface_api_secret_arn != "" ? 1 : 0
  secret_id = data.aws_secretsmanager_secret.hf_token_secret[0].id
}

# Hugging Face API 토큰을 안전하게 참조
locals {
  hf_token_secret_value = var.huggingface_api_secret_arn != "" ? data.aws_secretsmanager_secret_version.hf_token_secret_version[0].secret_string : ""
}

// (2025-02-23) 여기부터는 모든 경우를 지원하는 리소스가 아닌 일반적으로 필요로 하는 리소스에 대해서만 로직을 작성할 것.

# SageMaker 실행을 위한 IAM 역할
# resource "aws_iam_role" "sagemaker_execution_role" {
#   name = "sagemaker-execution-role"

#   assume_role_policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [
#       {
#         Effect = "Allow"
#         Principal = {
#           Service = "sagemaker.amazonaws.com"
#         }
#         Action = "sts:AssumeRole"
#       }
#     ]
#   })
# }
