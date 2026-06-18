locals {
  sagemaker_embedding_models = [
    for model in var.config.rag.embeddingsModels : model
    if model.provider == "sagemaker"
  ]

  sagemaker_cross_encoder_models = [
    for model in var.config.rag.crossEncoderModels : model
    if model.provider == "sagemaker"
  ]
}

#==============================================================================

# 변수 정의
variable "vpc_id" {}
variable "region" {}
variable "log_retention" {}
variable "kms_key_arn" {}
variable "retain_on_delete" {}
variable "sagemaker_embeddings_model_ids" {
  type = list(string)
}
variable "sagemaker_cross_encoder_model_ids" {
  type = list(string)
}

# IAM 역할 생성
resource "aws_iam_role" "sagemaker_role" {
  name = "SageMakerExecutionRole"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "sagemaker.amazonaws.com"
        }
      }
    ]
  })
}

# Attache SageMakerFullAccess policy to the role
resource "aws_iam_policy_attachment" "sagemaker_managed_policy" {
  name       = "SageMakerFullAccess"
  roles      = [aws_iam_role.sagemaker_role.name]
  policy_arn = "arn:aws:iam::aws:policy/AmazonSageMakerFullAccess"
}

# Allow S3 and KMS access to the role
resource "aws_iam_policy" "sagemaker_custom_policy" {
  name        = "SageMakerCustomPolicy"
  description = "Allow S3 and KMS access for SageMaker"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = [
          "s3:GetObject*",
          "s3:GetObject*",
          "s3:List*"
        ]
        Effect   = "Allow"
        Resource = "*"
      },
      {
        Action = [
          "kms:Decrypt",
          "kms:DescribeKey"
        ]
        Effect   = "Allow"
        Resource = "*"
      }
    ]
  }
  )
}

# Attach the custom policy to the role.
resource "aws_iam_role_policy_attachment" "sagemaker_custom_policy" {
  policy_arn = aws_iam_policy.sagemaker_custom_policy.arn
  role       = aws_iam_role.sagemaker_role.name
}

# SageMaker 모델 생성
resource "aws_sagemaker_model" "custom_model" {
  name = "AXOG-Custom-Model"
  execution_role_arn = aws_iam_role.sagemaker_role.arn

  primary_container {
    image = "${var.region}.amazonaws.com/sagemaker-inference:latest"
    mode  = "SingleModel"

    # 코드 설정
    environment = {
      SAGEMAKER_PROGRAM      = "inference.py"
      SAGEMAKER_SUBMIT_DIRECTORY = "code/"
    }
  }

  vpc_config {
    subnets = data.aws_subnet_ids.private.ids
    security_group_ids = [aws_security_group.sagemaker.id]
  }
}

# SageMaker 엔드포인트 설정
resource "aws_sagemaker_endpoint_configuration" "custom_endpoint_config" {
  name = "custom-endpoint-config"

  production_variants {
    variant_name           = "AllTraffic"
    model_name            = aws_sagemaker_model.custom_model.name
    # (2025-05-03) 크로스인코더 모델의 인스턴스 타입 조정 - 비용 최적화
    instance_type         = "ml.g4dn.xlarge"
    # instance_type         = "ml.c5.2xlarge"
    initial_instance_count = 1
  }

  kms_key_arn = var.kms_key_arn
}

# SageMaker 엔드포인트
resource "aws_sagemaker_endpoint" "custom_endpoint" {
  name                 = "custom-endpoint"
  endpoint_config_name = aws_sagemaker_endpoint_configuration.custom_endpoint_config.name

  tags = {
    Name = "custom-endpoint"
  }

  lifecycle {
    prevent_destroy = var.retain_on_delete
  }
}

# CloudWatch 로그 그룹
resource "aws_cloudwatch_log_group" "sagemaker_logs" {
  name              = "/aws/sagemaker/endpoint/custom-endpoint"
  retention_in_days = var.log_retention
  kms_key_id       = var.kms_key_arn
}

# Security Group
resource "aws_security_group" "sagemaker" {
  name        = "sagemaker-endpoint-sg"
  description = "Security group for SageMaker endpoint"
  vpc_id      = var.vpc_id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
