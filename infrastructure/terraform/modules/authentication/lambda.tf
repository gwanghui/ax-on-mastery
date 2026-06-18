# resource "aws_iam_role" "lambda_role" {
#   name = "lambdaRoleAddUserToGroup"
#
#   assume_role_policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [{
#       Action    = "sts:AssumeRole"
#       Effect    = "Allow"
#       Principal = {
#         Service = "lambda.amazonaws.com"
#       }
#     }]
#   })
# }
#
# resource "aws_iam_policy" "add_user_to_group_policy" {
#   name = "AddUserToGroupPolicy"
#
#   policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [{
#       Effect   = "Allow"
#       Action   = [
#         "cognito-idp:AdminAddUserToGroup",
#         "cognito-idp:AdminListGroupsForUser",
#         "cognito-idp:AdminRemoveUserFromGroup"
#       ]
#       Resource = module.cognito_user_pool.arn
#     }]
#   })
# }
#
# resource "aws_lambda_function" "add_user_to_group" {
#   function_name    = "AddFederatedUserToUserGroup"
#   handler         = "index.handler"
#   runtime         = "python3.12"
#   role            = aws_iam_role.lambda_role.arn
#   filename        = "lambda/add_user_to_group.zip"
#   source_code_hash = filebase64sha256("lambda/add_user_to_group.zip")
# }
#
# resource "aws_lambda_permission" "cognito_post_auth_trigger" {
#   statement_id  = "AllowExecutionFromCognito"
#   action        = "lambda:InvokeFunction"
#   function_name = aws_lambda_function.add_user_to_group.function_name
#   principal     = "cognito-idp.amazonaws.com"
#   source_arn    = module.cognito_user_pool.arn
# }
#
# resource "aws_cognito_user_pool_lambda_config" "post_auth_trigger" {
#   user_pool_id = module.cognito_user_pool.id
#   post_authentication = aws_lambda_function.add_user_to_group.arn
# }
