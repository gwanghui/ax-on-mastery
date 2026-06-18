module "rag_dynamodb_tables" {
	source = "./rag-dynamodb-tables"
}

module "sagemaker_rag_models" {
	source = "./sagemaker-rag-models"
	config = var.config
}

module "opensearch-vector" {
	source = "./opensearch-vector"
	vpc_id = var.vpc_id
	vpc_cidr_block = var.vpc_cidr_block
	isolated_subnets = var.isolated_subnets
	private_subnets = var.private_subnets
	lambda_powertools_layer_arn = var.lambda_powertools_layer_arn
	common_lambda_layer_arn = var.common_lambda_layer_arn
	default_environment_variables = var.default_environment_variables
	workspaces_table_name = module.rag_dynamodb_tables.workspaces_table_name
	workspaces_by_object_type_index_name = module.rag_dynamodb_tables.workspaces_by_object_type_index_name
}
