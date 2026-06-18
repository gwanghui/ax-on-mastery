locals {
  workspaces_table_gsi_name = "by_object_type_idx"
}

# DynamoDB 테이블 생성
resource "aws_dynamodb_table" "workspaces" {
  name         = "Workspaces"
  billing_mode = "PAY_PER_REQUEST"

  hash_key  = "workspace_id"
  range_key = "object_type"

  attribute {
    name = "workspace_id"
    type = "S"
  }

  attribute {
    name = "object_type"
    type = "S"
  }

  attribute {
    name = "created_at"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }

  server_side_encryption {
    enabled     = true
    kms_key_arn = var.kms_key_arn != "" ? var.kms_key_arn : null
  }

  lifecycle {
    // TODO: var.ratain_on_delete에 따라 삭제 방지 설정
    prevent_destroy = false
  }

  # 글로벌 보조 인덱스 (GSI) 추가
  global_secondary_index {
    name            = local.workspaces_table_gsi_name
    hash_key        = "object_type"
    range_key       = "created_at"
    projection_type = "ALL"
  }
}


resource "aws_dynamodb_table" "documents" {
  name         = "Documents"
  billing_mode = "PAY_PER_REQUEST"

  hash_key  = "workspace_id"
  range_key = "document_id"

  attribute {
    name = "workspace_id"
    type = "S"
  }

  attribute {
    name = "document_id"
    type = "S"
  }

  attribute {
    name = "compound_sort_key"
    type = "S"
  }

  attribute {
    name = "status"
    type = "S"
  }

  attribute {
    name = "document_type"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }

  server_side_encryption {
    enabled     = true
    kms_key_arn = var.kms_key_arn != "" ? var.kms_key_arn : null
  }

  lifecycle {
    // TODO: var.ratain_on_delete에 따라 삭제 방지 설정
    prevent_destroy = false
  }

  # Global Secondary Index - documentsByCompoundKeyIndexName
  global_secondary_index {
    name            = "by_compound_key_idx"
    hash_key        = "workspace_id"
    range_key       = "compound_sort_key"
    projection_type = "ALL"
  }

  # Global Secondary Index - documentsByStatusIndexName
  global_secondary_index {
    name            = "by_status_idx"
    hash_key        = "status"
    range_key       = "document_type"
    projection_type = "ALL"
  }
}
