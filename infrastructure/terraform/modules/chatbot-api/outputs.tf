# DynamoDB 테이블
output "session_table_arn" {
  value = aws_dynamodb_table.sessions_table.arn
}

output "sessions_table_name" {
  value = aws_dynamodb_table.sessions_table.name
}

output "sessions_table_gsi_name" {
  value = local.sessions_table_gsi_name
}

output "application_table" {
  value = aws_dynamodb_table.application
}

output "application_table_arn" {
  value = aws_dynamodb_table.application.arn
}

output "application_table_name" {
  value = aws_dynamodb_table.application.name
}

# GraphQL
output "graphql_api_url" {
  value = aws_appsync_graphql_api.chatbot_api.uris["GRAPHQL"]
}

output "query_resolver_arns" {
  value = {
    for k, v in aws_appsync_resolver.query_resolvers : k => v.arn
  }
}

output "mutation_resolver_arns" {
  value = {
    for k, v in aws_appsync_resolver.mutation_resolvers : k => v.arn
  }
}

output "message_topic_arn" {
  value = aws_sns_topic.messages_topic.arn
}

# S3 버킷
output "log_bucket" {
  value = aws_s3_bucket.logs
}

output "files_bucket" {
  value = aws_s3_bucket.files
}

output "user_feedback_bucket" {
  value = aws_s3_bucket.user_feedback
}
