output "workspaces_table_name" {
  description = "DynamoDB Workspaces table name"
  value       = aws_dynamodb_table.workspaces.name
}

output "workspaces_by_object_type_index_name" {
  description = "DynamoDB Workspaces table by_object_type index name"
  value       = local.workspaces_table_gsi_name
}
