output "cluster_name" {
  value = module.cluster.cluster_name
}

output "cluster_endpoint" {
  value = module.cluster.cluster_endpoint
}

output "cluster_ca_data" {
  value = module.cluster.cluster_ca_data
}

output "vpc_id" {
  value = module.cluster.vpc_id
}

output "vpc_cidr" {
  value = module.cluster.vpc_cidr
}

output "private_route_table_ids" {
  value = module.cluster.private_route_table_ids
}

output "node_security_group_id" {
  value = module.cluster.node_security_group_id
}

output "argocd_role_arn" {
  value = module.argocd.role_arn
}

output "internal_zone_id" {
  value = aws_route53_zone.internal.zone_id
}

output "internal_domain" {
  value = var.internal_domain
}

output "public_zone_arn" {
  value = data.aws_route53_zone.public.arn
}

output "argocd_url" {
  value = "https://argocd.${var.base_domain}"
}
