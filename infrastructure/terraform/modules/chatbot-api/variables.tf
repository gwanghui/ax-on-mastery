# DynamoDB 테이블
variable "retain_on_delete" {
  description = "Whether to retain the table when destroying"
  type        = bool
  default     = false
}

variable "kms_key_arn" {
  description = "ARN of the KMS key for encryption"
  type        = string
  default     = null
}

# GraphQL AppSync
variable "api_name" {
  default = "ChatbotGraphqlApi"
}

variable "cognito_user_pool_id" {
  description = "Cognito User Pool ID"
}

variable "log_retention" {
  description = "CloudWatch log retention period in days"
  type        = number
  default     = 7
}

variable "enable_xray" {
  description = "Enable AWS X-Ray tracing"
  type        = bool
  default     = false
}

variable "is_private" {
  description = "Define if API visibility is private"
  type        = bool
  default     = false
}

# GraphQL 리졸버
variable "vpc_id" {
  description = "VPC ID"
  type        = string
}

# Lambda function
variable "python_runtime" {
  description = "Python runtime version"
  type        = string
  default     = "python3.11"
}

variable "lambda_architecture" {
  description = "Lambda architecture"
  type        = string
  default     = "x86_64"
}

variable "private_subnets" {
}
variable "lambda_powertools_layer_arn" {
}
variable "common_lambda_layer_arn" {
}

variable "default_environment_variables" {
}

variable "config_parameter_name" {
}

variable "x_origin_verify_secret_arn" {}

variable "api_keys_secrets_arn" {}

# WAF Web ACL
variable "llm_rate_per_ip" {
  description = "The maximum number of requests for LLM from a single IP address that are allowed in a ten-minute period"
  type        = number
  default = 100
}

variable "rate_limit_per_ip" {
  description = "The maximum number of requests from a single IP address that are allowed in a ten-minute period"
  type        = number
  default     = 400
}

variable "vpc_nat_public_ips" {}

