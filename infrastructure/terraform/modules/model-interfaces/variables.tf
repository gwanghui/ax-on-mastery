variable "vpc_id" {
}

variable "log_retention" {
  description = "CloudWatch log retention period in days"
  type        = number
  default     = 7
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

variable "chatbot_files_bucket_name" {}
variable "sessions_table_name" {
}
variable "session_by_user_id_index_name" {
}
variable "application_table_name" {
}
variable "api_keys_secrets_arn" {
}
variable "message_topic_arn" {
}
variable "workspaces_table_name" {
}
variable "workspaces_by_object_type_index_name" {
}
variable "open_search_collection_endpoint" {
}

variable "messages_topic_arn" {}
