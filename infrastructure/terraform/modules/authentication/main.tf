module "cognito_user_pool" {
  source            = "lgallard/cognito-user-pool/aws"
  user_pool_name    = "AuthenticationUserPool"
  alias_attributes = ["email"]
  auto_verified_attributes = ["email"]
  mfa_configuration = "OPTIONAL"
  password_policy = {
    minimum_length                   = 8
    require_uppercase                = true
    require_lowercase                = true
    require_numbers                  = true
    require_symbols                  = true
    password_history_size            = 10
    temporary_password_validity_days = 7
  }
  deletion_protection = var.retain_on_delete ? "ACTIVE" : "INACTIVE"
  recovery_mechanisms = [
    {
      name     = "verified_email"
      priority = 1
    }
  ]
}

resource "aws_cognito_user_group" "admin" {
  name         = "admin"
  description  = "Administrators group"
  user_pool_id = module.cognito_user_pool.id
}

resource "aws_cognito_user_group" "workspace_manager" {
  name         = "workspace_manager"
  description  = "Workspace managers group"
  user_pool_id = module.cognito_user_pool.id
}

resource "aws_cognito_user_group" "user" {
  name         = "user"
  description  = "User group"
  user_pool_id = module.cognito_user_pool.id
}

resource "aws_cognito_user_pool_client" "user_pool_client" {
  name            = "AuthenticationUserPoolClient"
  user_pool_id    = module.cognito_user_pool.id
  generate_secret = false

  explicit_auth_flows = [
    "ALLOW_ADMIN_USER_PASSWORD_AUTH",
    "ALLOW_USER_PASSWORD_AUTH",
    "ALLOW_USER_SRP_AUTH",
    "ALLOW_REFRESH_TOKEN_AUTH"
    # "ALLOW_CUSTOM_AUTH",
  ]
}

// Optional resources below.

# Cognito Domain 설정 (Optional)
resource "aws_cognito_user_pool_domain" "cognito_domain" {
  count = var.enable_cognito_federation && var.cognito_domain != "" ? 1 : 0

  domain       = var.cognito_domain
  user_pool_id = module.cognito_user_pool.id
}

resource "aws_iam_role" "lambda_role_update_client" {
  count = var.enable_cognito_federation ? 1 : 0

  name = "LambdaRoleUpdateClient"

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

# IAM Policy for Lambda to Update Cognito User Pool Client
resource "aws_iam_policy" "update_user_pool_client_policy" {
  count = var.enable_cognito_federation ? 1 : 0

  name = "UpdateUserPoolClientPolicy"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = "cognito-idp:UpdateUserPoolClient"
        Resource = [
          "arn:aws:cognito-idp:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:userpool/${module.cognito_user_pool.id}",
          "arn:aws:cognito-idp:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:userpool/${module.cognito_user_pool.id}/client/*"
        ]
      },
      {
        Effect   = "Allow"
        Action = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "update_user_pool_client_attachment" {
  count = var.enable_cognito_federation ? 1 : 0

  role       = aws_iam_role.lambda_role_update_client[0].name
  policy_arn = aws_iam_policy.update_user_pool_client_policy[0].arn
}

# Lambda Function for Updating Cognito User Pool Client
resource "aws_lambda_function" "update_user_pool_client" {
  count = var.enable_cognito_federation ? 1 : 0

  function_name = "UpdateUserPoolClientLambda"
  handler       = "index.handler"
  runtime       = "nodejs22.x"
  role          = aws_iam_role.lambda_role_update_client[0].arn
  filename      = "${path.module}/lambda/updateUserPoolClient/index.js"
  source_code_hash = filebase64sha256("${path.module}/lambda/updateUserPoolClient/index.js")

  environment {
    variables = {
      USER_POOL_ID        = module.cognito_user_pool.id
      USER_POOL_CLIENT_ID = aws_cognito_user_pool_client.user_pool_client.id
    }
  }

  description = "Updates the Cognito User Pool Client settings"
  timeout     = 60
}

# CloudWatch Log Group for Lambda
resource "aws_cloudwatch_log_group" "lambda_update_user_pool_client_log_group" {
  count = var.enable_cognito_federation ? 1 : 0

  name              = "/aws/lambda/${aws_lambda_function.update_user_pool_client[0].function_name}"
  retention_in_days = var.log_retention_days
}
