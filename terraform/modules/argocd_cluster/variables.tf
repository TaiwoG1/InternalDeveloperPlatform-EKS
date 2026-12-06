variable "name" {
  type = string
}

variable "server" {
  type = string
}

variable "in_cluster" {
  description = "Register the cluster Argo CD itself runs in."
  type        = bool
  default     = false
}

variable "ca_data" {
  type    = string
  default = ""
}

variable "access_role_arn" {
  type    = string
  default = ""
}

variable "labels" {
  type = map(string)
}

variable "annotations" {
  type = map(string)
}
