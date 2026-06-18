# See:
# - https://aws.amazon.com/blogs/big-data/deploy-amazon-opensearch-serverless-with-terraform/
# - https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/opensearchserverless_collection#type
resource "aws_security_group" "opensearch_vector" {
  name        = "${var.opensearch_collection_name}-sg"
  description = "Allow inbound traffic to OpenSearch Serverless collection"
  vpc_id      = var.vpc_id

  ingress {
    description = "TLS from VPC and optionally from the internet"
    from_port   = 0
    to_port = 443
    # TLS
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr_block]
  }

  egress {
    description = "Allow all outbound traffic by default"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

locals {
  collection_allow_from_public = var.opensearch_dashboard_allow_from_public ? true : false
  dashboard_allow_from_public  = var.opensearch_dashboard_allow_from_public ? true : false
}

# (참고) OpenSearch가 Public 접근을 허용할 경우 사용되지 않음
# Creates a VPC endpoint
resource "aws_opensearchserverless_vpc_endpoint" "opensearch_vector" {
  name       = "${var.opensearch_collection_name}-vpce"
  vpc_id     = var.vpc_id
  subnet_ids = var.isolated_subnets
  security_group_ids = [aws_security_group.opensearch_vector.id]
}

# 네트워크 보안 정책
resource "aws_opensearchserverless_security_policy" "opensearch_vector_network_policy" {
  name        = "${var.opensearch_collection_name}-network"
  type        = "network"
  description = "Public access for dashboard, public access for collection endpoint"
  policy = jsonencode([
    {
      Description = "VPC access for collection endpoint",
      Rules = [
        {
          ResourceType = "collection",
          Resource = [
            "collection/${var.opensearch_collection_name}"
          ]
        }
      ],
      AllowFromPublic = true
      # Public 접근을 막을 경우에는 아래를 적용할 것
      # AllowFromPublic = local.collection_allow_from_public,
      # SourceVPCEs = local.collection_allow_from_public ? [] : [
      #   aws_opensearchserverless_vpc_endpoint.opensearch_vector.id
      # ]
    },
    {
      Description = "Public access for dashboards",
      Rules = [
        {
          ResourceType = "dashboard"
          Resource = [
            "collection/${var.opensearch_collection_name}"
          ]
        }
      ],
      AllowFromPublic = true
      # Public 접근을 막을 경우에는 아래를 적용할 것
      # AllowFromPublic = true,
      # SourceVPCEs = local.dashboard_allow_from_public ? [] : [
      #   aws_opensearchserverless_vpc_endpoint.opensearch_vector.id
      # ]
    }
  ])
}

# 암호화 정책
resource "aws_opensearchserverless_security_policy" "opensearch_vector_encryption_policy" {
  name        = "${var.opensearch_collection_name}-enc"
  type        = "encryption"
  description = "OpenSearch Serverless encryption policy"
  policy = jsonencode({
    Rules = [
      {
        ResourceType = "collection",
        Resource = [
          "collection/${var.opensearch_collection_name}"
        ]
      }
    ],
    AWSOwnedKey = true
  })
}

# 데이터 접근 정책
# (주의) 현재 CDK 소스의 빠른 전환을 위해 주체 및 권한이 폭넓게 정의되어 있음
# TODO: 실제 운영 환경에서는 최소한의 권한만 부여할 것
resource "aws_opensearchserverless_access_policy" "opensearch_vector_data_access_policy" {
  name        = "${var.opensearch_collection_name}-data"
  type        = "data"
  description = "Allow index and collection access"
  policy = jsonencode([
    {
      Rules = [
        {
          ResourceType = "index",
          Resource = [
            "index/${var.opensearch_collection_name}/*"
          ],
          Permission = [
            "aoss:*"
          ]
        },
        {
          ResourceType = "collection",
          Resource = [
            "collection/${var.opensearch_collection_name}"
          ],
          Permission = [
            "aoss:*"
          ]
        }
      ],
      Principal = [
        "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root"
      ]
    }
  ])
}

# OpenSearch 서버리스 컬렉션
resource "aws_opensearchserverless_collection" "opensearch_vector" {
  name        = var.opensearch_collection_name
  description = "OpenSearch Serverless collection"
  type        = "VECTORSEARCH"
  depends_on = [
    aws_opensearchserverless_security_policy.opensearch_vector_network_policy,
    aws_opensearchserverless_security_policy.opensearch_vector_encryption_policy,
    aws_opensearchserverless_access_policy.opensearch_vector_data_access_policy
  ]
}

# 추가 OpenSearch 서비리스 컬렉션
# 추가 네트워크 보안 정책
resource "aws_opensearchserverless_security_policy" "opensearch_additional_search_collection_network_policy" {
  name        = "${var.opensearch_additional_search_collection_name}-network"
  type        = "network"
  description = "Public access for dashboard, public access for collection endpoint for additional search collection"
  policy = jsonencode([
    {
      Description = "VPC access for additional search collection endpoint",
      Rules = [
        {
          ResourceType = "collection",
          Resource = [
            "collection/${var.opensearch_additional_search_collection_name}"
          ]
        }
      ],
      AllowFromPublic = true
      # Public 접근을 막을 경우에는 아래를 적용할 것
      # AllowFromPublic = local.collection_allow_from_public,
      # SourceVPCEs = local.collection_allow_from_public ? [] : [
      #   aws_opensearchserverless_vpc_endpoint.opensearch_vector.id
      # ]
    },
    {
      Description = "Public access for additional search dashboards",
      Rules = [
        {
          ResourceType = "dashboard"
          Resource = [
            "collection/${var.opensearch_additional_search_collection_name}"
          ]
        }
      ],
      AllowFromPublic = true
      # Public 접근을 막을 경우에는 아래를 적용할 것
      # AllowFromPublic = true,
      # SourceVPCEs = local.dashboard_allow_from_public ? [] : [
      #   aws_opensearchserverless_vpc_endpoint.opensearch_vector.id
      # ]
    }
  ])
}

# 암호화 정책
resource "aws_opensearchserverless_security_policy" "opensearch_additional_search_collection_encryption_policy" {
  name        = "${var.opensearch_additional_search_collection_name}-enc"
  type        = "encryption"
  description = "OpenSearch Serverless encryption policy for additional search collection"
  policy = jsonencode({
    Rules = [
      {
        ResourceType = "collection",
        Resource = [
          "collection/${var.opensearch_additional_search_collection_name}"
        ]
      }
    ],
    AWSOwnedKey = true
  })
}

# 데이터 접근 정책
# (주의) 현재 CDK 소스의 빠른 전환을 위해 주체 및 권한이 폭넓게 정의되어 있음
# TODO: 실제 운영 환경에서는 최소한의 권한만 부여할 것
resource "aws_opensearchserverless_access_policy" "opensearch_additional_search_collection_data_access_policy" {
  name        = "${var.opensearch_additional_search_collection_name}-data"
  type        = "data"
  description = "Allow index and collection access"
  policy = jsonencode([
    {
      Rules = [
        {
          ResourceType = "index",
          Resource = [
            "index/${var.opensearch_additional_search_collection_name}/*"
          ],
          Permission = [
            "aoss:*"
          ]
        },
        {
          ResourceType = "collection",
          Resource = [
            "collection/${var.opensearch_additional_search_collection_name}"
          ],
          Permission = [
            "aoss:*"
          ]
        }
      ],
      Principal = [
        "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root"
      ]
    }
  ])
}

resource "aws_opensearchserverless_collection" "opensearch_additional_search_collection" {
  name        = var.opensearch_additional_search_collection_name
  description = "OpenSearch Serverless additional search collection"
  type        = "SEARCH"
  depends_on = [
    aws_opensearchserverless_security_policy.opensearch_additional_search_collection_network_policy,
    aws_opensearchserverless_security_policy.opensearch_additional_search_collection_encryption_policy,
    aws_opensearchserverless_access_policy.opensearch_additional_search_collection_data_access_policy
  ]
}

# IAM role for the Lambda function
resource "aws_iam_role" "create_opensearch_workspace_role" {
  name = "CreateOpenSearchWorkspaceRole"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })
}

# TODO: 실제 운영 환경에서는 최소한의 권한만 부여할 것
resource "aws_iam_policy" "create_opensearch_workspace_role_policy" {
  name = "CreateOpenSearchWorkspaceRolePolicy"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = "kms:*"
        Resource = ["*"]
      },
      {
        Effect   = "Allow"
        Action = ["dynamodb:*"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action = ["aoss:*"]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "create_opensearch_workspace_role_attachment" {
  role       = aws_iam_role.create_opensearch_workspace_role.name
  policy_arn = aws_iam_policy.create_opensearch_workspace_role_policy.arn
}

# VPC access policy for Lambda
resource "aws_iam_role_policy_attachment" "create_opensearch_workspace_role_lambda_basic_execution" {
  role       = aws_iam_role.create_opensearch_workspace_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# CloudWatch Logs access policy for Lambda
resource "aws_iam_role_policy_attachment" "create_opensearch_workspace_role_lambda_vpc_access_execution" {
  role       = aws_iam_role.create_opensearch_workspace_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

# CloudWatch Log Group for Lambda
variable "log_retention_days" {
  default = 7
}

resource "aws_cloudwatch_log_group" "create_opensearch_workspace" {
  name              = "/aws/lambda/create-opensearch-workspace"
  retention_in_days = var.log_retention_days
}

resource "aws_security_group" "create_opensearch_workspace_sg" {
  name        = "create-opensearch-workspace-labmda-sg"
  description = "Security group for the Lambda function to create OpenSearch workspace"
  vpc_id      = var.vpc_id

  egress {
    description = "Allow all outbound traffic by default"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# # ZIP 파일 생성
# data "archive_file" "lambda_zip" {
#   type        = "zip"
#   source_file = "${path.module}/functions/create-workflow/create/index.py"
#   output_path = "${path.module}/functions/create-workflow/create/index.zip"
# }

# 디렉토리의 모든 파일의 해시를 계산하는 함수
locals {
  # Windows의 경우 $env:TEMP, Linux/MacOS의 경우 /tmp 사용
  # 운영체제별 임시 디렉토리 경로 설정
  tmp_dir = (
    fileexists("C:/Windows")
    ? replace(dirname(pathexpand("./.axog")), "/", "\\") # Windows
    : pathexpand("./.axog")                              # Linux/MacOS
  )

  # 프로젝트별 고유한 임시 디렉토리 생성을 위한 해시
  project_hash = substr(sha256(path.module), 0, 8)

  # 최종 임시 디렉토리 경로
  lambda_tmp_dir = "${abspath(local.tmp_dir)}/terraform-lambda-${local.project_hash}/create-opensearch-workspace"

  shared_code_dir = "${path.module}/../../shared/python-sdk/python/genai_core"
  # 디렉토리 내 모든 파일의 해시를 연결하여 하나의 해시값 생성
  shared_code_hash = sha1(join("", [
    for f in fileset(local.shared_code_dir, "**/*") :
    filesha1("${local.shared_code_dir}/${f}")
  ]))
}

# 디버깅을 위한 출력
output "debug_tmp_dir" {
  value = local.lambda_tmp_dir
}

# 소스 코드 준비를 위한 로컬 실행
resource "null_resource" "prepare_create_opensearch_workspace_lambda_code" {
  triggers = {
    # Lambda 함수 코드 변경 감지
    lambda_file = filemd5("${path.module}/functions/create-workflow/create/index.py")
    # 공유 코드 디렉토리의 모든 파일 변경 감지
    shared_code = local.shared_code_hash
    # tmp 디렉토리가 없을 때도 트리거되도록 현재 시간 추가
    # tmp_dir_check = pathexists(local.lambda_tmp_dir) ? local.lambda_tmp_dir : timestamp()
    tmp_dir_check = timestamp()
  }

  provisioner "local-exec" {
    command = <<EOF
      ${fileexists("C:/Windows") ? "if not exist ${local.lambda_tmp_dir} mkdir ${local.lambda_tmp_dir}" : "mkdir -p ${local.lambda_tmp_dir}"}
      ${fileexists("C:/Windows") ? "copy" : "cp"} ${path.module}/functions/create-workflow/create/index.py ${local.lambda_tmp_dir}/
      ${fileexists("C:/Windows") ? "xcopy /E /I /Y" : "cp -r"} ${local.shared_code_dir} ${local.lambda_tmp_dir}/
    EOF
  }
}

# null_resource의 실행 결과를 추적하기 위한 로컬 값
locals {
  code_hash = sha256(jsonencode(null_resource.prepare_create_opensearch_workspace_lambda_code.triggers))
}

# 공유 코드와 Lambda 함수 코드를 함께 ZIP으로 패키징
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = local.lambda_tmp_dir
  output_path = "${path.module}/functions/create-workflow/create/create-opensearch-worksspace-lambda.zip"
  depends_on = [null_resource.prepare_create_opensearch_workspace_lambda_code]
}

# 임시 디렉토리 정리
resource "null_resource" "cleanup_temporary_create_opensearch_workspace_lambda_code" {
  triggers = {
    lambda_zip = data.archive_file.lambda_zip.output_path
  }

  provisioner "local-exec" {
    command = fileexists("C:/Windows") ? "if exist ${local.lambda_tmp_dir} rmdir /S /Q ${local.lambda_tmp_dir}" : "rm -rf ${local.lambda_tmp_dir}"
  }

  depends_on = [aws_lambda_function.create_opensearch_workspace]
}

resource "aws_lambda_function" "create_opensearch_workspace" {
  function_name    = "CreateOpenSearchWorkspace"
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  handler          = "index.lambda_handler"
  layers = [var.lambda_powertools_layer_arn, var.common_lambda_layer_arn]
  runtime          = var.python_runtime
  architectures = [var.lambda_architecture]
  role             = aws_iam_role.create_opensearch_workspace_role.arn
  timeout = 900
  vpc_config {
    subnet_ids = var.private_subnets
    security_group_ids = [aws_security_group.create_opensearch_workspace_sg.id]
  }
  logging_config {
    log_format = "JSON"
    log_group = aws_cloudwatch_log_group.create_opensearch_workspace.name
  }
  environment {
    variables = merge(
      var.default_environment_variables,
      {
        WORKSPACES_TABLE_NAME                = var.workspaces_table_name
        WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME = var.workspaces_by_object_type_index_name
        OPEN_SEARCH_COLLECTION_NAME          = var.opensearch_collection_name
        OPEN_SEARCH_COLLECTION_ENDPOINT      = aws_opensearchserverless_collection.opensearch_vector.collection_endpoint
        OPEN_SEARCH_COLLECTION_ENDPOINT_PORT = "443"
      }
    )
  }
  depends_on = [aws_cloudwatch_log_group.create_opensearch_workspace]
}

# Random suffix for log group name
resource "random_id" "suffix" {
  byte_length = 8
}

# CloudWatch Log Group
resource "aws_cloudwatch_log_group" "create_opensearch_workspace_state_machine" {
  name              = "/aws/vendedlogs/states/CreateOpenSearchWorkspace-${random_id.suffix.hex}"
  retention_in_days = var.log_retention_days

  # 조건부 retention 설정
  lifecycle {
    prevent_destroy = false
  }
}

resource "aws_iam_role" "create_opensearch_workspace_step_function_role" {
  name = "CreateOpenSearchWorkspaceStepFunctionRole"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "states.amazonaws.com"
        }
      }
    ]
  })
}

# TODO: 실제 운영 환경에서는 최소한의 권한만 부여할 것
resource "aws_iam_policy" "create_opensearch_workspace_step_function_role_policy" {
  name = "CreateOpenSearchWorkspaceStepFunctionRolePolicy"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = "kms:*"
        Resource = ["*"]
      },
      {
        Effect   = "Allow"
        Action = ["dynamodb:*"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action = ["lambda:*"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action = ["xray:*"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action = ["logs:*"]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "create_opensearch_workspace_step_function_role_attachment" {
  role       = aws_iam_role.create_opensearch_workspace_step_function_role.name
  policy_arn = aws_iam_policy.create_opensearch_workspace_step_function_role_policy.arn
}

resource "aws_sfn_state_machine" "create_opensearch_workspace" {
  name     = "CreateOpenSearchWorkspace"
  role_arn = aws_iam_role.create_opensearch_workspace_step_function_role.arn

  definition = jsonencode({
    Comment = "Create OpenSearch Workspace Workflow",
    StartAt = "SetCreating",
    States = {
      SetCreating = {
        Type       = "Task",
        Resource   = "arn:aws:states:::dynamodb:updateItem",
        Parameters = {
          TableName = var.workspaces_table_name,
          Key = {
            workspace_id = {
              S = "$.workspace_id"
            },
            object_type = {
              S = "workspace"
            }
          },
          UpdateExpression = "set #status=:statusValue",
          ExpressionAttributeNames = {
            "#status" = "status"
          },
          ExpressionAttributeValues = {
            ":statusValue" = {
              S = "creating"
            }
          }
        },
        ResultPath = null,
        Next       = "Create"
      },
      Create = {
        Type       = "Task",
        Resource   = "arn:aws:states:::lambda:invoke",
        Parameters = {
          FunctionName = aws_lambda_function.create_opensearch_workspace.arn,
          Payload = {
            "Input.$" = "$"
          }
        },
        ResultPath = "$.createResult",
        Catch = [{
          ErrorEquals = ["States.ALL"],
          ResultPath  = "$.createResult",
          Next        = "HandleError"
        }],
        Next = "SetReady"
      },
      HandleError = {
        Type       = "Task",
        Resource   = "arn:aws:states:::dynamodb:updateItem",
        Parameters = {
          TableName = var.workspaces_table_name,
          Key = {
            workspace_id = {
              S = "$.workspace_id"
            },
            object_type = {
              S = "workspace"
            }
          },
          UpdateExpression = "set #status = :error",
          ExpressionAttributeNames = {
            "#status" = "status"
          },
          ExpressionAttributeValues = {
            ":error" = {
              S = "error"
            }
          }
        },
        Next = "Fail"
      },
      SetReady = {
        Type       = "Task",
        Resource   = "arn:aws:states:::dynamodb:updateItem",
        Parameters = {
          TableName = var.workspaces_table_name,
          Key = {
            workspace_id = {
              S = "$.workspace_id"
            },
            object_type = {
              S = "workspace"
            }
          },
          UpdateExpression = "set #status=:statusValue",
          ExpressionAttributeNames = {
            "#status" = "status"
          },
          ExpressionAttributeValues = {
            ":statusValue" = {
              S = "ready"
            }
          }
        },
        ResultPath = null,
        Next       = "Success"
      },
      Fail = {
        Type  = "Fail",
        Cause = "Workspace creation failed"
      },
      Success = {
        Type = "Succeed"
      }
    }
  })

  logging_configuration {
    log_destination = "${aws_cloudwatch_log_group.create_opensearch_workspace_state_machine.arn}:*"
    level = "ALL"
    include_execution_data = true
  }

  timeouts {
    create = "10m"
  }
}
