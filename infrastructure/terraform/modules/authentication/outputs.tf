output "cognito_user_pool_id" {
  description = "Cognito User Pool ID"
  value       = module.cognito_user_pool.id
}

output "cognito_user_pool_arn" {
  description = "The ARN of the Cognito User Pool"
  value       = module.cognito_user_pool.arn
}

output "cognito_user_pool_client_id" {
  description = "The ID of the Cognito User Pool Client"
  value       = aws_cognito_user_pool_client.user_pool_client.id
}

output "cognito_domain" {
  description = "The Cognito Domain name"
  value       = var.enable_cognito_federation ? aws_cognito_user_pool_domain.cognito_domain[0].domain : null
}
