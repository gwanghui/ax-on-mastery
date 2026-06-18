variable "retain_on_delete" {
  type    = bool
  default = false
}

variable "log_retention_days" {
  type    = number
  default = 7
}

// OIDC Provider
variable "enable_cognito_federation" {
  type    = bool
  default = false
}

variable "cognito_domain" {
  type    = string
  default = ""
}

variable "custom_provider_type" {
  type    = string
  default = ""
}

variable "oidc_provider_name" {
  type    = string
  default = "OIDCProvider"
}

variable "oidc_client_id" {
  type    = string
  default = ""
}

variable "oidc_issuer_url" {
  type    = string
  default = ""
}

variable "oidc_secret_arn" {
  type    = string
  default = ""
}

# SAML Provider
variable "saml_provider_name" {
  type    = string
  default = "SAMLPovider"
}

variable "saml_metadata_url" {
  type    = string
  default = ""
}
