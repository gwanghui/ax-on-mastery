
resource "aws_security_group" "langchain_interface_lambda_security_group" {
  name        = "LangchainInterfaceLambdaSecurityGroup"
  description = "Security group for Langchain Interface Lambda"
  vpc_id      = var.vpc_id
}

# IAM Role for Lambda
resource "aws_iam_role" "langchain_interface_lambda_role" {
  name = "LangchainInterfaceLambdaRole"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
}

# TODO: 실제 운영 환경에서는 최소한의 권한만 부여할 것
resource "aws_iam_policy" "langchain_interface_lambda_role_policy" {
  name = "LangchainInterfaceLambdaRolePolicy"
  policy = jsonencode({
    "Version" : "2012-10-17",
    "Statement" : [
      {
        "Effect" : "Allow",
        "Action" : [
          "kms:*",
          "secretsmanager:*",
          "ssm:*",
          "bedrock:*",
          "logs:*",
          "comprehend:*",
          "dynamodb:*",
          "ec2:*",
          "rds-db:*",
          "s3:*",
          "sns:*",
          "sqs:*",
          "sagemaker:*",
          "aoss:*",
        ],
        "Resource" : "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "langchain_interface_lambda_role_attachment" {
  role       = aws_iam_role.langchain_interface_lambda_role.name
  policy_arn = aws_iam_policy.langchain_interface_lambda_role_policy.arn
}

# Basic execution policy for Lambda
resource "aws_iam_role_policy_attachment" "langchain_interface_lambda_role_lambda_basic_execution" {
  role       = aws_iam_role.langchain_interface_lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_cloudwatch_log_group" "langchain_interface_lambda_log_group" {
  name              = "/aws/lambda/${local.langchain_interface_lambda_function_name}"
  retention_in_days = var.log_retention
}

locals {
  langchain_interface_lambda_function_name = "LangchainInterfaceLambda"
  tmp_dir = (
    fileexists("C:/Windows")
    ? replace("${path.module}/.axog", "/", "\\") # Windows
    : "${path.module}/.axog"                     # Linux/MacOS
  )
  project_hash = substr(sha256(path.module), 0, 8)
  langchain_interface_lambda_tmp_dir  = "${abspath(local.tmp_dir)}/terraform-lambda-${local.project_hash}/langchain-interface"
  langchain_interface_lambda_code_dir_suffix = "request-handler"
  langchain_interface_lambda_code_dir = "${abspath(path.module)}/functions/${local.langchain_interface_lambda_code_dir_suffix}"
  langchain_interface_lambda_code_hash = sha1(join("", [
    for f in fileset(local.langchain_interface_lambda_code_dir, "**/*") :
    filesha1("${local.langchain_interface_lambda_code_dir}/${f}")
  ]))
  shared_code_dir = "${path.module}/../shared/python-sdk/python/genai_core"
  shared_code_hash = sha1(join("", [
    for f in fileset(local.shared_code_dir, "**/*") :
    filesha1("${local.shared_code_dir}/${f}")
  ]))
}

resource "null_resource" "prepare_langchain_interface_lambda_code" {
  triggers = {
    lambda_code = local.langchain_interface_lambda_code_hash
    shared_code = local.shared_code_hash
    tmp_dir_check = timestamp()   # Just kickstart.
  }

  provisioner "local-exec" {
    command = <<EOF
      ${fileexists("C:/Windows") ? "if not exist ${local.langchain_interface_lambda_tmp_dir} mkdir ${local.langchain_interface_lambda_tmp_dir}" : "mkdir -p ${local.langchain_interface_lambda_tmp_dir}"}
      ${fileexists("C:/Windows") ? "xcopy /E /I /Y" : "cp -r"} ${local.langchain_interface_lambda_code_dir} ${local.langchain_interface_lambda_tmp_dir}/
      ${fileexists("C:/Windows") ? "xcopy /E /I /Y" : "cp -r"} ${local.shared_code_dir} ${local.langchain_interface_lambda_tmp_dir}/${local.langchain_interface_lambda_code_dir_suffix}/
    EOF
  }
}

data "archive_file" "langchain_interface_lambda_code" {
  type        = "zip"
  source_dir  = "${local.langchain_interface_lambda_tmp_dir}/${local.langchain_interface_lambda_code_dir_suffix}"
  output_path = "langchain_interface_lambda.zip"
  depends_on = [null_resource.prepare_langchain_interface_lambda_code]
}

resource "aws_lambda_function" "langchain_interface" {
  function_name = local.langchain_interface_lambda_function_name
  description   = "Langchain Interface Lambda"
  filename      = data.archive_file.langchain_interface_lambda_code.output_path
  role          = aws_iam_role.langchain_interface_lambda_role.arn
  handler       = "index.handler"
  layers = [var.lambda_powertools_layer_arn, var.common_lambda_layer_arn]
  runtime       = var.python_runtime
  architectures = [var.lambda_architecture]
  # (2025-03-09) KSH (실험): Lambda 메모리를 2048MB로 설정
  memory_size   = 2048
  timeout       = 900
  vpc_config {
    subnet_ids = var.private_subnets
    security_group_ids = [aws_security_group.langchain_interface_lambda_security_group.id]
  }
  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.langchain_interface_lambda_log_group.name
  }
  environment {
    variables = merge(
      var.default_environment_variables,
      {
        CHATBOT_FILES_BUCKET_NAME: var.chatbot_files_bucket_name,
        CONFIG_PARAMGER_NAME: var.config_parameter_name,
        SESSIONS_TABLE_NAME: var.sessions_table_name,
        SESSIONS_BY_USER_ID_INDEX_NAME: var.session_by_user_id_index_name,
        APPLICATIONS_TABLE_NAME: var.application_table_name,
        API_KEYS_SECRETS_ARN: var.api_keys_secrets_arn,
        MESSAGES_TOPIC_ARN: var.message_topic_arn,
        WORKSPACES_TABLE_NAME: var.workspaces_table_name,
        WORKSPACES_BY_OBJECT_TYPE_INDEX_NAME: var.workspaces_by_object_type_index_name,
        AURORA_DB_USER: "aurora_db_iam_read",
        AURORA_DB_HOST: "",     ## TODO:
        AURORA_DB_PORT: 5432,
        SAGEMAKER_RAG_MODELS_ENDPOINT: "",  # TODO
        OPEN_SEARCH_COLLECTION_ENDPOINT: var.open_search_collection_endpoint,
        DEFAULT_KENDRA_INDEX_ID: "",
        DEFAULT_KENDRA_INDEX_NAME: "",
        DEFAULT_KENDRA_S3_DATA_SOURCE_ID: "",
        DEFAULT_KENDRA_S3_DATA_SOURCE_BUCKET_NAME:"",
      }
    )
  }
  publish = true
  depends_on = [aws_cloudwatch_log_group.langchain_interface_lambda_log_group]
}

# Lambda Alias 생성
resource "aws_lambda_alias" "langchain_interface_lambda_alias" {
  name             = "Prod"
  function_name    = aws_lambda_function.langchain_interface.function_name
  function_version = aws_lambda_function.langchain_interface.version
}

# TODO: Provisioned Concurrency 설정
resource "aws_lambda_provisioned_concurrency_config" "langchain_interface_lambda_provisioned_concurrency" {
  count                             = 0
  function_name                     = aws_lambda_function.langchain_interface.function_name
  qualifier                         = aws_lambda_alias.langchain_interface_lambda_alias.name
  provisioned_concurrent_executions = 2
}

# Dead Letter Queue (DLQ) 생성
resource "aws_sqs_queue" "langchain_interface_ingestion_dlq" {
  name = "langchain-interface-dlq"
  sqs_managed_sse_enabled = true
}

# 메인 큐 생성
resource "aws_sqs_queue" "langchain_interface_ingestion_queue" {
  name = "langchain-interface-ingestion-queue"

  # 가시성 타임아웃 설정 (15분 * 6 = 90분)
  visibility_timeout_seconds = 5400

  # DLQ 설정
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.langchain_interface_ingestion_dlq.arn
    maxReceiveCount     = 3
  })
}

# SQS 큐에 대한 IAM 정책 설정
# (205-03-09) KSH Terraform fix: Coalesce the queue policy.
# See: https://github.com/hashicorp/terraform-provider-aws/issues/24046
resource "aws_sqs_queue_policy" "langchain_interface_ingestion_queue_policy" {
  queue_url = aws_sqs_queue.langchain_interface_ingestion_queue.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = ["events.amazonaws.com", "sqs.amazonaws.com", "sns.amazonaws.com"]
        }
        Action = "sqs:SendMessage"
        Resource = aws_sqs_queue.langchain_interface_ingestion_queue.arn
      }
    ]
  })

  depends_on = [aws_sqs_queue.langchain_interface_ingestion_queue]
}

resource "aws_lambda_event_source_mapping" "langchain_interface_ingestion_queue_mapping" {
  event_source_arn = aws_sqs_queue.langchain_interface_ingestion_queue.arn
  function_name    = aws_lambda_alias.langchain_interface_lambda_alias.arn
  batch_size       = 1
  maximum_batching_window_in_seconds = 0
  enabled          = true
}

resource "aws_sns_topic_subscription" "chatbot_message_topic_to_langchain_interface_ingestion_queue" {
  topic_arn = var.messages_topic_arn
  protocol  = "sqs"
  endpoint  = aws_sqs_queue.langchain_interface_ingestion_queue.arn

  filter_policy = jsonencode({
    direction = ["IN"]              # Direction.In에 해당
    modelInterface = ["langchain"]  # ModelInterface.LangChain에 해당
  })

  raw_message_delivery = false
}
