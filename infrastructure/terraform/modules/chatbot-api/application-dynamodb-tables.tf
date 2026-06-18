resource "aws_dynamodb_table" "application" {
  name           = "ApplicationsTable"
  billing_mode   = "PAY_PER_REQUEST"
  hash_key       = "Id"

  attribute {
    name = "Id"
    type = "S"  # STRING
  }

  # 암호화 설정
  server_side_encryption {
    enabled     = true
    kms_key_arn = var.kms_key_arn  # null이면 AWS 관리형 키 사용
  }

  # 삭제 방지
  deletion_protection_enabled = var.retain_on_delete

  # 시점 복구 활성화
  point_in_time_recovery {
    enabled = true
  }
}
