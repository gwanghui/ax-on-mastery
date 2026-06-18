# 로그 버킷 생성
variable "retain_on_delete" {
  default = false
}
variable "chatbot_files_bucket_name" {}
variable "upload_bucket_name" {}

variable "cognito_user_pool_id" {}
variable "cognito_user_pool_client_id" {}
variable "graphql_api_url" {}
variable "cognito_federation_enabled" {
  default = false
}
variable "cognito_federation_auto_redirect" {
  default = false
}
variable "rag_enabled" {
  default = true
}

variable "cross_encoder_models" {
  description = "Configuration for cross encoder models"
  type = list(object({
    provider = string
    name     = string
    default  = bool
  }))
  default = [
    {
      provider = "sagemaker"
      name     = "cross-encoder/ms-marco-MiniLM-L12-v2"
      default  = true
    },
    {
      provider = "sagemaker"
      name     = "Dongjin-kr/ko-reranker"
      default  = false
    },
    {
      provider = "sagemaker"
      name     = "BAAI/bge-reranker-v2-m3"
      default  = false
    }
  ]
}

variable "embeddings_models" {
  description = "Configuration for embedding models"
  type = list(object({
    provider   = string
    name       = string
    dimensions = number
    default    = bool
  }))
  default = [
    {
      provider   = "sagemaker"
      name       = "intfloat/multilingual-e5-large"
      dimensions = 1024
      default    = false
    },
    {
      provider   = "sagemaker"
      name       = "sentence-transformers/all-MiniLM-L6-v2"
      dimensions = 384
      default    = false
    },
    {
      provider   = "bedrock"
      name       = "amazon.titan-embed-text-v1"
      dimensions = 1536
      default    = false
    },
    {
      provider   = "bedrock"
      name       = "amazon.titan-embed-text-v2:0"
      dimensions = 1024
      default    = false
    },
    {
      provider   = "bedrock"
      name       = "amazon.titan-embed-image-v1"
      dimensions = 1024
      default    = false
    },
    {
      provider   = "bedrock"
      name       = "cohere.embed-english-v3"
      dimensions = 1024
      default    = false
    },
    {
      provider   = "bedrock"
      name       = "cohere.embed-multilingual-v3"
      dimensions = 1024
      default    = true
    },
    {
      provider   = "openai"
      name       = "text-embedding-ada-002"
      dimensions = 1536
      default    = false
    }
  ]
}

variable "private_website" {
  default = false
}
