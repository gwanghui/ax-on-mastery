locals {
  config_file_path = coalesce(
    var.config_file,
    "${path.root}/configs/${var.environment}.json"
  )
  config = jsondecode(file(local.config_file_path))

  vpc_cidr        = var.vpc_cidr_block
  azs = ["ap-northeast-2a", "ap-northeast-2c"]
  bedrock_enabled = var.bedrock_enabled == "true"
  supported_bedrock_regions = [
    "ap-northeast-1",
    "ap-northeast-2",
    "ap-southeast-1",
    "ap-southeast-2",
    "eu-central-1",
    "eu-west-3",
    "us-east-1",
    "us-west-2"
  ]
  bedrock_region           = var.bedrock_region
  create_bedrock_endpoints = var.private_website && var.bedrock_enabled && contains(local.supported_bedrock_regions, data.aws_region.current.name)
  create_rag_endpoints     = var.private_website && (var.aurora_enabled || var.opensearch_enabled)
}

module "vpc" {
  source = "terraform-aws-modules/vpc/aws"
  version = "5.19.0"

  # Basic information
  name = "AXOG-VPC"
  cidr = var.vpc_cidr_block

  igw_tags = {
    Name = "AXOG-IGW"
  }

  azs = local.azs

  # 자동 CIDR 할당
  public_subnets = [
    for index in range(length(local.azs)) :
    cidrsubnet(local.vpc_cidr, 8, index)
  ]

  private_subnets = [
    for index in range(length(local.azs)) :
    cidrsubnet(local.vpc_cidr, 8, index + length(local.azs))
  ]

  # Isolated subnets.
  database_subnets = [
    for index in range(length(local.azs)) :
    cidrsubnet(local.vpc_cidr, 8, index + (2 * length(local.azs)))
  ]
  create_database_subnet_route_table = true

  enable_nat_gateway     = true
  single_nat_gateway     = true
  one_nat_gateway_per_az = false
  reuse_nat_ips          = false
  nat_gateway_tags = {
    Name = "AXOG-NAT-Gateway"
  }

  enable_dns_support   = true
  enable_dns_hostnames = true

  public_subnet_tags = {
    "Name" = "AXOG-Subnet-Public"
    "Type" = "Public"
  }
  private_subnet_tags = {
    "Name" = "AXOG-Subnet-Private"
    "Type" = "Private"
  }
  database_subnet_tags = {
    "Name" = "AXOG-Subnet-Isolated"
    "Type" = "Isolated"
  }

  # Private 서브넷을 위한 라우팅 테이블 설정
  manage_default_route_table = true
  default_route_table_tags = { Name = "AXOG-RT-Default" }
  public_route_table_tags = { Name = "AXOG-RT-Public" }
  private_route_table_tags = { Name = "AXOG-RT-Private" }
  database_route_table_tags = { Name = "AXOG-RT-Isolated" }

  map_public_ip_on_launch = true

  tags = {
    Name = "AXOG-VPC"
  }
}

// S3 게이트웨이 엔드포인트
resource "aws_vpc_endpoint" "s3_gateway" {
  vpc_id          = module.vpc.vpc_id
  service_name    = "com.amazonaws.${data.aws_region.current.name}.s3"
  route_table_ids = module.vpc.database_route_table_ids

  tags = {
    Name = "S3 Gateway VPC Endpoint"
  }
}

resource "aws_security_group" "interface_security_group" {
  name        = "allow_all_traffic_from_vpc"
  description = "Allow all inbound and outbound traffic"
  vpc_id      = module.vpc.vpc_id

  ingress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    cidr_blocks = [local.vpc_cidr]
  }

  egress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "AllowAllTraffic"
  }
}

// S3 인터페이스 엔드포인트
resource "aws_vpc_endpoint" "s3_interface" {
  vpc_id              = module.vpc.vpc_id
  service_name        = "com.amazonaws.${data.aws_region.current.name}.s3"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true

  security_group_ids = [aws_security_group.interface_security_group.id]

  tags = {
    Name = "S3 Interface VPC Endpoint"
  }
}

// DynamoDB 게이트웨이 엔드포인트
resource "aws_vpc_endpoint" "dynamodb" {
  vpc_id          = module.vpc.vpc_id
  service_name    = "com.amazonaws.${data.aws_region.current.name}.dynamodb"
  route_table_ids = module.vpc.database_route_table_ids

  tags = {
    Name = "DynamoDB Gateway VPC Endpoint"
  }
}

// Secrets Manager 인터페이스 엔드포인트
resource "aws_vpc_endpoint" "secrets_manager" {
  vpc_id              = module.vpc.vpc_id
  service_name        = "com.amazonaws.${data.aws_region.current.name}.secretsmanager"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true

  security_group_ids = [aws_security_group.interface_security_group.id]

  tags = {
    Name = "Secrets Manager Interface VPC Endpoint"
  }
}

// SageMaker 런타임 인터페이스 엔드포인트
resource "aws_vpc_endpoint" "sagemaker_runtime" {
  vpc_id              = module.vpc.vpc_id
  service_name        = "com.amazonaws.${data.aws_region.current.name}.sagemaker.runtime"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true

  security_group_ids = [aws_security_group.interface_security_group.id]

  tags = {
    Name = "SageMaker Runtime Interface VPC Endpoint"
  }
}

// 만약 private_website = true 이면, Private Website를 위한 VPC 엔드포인트들을 생성
locals {
  private_website_endpoints = {
    appsync       = "com.amazonaws.${data.aws_region.current.name}.appsync"
    lambda        = "com.amazonaws.${data.aws_region.current.name}.lambda"
    sns           = "com.amazonaws.${data.aws_region.current.name}.sns"
    stepfunctions = "com.amazonaws.${data.aws_region.current.name}.states"
    ssm           = "com.amazonaws.${data.aws_region.current.name}.ssm"
    kms           = "com.amazonaws.${data.aws_region.current.name}.kms"
  }
}

resource "aws_vpc_endpoint" "private_website_endpoints" {
  for_each = var.private_website ? local.private_website_endpoints : {}

  vpc_id            = module.vpc.vpc_id
  service_name      = each.value
  vpc_endpoint_type = "Interface"

  security_group_ids = [aws_security_group.interface_security_group.id]

  tags = {
    Name = "${title(replace(each.key, "_", " "))} Interface VPC Endpoint"
  }
}

# Bedrock 리전과 리전이 다른 경우 에러 발생
resource "null_resource" "region_check" {
  count = local.create_bedrock_endpoints ? 1 : 0

  lifecycle {
    precondition {
      condition     = var.bedrock_region == data.aws_region.current.name
      error_message = "Bedrock is only supported in the same region as the resource region when using private website (Bedrock region: ${var.bedrock_region}, resource region: ${data.aws_region.current.name})."
    }
  }
}

# Bedrock VPC Endpoint
resource "aws_vpc_endpoint" "bedrock" {
  count               = local.create_bedrock_endpoints ? 1 : 0
  vpc_id              = module.vpc.vpc_id
  service_name        = "com.amazonaws.${data.aws_region.current.name}.bedrock"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  security_group_ids = [aws_security_group.interface_security_group.id]
}

# Bedrock Runtime VPC Endpoint
resource "aws_vpc_endpoint" "bedrock_runtime" {
  count               = local.create_bedrock_endpoints ? 1 : 0
  vpc_id              = module.vpc.vpc_id
  service_name        = "com.amazonaws.${data.aws_region.current.name}.bedrock-runtime"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  security_group_ids = [aws_security_group.interface_security_group.id]
}

# ECS VPC Endpoint
resource "aws_vpc_endpoint" "ecs" {
  count               = local.create_rag_endpoints ? 1 : 0
  vpc_id              = module.vpc.vpc_id
  service_name        = "com.amazonaws.${data.aws_region.current.name}.ecs"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  security_group_ids = [aws_security_group.interface_security_group.id]
}

# Batch VPC Endpoint
resource "aws_vpc_endpoint" "batch" {
  count               = local.create_rag_endpoints ? 1 : 0
  vpc_id              = module.vpc.vpc_id
  service_name        = "com.amazonaws.${data.aws_region.current.name}.batch"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  security_group_ids = [aws_security_group.interface_security_group.id]
}

# EC2 VPC Endpoint
resource "aws_vpc_endpoint" "ec2" {
  count = local.create_rag_endpoints ? 1 : 0

  vpc_id              = module.vpc.vpc_id
  service_name        = "com.amazonaws.${data.aws_region.current.name}.ec2"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  security_group_ids = [aws_security_group.interface_security_group.id]
}

# SSM Parameter 생성
resource "aws_ssm_parameter" "config" {
  name = "AXOG-Shared-Config"
  type = "String"
  value = jsonencode(local.config)
}

locals {
  tmp_dir = (
    fileexists("C:/Windows")
    ? replace("${path.module}/.axog", "/", "\\") # Windows
    : "${path.module}/.axog"                     # Linux/MacOS
  )
  project_hash = substr(sha256(path.module), 0, 8)
  common_lambda_layer_tmp_dir                     = "${abspath(local.tmp_dir)}/terraform-common-lambda-layer-${local.project_hash}"
  common_lambda_layer_code_dir_suffix             = "common"
  common_lambda_layer_code_dir                    = "${abspath(path.module)}/layers/${local.common_lambda_layer_code_dir_suffix}"

  common_lambda_layer_code_hash =  sha1(join("", [
    for f in fileset(local.common_lambda_layer_code_dir, "**/*") :
    filesha1("${local.common_lambda_layer_code_dir}/${f}")
  ]))
  # 디렉토리가 없거나 비어있을 때는 고정된 SHA1 해시값 사용
  # common_lambda_layer_output_dir_exists = fileexists("${local.common_lambda_layer_tmp_dir}/.")
  empty_hash = "da39a3ee5e6b4b0d3255bfef95601890afd80709"  # 빈 문자열의 SHA1 해시
  # common_lambda_layer_output_hash = local.common_lambda_layer_output_dir_exists ? (
  #   length(fileset(local.common_lambda_layer_tmp_dir, "**/*")) > 0 ? (
  # sha1(join("", [
  #   for f in fileset(local.common_lambda_layer_tmp_dir, "**/*")
  #   : filesha1("${local.common_lambda_layer_tmp_dir}/${f}")
  # ]))
  # ) : local.empty_hash
  # ) : local.empty_hash

  # 디렉토리 상태 확인 함수
  common_lambda_layer_output_dir_check = {
    exists = can(fileset("${local.common_lambda_layer_tmp_dir}/asset-output", "**/*"))
    empty  = length(try(fileset("${local.common_lambda_layer_tmp_dir}/asset-output", "**/*"), [])) == 0
  }

  # 조건부 해시 생성
  # common_lambda_layer_output_hash_dir_checked = (
  #   !local.common_lambda_layer_output_dir_check.exists || local.common_lambda_layer_output_dir_check.empty ?
  #   local.empty_hash :
  #   try(local.common_lambda_layer_code_hash, local.empty_hash)
  # )
  common_lambda_layer_output_hash = local.common_lambda_layer_output_dir_check.exists ? (
      length(fileset("${local.common_lambda_layer_tmp_dir}/asset-output", "**/*")) > 0 ? (
        sha1(join("", [
            for f in fileset("${local.common_lambda_layer_tmp_dir}/asset-output", "**/*")
            : filesha1("${local.common_lambda_layer_tmp_dir}/asset-output/${f}")
          ]
        )
      )
    ) : local.empty_hash
  ) : local.empty_hash

  # 파이썬 패키지 번들링 디렉터리 외부에 위치해야 함 -> 해시값 변경 방지
  hash_file = abspath("${path.module}/.last_hash_common_lambda_layer")
  # hash_file = abspath("${local.common_lambda_layer_tmp_dir}/.last_hash_common_lambda_layer")
  # 저장된 해시값 읽기 (파일이 없으면 empty_hash 사용)
  saved_hash = can(file(local.hash_file)) ? trimspace(file(local.hash_file)) : local.empty_hash

  python_runtime_version = "3.12"
  # lambda_python_image   = "amazon/aws-lambda-python:3.12"
  # lambda_python_image   = "public.ecr.aws/sam/build-python${local.python_runtime_version}:latest"
  # public.ecr.aws/sam/build-python3.11:latest-x86_64
  # lambda_python_image   = "public.ecr.aws/sam/build-python${local.python_runtime_version}:latest-x86_64"
  lambda_python_image   = "public.ecr.aws/lambda/python:3.12"
}

# Lambda Layer를 위한 S3 버킷 생성
resource "aws_s3_bucket" "common_lambda_layer_bucket" {
  bucket = "ax-on-mastery-common-lambda-layer-${data.aws_caller_identity.current.account_id}"
}

# Python 패키지 설치 및 정리
# (참고)람다 레이어는 해당 아키텍처 툴체인 환경에서: https://repost.aws/knowledge-center/lambda-import-module-error-python
resource "null_resource" "pip_install" {
  triggers = {
    # requirements = filemd5("${path.module}/layers/common/requirements.txt")
    # directory_state = local.common_lambda_layer_output_hash
    # saved_hash = local.saved_hash     # 저장된 해시값만 사용
    # code_hash = local.common_lambda_layer_code_hash
    last_run = timestamp()
  }

  provisioner "local-exec" {
    command = <<EOF
      set -e
      # if [ "${trimspace(local.saved_hash)}" != "${local.common_lambda_layer_output_hash}" ]; then
      # requirements.txt가 변경되었거나 output 디렉토리가 비어있을 때만 실행
      if [ ! -f "${local.common_lambda_layer_tmp_dir}/asset-output/.built" ] || [ "${filemd5("${path.module}/layers/common/requirements.txt")}" != "$(cat "${local.common_lambda_layer_tmp_dir}/asset-output/.requirements_hash" 2>/dev/null || echo '')" ]; then
        # 임시 디렉토리 생성
        ${fileexists("C:/Windows") ? "if not exist ${local.common_lambda_layer_tmp_dir}/asset-output mkdir ${local.common_lambda_layer_tmp_dir}/asset-output" : "mkdir -p ${local.common_lambda_layer_tmp_dir}/asset-output"}
        ${fileexists("C:/Windows") ? "xcopy /E /I /Y" : "cp -r"} ${local.common_lambda_layer_code_dir} ${local.common_lambda_layer_tmp_dir}/

        docker run --rm \
          --platform linux/amd64 \
          -v "${local.common_lambda_layer_tmp_dir}/common:/var/task" \
          -v "${local.common_lambda_layer_tmp_dir}/asset-output:/opt" \
          --user root \
          --entrypoint "" \
          ${local.lambda_python_image} \
          bash -c '\
            python -m pip install --upgrade pip && \
            pip install --upgrade -r /var/task/requirements.txt -t /opt/python --no-cache-dir'

        # 불필요한 파일/디렉토리 제거
        cd ${local.common_lambda_layer_tmp_dir}/asset-output/python
        sudo find . -type f -name "*.pyc" -delete

        # 특정 패키지 제거
        sudo rm -rf sqlalchemy*

        #echo "${local.common_lambda_layer_output_hash}" > ${local.hash_file}
        # 빌드 완료 마커 및 해시 저장
        echo "${filemd5("${path.module}/layers/common/requirements.txt")}" > "${local.common_lambda_layer_tmp_dir}/asset-output/.requirements_hash"
        touch "${local.common_lambda_layer_tmp_dir}/asset-output/.built"
      else
        echo "No changes detected. Skipping bundling common Lambda layer."
      fi
    EOF
  }
}

# resource "null_resource" "create_directory_if_missing" {
#   triggers = {
#     directory_state = timestamp()
#   }
#
#   provisioner "local-exec" {
#     command = <<EOF
#       ${fileexists("C:/Windows") ? "if not exist ${local.common_lambda_layer_tmp_dir}/asset-output mkdir ${local.common_lambda_layer_tmp_dir}/asset-output" : "mkdir -p ${local.common_lambda_layer_tmp_dir}/asset-output"}
#     EOF
#   }
# }

data "archive_file" "common_lambda_layer_zip" {
  type       = "zip"
  # source_dir = "${path.module}/asset-output"
  # output_path = "${path.module}/common-lambda-layer.zip"
  source_dir = "${local.common_lambda_layer_tmp_dir}/asset-output"
  output_path = "common-lambda-layer.zip"

  # requirements.txt 설치 및 불필요한 파일 제거를 위한 스크립트
  depends_on = [null_resource.pip_install]
}

# TODO: Provisioned Concurrency 설정


# 임시 디렉토리 정리
# resource "null_resource" "cleanup_temporary_common_lambda_layer_directory" {
#   triggers = {
#     directory_state = data.archive_file.common_lambda_layer_zip.output_path
#   }
#
#   provisioner "local-exec" {
#     command = <<EOF
#       ${fileexists("C:/Windows") ? "rmdir /s /q" : "rm -rf"} ${local.common_lambda_layer_tmp_dir}
#     EOF
#   }
#
#   depends_on = [data.archive_file.common_lambda_layer_zip]
# }

# S3에 Layer 코드 업로드
resource "aws_s3_object" "common_lambda_layer_zip" {
  bucket = aws_s3_bucket.common_lambda_layer_bucket.id
  key    = "common-lambda-layer.zip"
  source = data.archive_file.common_lambda_layer_zip.output_path
  # etag   = filemd5(data.archive_file.common_lambda_layer_zip.output_path)
  # depends_on = [data.archive_file.common_lambda_layer_zip]
  depends_on = [data.archive_file.common_lambda_layer_zip]
}

# Lambda Layer 생성
resource "aws_lambda_layer_version" "common_lambda_layer" {
  # filename            = data.archive_file.common_lambda_layer_zip.output_path
  layer_name  = "SharedCommonLayer"
  description = "Shared common lambda layer for Lambda functions"
  s3_bucket   = aws_s3_bucket.common_lambda_layer_bucket.id
  s3_key      = aws_s3_object.common_lambda_layer_zip.key
  compatible_runtimes = ["python${var.python_runtime}"]
  compatible_architectures = [var.lambda_architecture]
  lifecycle {
    create_before_destroy = true
  }
}

# Secrets Manager
resource "aws_secretsmanager_secret" "x_origin_verify_secret" {
  name       = var.x_origin_verify_secret_name
  # TODO: Terraform에서 `removal_policy: DESTROY`를 반영하기 위해 `recovery_window_in_days = 0` 설정
  recovery_window_in_days = 0
}

# 특수문자 제외한 랜덤 문자열 생성
resource "random_password" "x_origin_verify_secret_value" {
  length           = 32   # CDK에서는 20자 제한이 없지만, 적절한 길이 설정
  special          = false # 특수문자 제외 (CDK의 excludePunctuation 반영)
}

# Secret 값 설정
resource "aws_secretsmanager_secret_version" "x_origin_verify_secret_value" {
  secret_id     = aws_secretsmanager_secret.x_origin_verify_secret.id
  secret_string = jsonencode({
    headerValue = random_password.x_origin_verify_secret_value.result
  })
}

resource "aws_secretsmanager_secret" "api_keys_secret" {
  name       = var.api_keys_secret_name
  # `removalPolicy: DESTROY`를 반영하기 위해 `recovery_window_in_days = 0` 설정
  recovery_window_in_days = 0
}

# Secret 초기값 설정 (CDK의 secretObjectValue: {} 반영)
resource "aws_secretsmanager_secret_version" "api_keys_secret_value" {
  secret_id     = aws_secretsmanager_secret.api_keys_secret.id
  secret_string = jsonencode({})
}

