terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.82"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.35"
    }
  }

  backend "s3" {
    key                  = "workload/terraform.tfstate"
    workspace_key_prefix = "env"
    use_lockfile         = true
    encrypt              = true
  }
}
