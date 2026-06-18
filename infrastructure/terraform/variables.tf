variable "region" {
  description = "AWS region"
  default = "ap-northeast-2"
}
variable "bedrock_region" {
  description = "AWS region for Bedrock"
  default = "us-west-2"
}

variable "environment" {
  description = "Deployment environment (dev, prod)"
}

variable "prefix" {
  description = "Prefix for resources"
}

variable "bedrock_enabled" {
  default = "true"
}

variable "private_website" {
  description = "Determines if the website is private"
}
