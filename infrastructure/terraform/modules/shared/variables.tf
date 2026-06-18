variable "environment" {
  type        = string
  description = "Deployment environment (dev, prod)"
}

variable "config_file" {
  description = "Path to the configuration JSON file"
  type        = string
  default     = null  # Will be set based on environment
}

variable "vpc_cidr_block" {
  default = "10.0.0.0/16"
}

variable "bedrock_enabled" {
  type        = bool
  default     = "true"
  description = "Whether Bedrock is enabled"
}

variable "bedrock_region" {
  default = "us-west-2"
}

variable "private_website" {
  type        = bool
  default     = "false"
  description = "Determines if the website is private"
}

variable "aurora_enabled" {
  type        = bool
  default     = true
  description = "Whether Aurora RAG engine is enabled"
}

variable "opensearch_enabled" {
  type        = bool
  default     = true
  description = "Whether OpenSearch RAG engine is enabled"
}

variable "python_runtime" {
  type    = string
  default = "3.12"
}

variable "lambda_architecture" {
  type        = string
  description = "Lambda architecture (x86_64 or arm64)"
  default     = "x86_64"
}

variable "powertools_layer_version" {
  type        = number
  description = "Version number for the AWS Lambda Powertools layer"
  default     = 2
}

# AWS Secrets Manager Secret
variable "x_origin_verify_secret_name" {
  default = "X-Origin-Verify-Secret"
}

# AWS Secrets Manager Secret 생성
variable "api_keys_secret_name" {
  default = "Api-Keys-Secret"
}
