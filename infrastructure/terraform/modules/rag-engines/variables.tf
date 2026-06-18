variable "config" {
  description = "Global shared configuration"
}

variable "vpc_id" {
  description = "VPC ID for OpenSearch Vector"
  type        = string
}

variable "vpc_cidr_block" {
  description = "VPC CIDR block for OpenSearch Vector"
  type        = string
}

variable "private_subnets" {
  description = "List of private subnet IDs"
  type = list(string)
}

# Private Isolated Subnets for OpenSearch Vector
variable "isolated_subnets" {
  description = "List of private isolated subnet IDs"
  type = list(string)
}

variable "lambda_powertools_layer_arn" {
  description = "PowerTools Lambda Layer ARN"
  type = string
}

variable "common_lambda_layer_arn" {
  description = "Common Lambda Layer ARN"
  type = string
}

variable "default_environment_variables" {
  description = "Default environment variables"
  type = map(string)
  default = {}
}
