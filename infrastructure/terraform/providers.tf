provider "aws" {
  region = var.region
  default_tags {
    tags = {
      "Managed_By" = "Terraform"
      "Purpose" = "AXOG-AWS"
      "Provider" = "AWS-ProServe"
    }
  }
}

provider "aws" {
  alias  = "bedrock-region"
  region = var.bedrock_region
}
