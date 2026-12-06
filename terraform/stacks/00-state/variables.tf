variable "region" {
  type    = string
  default = "us-east-2"
}

variable "name_prefix" {
  type    = string
  default = "lp"
}

variable "github_owner" {
  description = "GitHub user or organization allowed to assume the CI role."
  type        = string
  default     = "TaiwoG1"
}

variable "ecr_repositories" {
  description = "Service image repositories created ahead of time. New services get theirs from the CI workflow."
  type        = list(string)
  default     = ["hello-api"]
}
