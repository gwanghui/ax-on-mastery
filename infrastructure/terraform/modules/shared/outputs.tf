# 공유 설정값 모음
output "config" {
  value = local.config
}

output "vpc_id" {
  value = module.vpc.vpc_id
}

output "vpc_cidr_block" {
  value = module.vpc.vpc_cidr_block
}

output "public_subnets" {
  value = module.vpc.public_subnets
}

output "private_subnets" {
  value = module.vpc.private_subnets
}

output "isolated_subnets" {
  value = module.vpc.database_subnets
}

output "nat_public_ips" {
  value = module.vpc.nat_public_ips
}

output "private_route_table_ids" {
  value = module.vpc.private_route_table_ids
}

output "lambda_powertools_layer_arn" {
  value = "arn:aws:lambda:${data.aws_region.current.name}:017000801446:layer:AWSLambdaPowertoolsPythonV3-python311-x86_64:2"
}

# Layer ARN을 출력
output "common_lambda_layer_arn" {
  value = aws_lambda_layer_version.common_lambda_layer.arn
}

output "default_environment_variables" {
  value = local.default_environment_variables
}

output "config_parameter_name" {
  value = aws_ssm_parameter.config.name
}

output "x_origin_verify_secret_arn" {
  value = aws_secretsmanager_secret.x_origin_verify_secret.arn
}

output "api_keys_secrets_arn" {
  value = aws_secretsmanager_secret.api_keys_secret.arn
}
