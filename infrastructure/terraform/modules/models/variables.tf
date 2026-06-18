# 변수 정의
variable "huggingface_api_secret_arn" {
  description = "ARN of the Hugging Face API secret stored in AWS Secrets Manager"
  type        = string
	default     = ""
}

