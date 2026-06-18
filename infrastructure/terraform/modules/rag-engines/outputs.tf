output "open_search_collection_endpoint" {
  value = module.opensearch-vector.open_search_collection_endpoint
}

output "workspaces_table_name" {
  value = module.rag_dynamodb_tables.workspaces_table_name
}

output "workspaces_by_object_type_index_name" {
  value = module.rag_dynamodb_tables.workspaces_by_object_type_index_name
}
