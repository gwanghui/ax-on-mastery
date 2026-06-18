# SAML Provider 등록
resource "aws_cognito_identity_provider" "saml" {
  count = var.enable_cognito_federation && var.custom_provider_type == "SAML" ? 1 : 0

  provider_name = var.saml_provider_name
  user_pool_id  = module.cognito_user_pool.id
  provider_type = "SAML"

  provider_details = {
    MetadataURL = var.saml_metadata_url
  }

  attribute_mapping = {
    email                 = "email"
    email_verified        = "email_verified"
    profile               = "profile"
    "custom:chatbot_role" = "custom:chatbot_role"
  }
}
