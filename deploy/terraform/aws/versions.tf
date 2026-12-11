terraform {
  required_version = ">= 1.8"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.80" }
  }
  # Remote state per environment; bucket and lock table are created once by the platform team.
  backend "s3" {}
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project     = "nodaa"
      Environment = var.environment
      ManagedBy   = "terraform"
      DataClass   = "pii-pseudonymised"
    }
  }
}
