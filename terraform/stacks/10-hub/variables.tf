variable "region" {
  type    = string
  default = "us-east-2"
}

variable "name_prefix" {
  type    = string
  default = "lp"
}

variable "base_domain" {
  description = "Public Route 53 zone name that hosts the platform, for example platform.example.com."
  type        = string
}

variable "internal_domain" {
  description = "Private zone used for hub endpoints that workload clusters reach over VPC peering."
  type        = string
  default     = "platform.internal"
}

variable "repo_url" {
  type    = string
  default = "https://github.com/TaiwoG1/InternalDeveloperPlatform-EKS.git"
}

variable "repo_revision" {
  type    = string
  default = "main"
}

variable "vpc_cidr" {
  type    = string
  default = "10.10.0.0/16"
}

variable "cluster_version" {
  type    = string
  default = "1.31"
}
