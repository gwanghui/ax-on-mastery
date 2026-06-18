locals {
  sessions_table_gsi_name = "byUserId"
}

resource "aws_dynamodb_table" "sessions_table" {
  name           = "SessionsTable"
  billing_mode   = "PAY_PER_REQUEST"
  hash_key       = "SessionId"
  range_key      = "UserId"

  point_in_time_recovery {
    enabled = true
  }

  # 기본 키 속성 정의
  attribute {
    name = "SessionId"
    type = "S"
  }

  attribute {
    name = "UserId"
    type = "S"
  }

  # GSI 설정
  global_secondary_index {
    name            = local.sessions_table_gsi_name
    hash_key        = "UserId"
    projection_type = "ALL"
  }

  # 암호화 설정
  server_side_encryption {
    enabled     = true
    kms_key_arn = var.kms_key_arn != null ? var.kms_key_arn : null
  }

  # 삭제 정책
  deletion_protection_enabled = var.retain_on_delete == true ? true : false
}
