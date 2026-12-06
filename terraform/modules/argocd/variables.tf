variable "cluster_name" {
  type = string
}

variable "name_prefix" {
  description = "Prefix shared by every cluster. Spoke access roles must match name_prefix-*-argocd-access."
  type        = string
}

variable "repo_url" {
  type = string
}

variable "revision" {
  type    = string
  default = "main"
}

variable "base_domain" {
  type = string
}

variable "certificate_arn" {
  description = "ACM certificate ARN used by the Argo CD ingress."
  type        = string
}

variable "chart_version" {
  type    = string
  default = "7.7.10"
}

variable "apps_chart_version" {
  type    = string
  default = "2.0.2"
}

variable "tags" {
  type    = map(string)
  default = {}
}
