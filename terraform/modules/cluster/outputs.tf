output "cluster_name" {
  value = module.eks.cluster_name
}

output "cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "cluster_ca_data" {
  value = module.eks.cluster_certificate_authority_data
}

output "cluster_arn" {
  value = module.eks.cluster_arn
}

output "vpc_id" {
  value = module.vpc.vpc_id
}

output "vpc_cidr" {
  value = module.vpc.vpc_cidr_block
}

output "private_subnet_ids" {
  value = module.vpc.private_subnets
}

output "private_route_table_ids" {
  value = module.vpc.private_route_table_ids
}

output "node_security_group_id" {
  value = module.eks.node_security_group_id
}

output "karpenter_queue_name" {
  value = local.karpenter_on ? module.karpenter[0].queue_name : ""
}

output "karpenter_node_role_name" {
  value = local.karpenter_on ? module.karpenter[0].node_iam_role_name : ""
}

output "scaling_mode" {
  value = var.scaling_mode
}
