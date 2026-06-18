# OIDC Provider 등록 (조건부 생성)
resource "aws_cognito_identity_provider" "oidc" {
  count = var.enable_cognito_federation && var.custom_provider_type == "OIDC" ? 1 : 0

  provider_name = var.oidc_provider_name
  user_pool_id  = module.cognito_user_pool.id
  provider_type = "OIDC"

  provider_details = {
    client_id        = var.oidc_client_id
    client_secret = "secret"  # 초기 Secret 설정
    issuer           = var.oidc_issuer_url
    authorize_scopes = "openid email profile"
  }

  attribute_mapping = {
    email                 = "email"
    email_verified        = "email_verified"
    profile               = "profile"
    "custom:chatbot_role" = "custom:chatbot_role"
  }
}

# IAM Role for Lambda to update OIDC secret (조건부 생성)
resource "aws_iam_role" "lambda_role_update_oidc_secret" {
  count = var.enable_cognito_federation && var.custom_provider_type == "OIDC" ? 1 : 0

  name = "lambdaRoleUpdateOidcSecret"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = { Service = "lambda.amazonaws.com" }
      }
    ]
  })
}

# IAM Policy for Lambda to Update Identity Provider
resource "aws_iam_policy" "update_oidc_provider_policy" {
  count = var.enable_cognito_federation && var.custom_provider_type == "OIDC" ? 1 : 0

  name = "UpdateOIDCProviderPolicy"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action = ["cognito-idp:UpdateIdentityProvider", "cognito-idp:DescribeIdentityProvider"]
        Resource = "arn:aws:cognito-idp:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:userpool/${module.cognito_user_pool.id}"
      },
      {
        Effect   = "Allow"
        Action = ["secretsmanager:GetSecretValue"]
        Resource = var.oidc_secret_arn
      },
      {
        Effect   = "Allow"
        Action = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "*"
      }
    ]
  })
}

# Attach Policy to IAM Role (조건부 생성)
resource "aws_iam_role_policy_attachment" "update_oidc_provider_attachment" {
  count = var.enable_cognito_federation && var.custom_provider_type == "OIDC" ? 1 : 0

  role       = aws_iam_role.lambda_role_update_oidc_secret[0].name
  policy_arn = aws_iam_policy.update_oidc_provider_policy[0].arn
}

# Lambda Function to Update OIDC Secret (조건부 생성)
resource "aws_lambda_function" "update_oidc_secret" {
  count = var.enable_cognito_federation && var.custom_provider_type == "OIDC" ? 1 : 0

  function_name = "OIDCSecretsHandler"
  handler       = "index.handler"
  runtime       = "nodejs22.x"
  role          = aws_iam_role.lambda_role_update_oidc_secret[0].arn
  filename      = "${path.module}/lambda/updateOidcSecret/index.js"
  source_code_hash = filebase64sha256("${path.module}/lambda/updateOidcSecret/index.js")

  environment {
    variables = {
      USER_POOL_ID        = module.cognito_user_pool.id
      USER_POOL_CLIENT_ID = aws_cognito_user_pool_client.user_pool_client.id
      SECRET_ARN          = var.oidc_secret_arn
    }
  }

  description = "Updates OIDC secret"
  timeout     = 10
}

# CloudWatch Log Group for Lambda (조건부 생성)
resource "aws_cloudwatch_log_group" "lambda_update_oidc_secret_log_group" {
  count = var.enable_cognito_federation && var.custom_provider_type == "OIDC" ? 1 : 0

  name              = "/aws/lambda/${aws_lambda_function.update_oidc_secret[0].function_name}"
  retention_in_days = var.log_retention_days
}

# AWS Custom Resource for invoking Lambda to update OIDC secret (조건부 생성)
resource "aws_lambda_invocation" "update_oidc_secret_invocation" {
  count = var.enable_cognito_federation && var.custom_provider_type == "OIDC" ? 1 : 0

  function_name = aws_lambda_function.update_oidc_secret[0].function_name

  input = jsonencode({
    UserPoolId   = module.cognito_user_pool.id
    ProviderName = aws_cognito_identity_provider.oidc[0].provider_name
    SecretId     = var.oidc_secret_arn
  })
}
