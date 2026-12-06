variable "environment" {
  description = "Environment name, either dev or prod. Selects the DNS label and the Argo CD labels."
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment must be dev or prod."
  }
}

variable "region" {
  type    = string
  default = "us-east-2"
}

variable "name_prefix" {
  type    = string
  default = "lp"
}

variable "base_domain" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "cluster_version" {
  type    = string
  default = "1.31"
}

variable "scaling_mode" {
  type    = string
  default = "karpenter"
}

variable "single_nat_gateway" {
  type    = bool
  default = false
}

variable "hub_state_bucket" {
  description = "Bucket that holds the hub stack state."
  type        = string
}

variable "hub_state_key" {
  type    = string
  default = "hub/terraform.tfstate"
}
