variable "opensearch_collection_name" {
  description = "The name of OpenSearch Serverless collection"
  type        = string
  default     = "genaichatbot-workspaces"
}

variable "opensearch_additional_search_collection_name" {
  description = "The name of OpenSearch Serverless additional search collection"
    type        = string
  default = "axog-additional-search"
}

variable "vpc_id" {
  description = "VPC ID"
  type        = string
}

variable "vpc_cidr_block" {
  description = "VPC CIDR block"
  type        = string
}

# Private Subnets for OpenSearch Vector creation lambda or others.
variable "private_subnets" {
  description = "List of private subnet IDs"
  type = list(string)
}

# Isolated Subnets for OpenSearch Vector
variable "isolated_subnets" {
  description = "List of isolated subnet IDs"
  type = list(string)
}

variable "opensearch_collection_allow_from_public" {
  description = "Allow public access to OpenSearch collection"
  type        = bool
  default     = true
}

variable "opensearch_dashboard_allow_from_public" {
  description = "Allow public access to OpenSearch dashboard"
  type        = bool
  default     = true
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

variable "lambda_powertools_layer_arn" {
  description = "PowerTools Lambda Layer ARN"
}

variable "common_lambda_layer_arn" {
  description = "Common Lambda Layer ARN"
  type        = string
}

variable "default_environment_variables" {
  description = "Default environment variables"
  type = map(string)
  default = {}
}

variable "workspaces_table_name" {
  description = "Workspaces DynamoDB table name"
  type        = string
}

variable "workspaces_by_object_type_index_name" {
  description = "Workspaces DynamoDB table index name"
  type        = string
}
