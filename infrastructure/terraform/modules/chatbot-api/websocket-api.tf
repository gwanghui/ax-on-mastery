locals {
  powertools_layer_js_arn = "arn:aws:lambda:${data.aws_region.current.name}:094274105915:layer:AWSLambdaPowertoolsTypeScript:22"
}

# SNS Topic 생성
resource "aws_sns_topic" "messages_topic" {
  name              = "messages-topic"
}

resource "aws_sns_topic_subscription" "messages_subscription" {
  topic_arn = aws_sns_topic.messages_topic.arn
  protocol  = "sqs"
  endpoint  = aws_sqs_queue.outgoing_messages_queue.arn

  filter_policy = jsonencode({
    direction = ["Out"]
  })
}

# SQS Queue (Dead Letter Queue) 생성
resource "aws_sqs_queue" "outgoing_message_dlq" {
  name = "outgoing-messages-dlq"
  sqs_managed_sse_enabled = true
}

# 메인 SQS Queue 생성
resource "aws_sqs_queue" "outgoing_messages_queue" {
  name = "outgoing-messages-queue"
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.outgoing_message_dlq.arn
    maxReceiveCount     = 3
  })

  sqs_managed_sse_enabled = true
}

# SQS Queue Policy
# (205-03-09) KSH Terraform fix: Coalesce the queue policy.
# 아래 outgoing_messages_queue_policy 리소스로 통합
# See: https://github.com/hashicorp/terraform-provider-aws/issues/24046
resource "aws_sqs_queue_policy" "outgoing_messages_queue_policy" {
  queue_url = aws_sqs_queue.outgoing_messages_queue.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = ["events.amazonaws.com", "sqs.amazonaws.com", "sns.amazonaws.com"]
        }
        Action   = "sqs:SendMessage"
        Resource = aws_sqs_queue.outgoing_messages_queue.arn
      }
    ]
  })
}


# Lambda 함수
resource "aws_security_group" "realtime_resolver_lambda_security_group" {
  name        = "RealtimeResolverLambdaSecurityGroup"
  description = "Security Group for Realtime Resolver Lambda Function"
  vpc_id      = var.vpc_id
}

resource "aws_iam_role" "realtime_resolver_lambda_role" {
  name = "realtime-resolver-lambda-execution-role"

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
resource "aws_iam_policy" "realtime_resolver_lambda_role_policy" {
  name = "RealtimeResolverLambdaRolePolicy"
  policy = jsonencode({
    "Version" : "2012-10-17",
    "Statement" : [
      {
        "Effect" : "Allow",
        "Action" : [
          "kms:*",
          "logs:*",
          "dynamodb:*",
          "ec2:*",
          "sns:*",
        ],
        "Resource" : "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "realtime_resolve_lambda_role_attachment" {
  role       = aws_iam_role.realtime_resolver_lambda_role.name
  policy_arn = aws_iam_policy.realtime_resolver_lambda_role_policy.arn
}

# Basic execution policy for Lambda
resource "aws_iam_role_policy_attachment" "realtime_resolve_lambda_role_lambda_basic_execution" {
  role       = aws_iam_role.realtime_resolver_lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# CloudWatch Log Group for Lambda
resource "aws_cloudwatch_log_group" "realtime_resolver_lambda_log_group" {
  name              = "/aws/lambda/realtime-resolver"
  retention_in_days = var.log_retention
}

data "archive_file" "lambda_realtime_resolver_zip" {
  type        = "zip"
  source_dir  = "${path.module}/functions/resolvers/send-query-lambda-resolver"
  output_path = "${path.module}/lambda_realtime_resolver_function.zip"
}

# Lambda Function (Resolver)
resource "aws_lambda_function" "realtime_resolver" {
  function_name = "RealtimeResolver"
  description   = "Appsync resolver handling LLM Queries"
  filename      = data.archive_file.lambda_realtime_resolver_zip.output_path
  role          = aws_iam_role.realtime_resolver_lambda_role.arn
  handler       = "index.handler"
  layers = [var.lambda_powertools_layer_arn]
  runtime       = "python3.12"
  memory_size   = 1024
  vpc_config {
    subnet_ids = var.private_subnets
    security_group_ids = [aws_security_group.realtime_resolver_lambda_security_group.id]
  }
  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.realtime_resolver_lambda_log_group.name
  }
  environment {
    variables = merge(
      var.default_environment_variables,
      {
        SNS_TOPIC_ARN           = aws_sns_topic.messages_topic.arn
        APPLICATIONS_TABLE_NAME = aws_dynamodb_table.application.name
      }
    )
  }
  publish = true
}

# Lambda 함수 별칭 생성
resource "aws_lambda_alias" "realtime_resolver_lambda_alias" {
  name             = "Prod"
  function_name    = aws_lambda_function.realtime_resolver.function_name
  function_version = aws_lambda_function.realtime_resolver.version
}

# 프로비저닝된 동시성에 대한 IAM 권한 (필요한 경우)
# resource "aws_iam_role_policy_attachment" "lambda_concurrent_execution" {
#   role       = aws_lambda_function.resolver.role
#   policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaRole"
# }

# Outgoing Message Handler Lambda Function
resource "aws_security_group" "outgoing_message_handler_lambda_security_group" {
  name        = "OutgoingMessageHandlerLambdaSecurityGroup"
  description = "Security Group for outgoing message handler Lambda Function"
  vpc_id      = var.vpc_id
}

resource "null_resource" "outgoing_message_handler_lambda_build" {
  triggers = {
    # always_run = timestamp() # 항상 실행
    source_code_hash = filemd5("${path.module}/functions/outgoing-message-appsync/index.ts")
  }

  provisioner "local-exec" {
    command = <<EOT
      cd ${path.module}/functions/outgoing-message-appsync
      npm install
      npm run build
      esbuild index.ts --bundle \
        --platform=node \
        --target=node18 \
        --external:aws-xray-sdk-core \
        --external:@aws-sdk/* \
        --outfile=dist/index.js
      cd dist
      zip -r ../function.zip .
    EOT
  }
}

resource "aws_lambda_function" "outgoing_message_handler" {
  # filename         = "${path.module}/functions/outgoing-message-appsync/index.js"
  # filename         = "${path.module}/functions/outgoing-message-appsync/dist/index.js"
  filename         = "${path.module}/functions/function.zip"
  function_name    = "OutgoingMessageHandler"
  role            = aws_iam_role.outgoing_message_handler_lambda_role.arn
  handler         = "index.handler"
  runtime         = "nodejs22.x"
  memory_size     = 1024
  description     = "Sends LLM Responses to Appsync"

  # VPC 설정
  vpc_config {
    subnet_ids         = var.private_subnets
    security_group_ids = [aws_security_group.outgoing_message_handler_lambda_security_group.id]
  }

  # 환경 변수
  environment {
    variables = merge(
      var.default_environment_variables,
      {
        GRAPHQL_ENDPOINT     = aws_appsync_graphql_api.chatbot_api.uris["GRAPHQL"]
        COGNITO_USER_POOL_ID = var.cognito_user_pool_id
      }
    )
  }

  # Lambda Layer
  layers = [local.powertools_layer_js_arn]

  tracing_config {
    mode = "PassThrough"
  }

  logging_config {
    log_format = "JSON"
    log_group = aws_cloudwatch_log_group.outgoing_message_handler_lambda_log_group.name
  }

  publish = true

  depends_on = [null_resource.outgoing_message_handler_lambda_build]
}

# CloudWatch 로그 그룹
resource "aws_cloudwatch_log_group" "outgoing_message_handler_lambda_log_group" {
  name              = "/aws/lambda/outgoing-message-handler"
  retention_in_days = var.log_retention
}

# IAM Role for Lambda
resource "aws_iam_role" "outgoing_message_handler_lambda_role" {
  name = "outgoing-message-handler-role"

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
resource "aws_iam_policy" "outgoing_message_handler_lambda_role_policy" {
  name = "OutgoingMessageHandlerLambdaRolePolicy"
  policy = jsonencode({
    "Version" : "2012-10-17",
    "Statement" : [
      {
        "Effect" : "Allow",
        "Action" : [
          "appsync:*",
          "kms:*",
          "logs:*",
          "ec2:*",
          "sqs:*",
        ],
        "Resource" : "*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "outgoing_message_handler_lambda_role_attachment" {
  role       = aws_iam_role.outgoing_message_handler_lambda_role.name
  policy_arn = aws_iam_policy.outgoing_message_handler_lambda_role_policy.arn
}

# Basic execution policy for Lambda
resource "aws_iam_role_policy_attachment" "outgoing_message_handler_lambda_role_lambda_basic_execution" {
  role       = aws_iam_role.outgoing_message_handler_lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# Lambda 별칭 생성
resource "aws_lambda_alias" "outgoing_message_handler_alias" {
  name             = "Prod"
  description      = "Production alias for outgoing message handler"
  function_name    = aws_lambda_function.outgoing_message_handler.function_name
  function_version = aws_lambda_function.outgoing_message_handler.version
}

# SQS 이벤트 소스 매핑
resource "aws_lambda_event_source_mapping" "outgoing_message_handler_sqs" {
  event_source_arn = aws_sqs_queue.outgoing_messages_queue.arn
  function_name    = aws_lambda_alias.outgoing_message_handler_alias.arn
  enabled          = true

  # SQS 관련 추가 설정 (선택적)
  batch_size = 10  # 기본값: 10
  maximum_batching_window_in_seconds = 0
  # scaling_config {
  #   maximum_concurrency = 10
  # }
}

# Lambda 데이터소스 생성
resource "aws_appsync_datasource" "realtime_resolver_function" {
  api_id = aws_appsync_graphql_api.chatbot_api.id
  name   = "realtimeResolverFunction"
  type   = "AWS_LAMBDA"

  lambda_config {
    function_arn = aws_lambda_alias.realtime_resolver_lambda_alias.arn
  }

  service_role_arn = aws_iam_role.appsync_lambda_role.arn
}

# NONE 데이터소스 생성
resource "aws_appsync_datasource" "relay_source" {
  api_id = aws_appsync_graphql_api.chatbot_api.id
  name   = "relaysource"
  type   = "NONE"
}

# sendQuery Mutation 리졸버
resource "aws_appsync_resolver" "send_message" {
  api_id      = aws_appsync_graphql_api.chatbot_api.id
  type        = "Mutation"
  field       = "sendQuery"
  data_source = aws_appsync_datasource.realtime_resolver_function.name

  # # 기본 요청/응답 템플릿
  # request_template  = "{\n  \"version\": \"2018-05-29\",\n  \"operation\": \"Invoke\",\n  \"payload\": $util.toJson($context.arguments)\n}"
  # response_template = "$util.toJson($context.result)"
}

# publishResponse Mutation 리졸버
resource "aws_appsync_resolver" "publish_response" {
  api_id      = aws_appsync_graphql_api.chatbot_api.id
  type        = "Mutation"
  field       = "publishResponse"
  data_source = aws_appsync_datasource.relay_source.name

  runtime {
    name            = "APPSYNC_JS"
    runtime_version = "1.0.0"
  }

  code = file("${path.module}/functions/resolvers/publish-response-resolver.js")
}

# receiveMessages Subscription 리졸버
resource "aws_appsync_resolver" "subscription" {
  api_id      = aws_appsync_graphql_api.chatbot_api.id
  type        = "Subscription"
  field       = "receiveMessages"
  data_source = aws_appsync_datasource.relay_source.name

  runtime {
    name            = "APPSYNC_JS"
    runtime_version = "1.0.0"
  }

  code = file("${path.module}/functions/resolvers/subscribe-resolver.js")
}
