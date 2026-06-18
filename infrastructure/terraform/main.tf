module "shared" {
  source = "./modules/shared"
  environment = var.environment
}

module "authentication" {
  source = "./modules/authentication"
}

module "models" {
  source = "./modules/models"
}

module "rag_engines" {
  source = "./modules/rag-engines"
  config = module.shared.config
  vpc_id = module.shared.vpc_id
  vpc_cidr_block = module.shared.vpc_cidr_block
  private_subnets = module.shared.private_subnets
  isolated_subnets = module.shared.isolated_subnets
  lambda_powertools_layer_arn = module.shared.lambda_powertools_layer_arn
  common_lambda_layer_arn = module.shared.common_lambda_layer_arn
  default_environment_variables = module.shared.default_environment_variables
}

module "chatbot-api" {
  source = "./modules/chatbot-api"
  cognito_user_pool_id = module.authentication.cognito_user_pool_id
  vpc_id = module.shared.vpc_id
  private_subnets = module.shared.private_subnets
  lambda_powertools_layer_arn = module.shared.lambda_powertools_layer_arn
  common_lambda_layer_arn = module.shared.common_lambda_layer_arn
  default_environment_variables = module.shared.default_environment_variables
  config_parameter_name = module.shared.config_parameter_name
  x_origin_verify_secret_arn = module.shared.x_origin_verify_secret_arn
  api_keys_secrets_arn = module.shared.api_keys_secrets_arn
  vpc_nat_public_ips = module.shared.nat_public_ips
}

module "langchain_interface" {
  source = "./modules/model-interfaces"
  chatbot_files_bucket_name = module.chatbot-api.files_bucket.bucket
  vpc_id = module.shared.vpc_id
  private_subnets = module.shared.private_subnets
  lambda_powertools_layer_arn = module.shared.lambda_powertools_layer_arn
  common_lambda_layer_arn = module.shared.common_lambda_layer_arn
  default_environment_variables = module.shared.default_environment_variables
  config_parameter_name = module.shared.config_parameter_name
  sessions_table_name = module.chatbot-api.sessions_table_name
  session_by_user_id_index_name = module.chatbot-api.sessions_table_gsi_name
  application_table_name = module.chatbot-api.application_table_name
  api_keys_secrets_arn = module.shared.api_keys_secrets_arn
  message_topic_arn = module.chatbot-api.message_topic_arn
  open_search_collection_endpoint = module.rag_engines.open_search_collection_endpoint
  workspaces_table_name = module.rag_engines.workspaces_table_name
  workspaces_by_object_type_index_name = module.rag_engines.workspaces_by_object_type_index_name
  messages_topic_arn = module.chatbot-api.message_topic_arn
}

module "user_interface" {
  source = "./modules/user-interface"
  chatbot_files_bucket_name = module.chatbot-api.files_bucket.bucket
  upload_bucket_name = ""
  cognito_user_pool_client_id = module.authentication.cognito_user_pool_client_id
  cognito_user_pool_id = module.authentication.cognito_user_pool_id
  graphql_api_url = module.chatbot-api.graphql_api_url
}
