# locals.tf 또는 main.tf
locals {
  default_environment_variables = {
    POWERTOOLS_DEV              = "false"
    LOG_LEVEL                   = "INFO"
    POWERTOOLS_LOGGER_LOG_EVENT = "false"
    POWERTOOLS_SERVICE_NAME     = "chatbot"
    AWS_XRAY_SDK_ENABLED        = "false"
    POWERTOOLS_TRACE_DISABLED   = "true"
  }
}
