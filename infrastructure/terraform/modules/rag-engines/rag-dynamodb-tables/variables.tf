# KMS 키 (옵션, 외부에서 제공 가능)
variable "kms_key_arn" {
  description = "ARN of the KMS key for encryption"
  type        = string
  default     = ""
}

variable "retain_on_delete" {
  description = "Flag to retain the DynamoDB table on delete"
  type        = bool
  default     = false
}