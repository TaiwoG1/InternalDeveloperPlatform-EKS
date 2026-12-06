variable "name" {
  description = "Cluster name. Also used as the VPC name and as the Karpenter discovery tag."
  type        = string
}

variable "cluster_version" {
  description = "Kubernetes minor version for the control plane."
  type        = string
  default     = "1.31"
}

variable "vpc_cidr" {
  description = "CIDR block of the cluster VPC. Must not overlap with any peered VPC."
  type        = string
}

variable "az_count" {
  description = "Number of availability zones to spread subnets and nodes across."
  type        = number
  default     = 3
}

variable "single_nat_gateway" {
  description = "Use a single NAT gateway instead of one per zone. Cheaper, but a zone failure removes egress."
  type        = bool
  default     = false
}

variable "public_endpoint" {
  description = "Expose the Kubernetes API publicly. Needed when Argo CD in another VPC cannot reach the private endpoint."
  type        = bool
  default     = true
}

variable "public_access_cidrs" {
  description = "CIDR blocks allowed to reach the public API endpoint."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "scaling_mode" {
  description = "Node scaling engine: karpenter or cluster-autoscaler. Used to compare both under the same load."
  type        = string
  default     = "karpenter"

  validation {
    condition     = contains(["karpenter", "cluster-autoscaler"], var.scaling_mode)
    error_message = "scaling_mode must be karpenter or cluster-autoscaler."
  }
}

variable "system_instance_types" {
  description = "Instance types for the small managed node group that runs the scaling controller and CoreDNS."
  type        = list(string)
  default     = ["t3.medium"]
}

variable "system_min_size" {
  type    = number
  default = 2
}

variable "system_max_size" {
  type    = number
  default = 3
}

variable "worker_instance_types" {
  description = "Instance types for the managed worker group. Only used when scaling_mode is cluster-autoscaler."
  type        = list(string)
  default     = ["m5.large"]
}

variable "worker_min_size" {
  type    = number
  default = 1
}

variable "worker_max_size" {
  type    = number
  default = 12
}

variable "access_entries" {
  description = "Extra EKS access entries, keyed by a short name."
  type        = any
  default     = {}
}

variable "external_dns_zone_arns" {
  description = "Route 53 hosted zone ARNs that external-dns may change."
  type        = list(string)
  default     = []
}

variable "enable_crossplane_identity" {
  description = "Create the Pod Identity role used by the Crossplane AWS providers."
  type        = bool
  default     = true
}

variable "tags" {
  type    = map(string)
  default = {}
}
