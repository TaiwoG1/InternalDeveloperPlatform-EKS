provider "aws" {
  region = var.region

  default_tags {
    tags = {
      "launchpad.io/stack" = "workload"
      "launchpad.io/env"   = var.environment
      "managed-by"         = "terraform"
    }
  }
}

data "aws_caller_identity" "current" {}

data "terraform_remote_state" "hub" {
  backend = "s3"

  config = {
    bucket = var.hub_state_bucket
    key    = var.hub_state_key
    region = var.region
  }
}

data "aws_route53_zone" "public" {
  name         = var.base_domain
  private_zone = false
}

locals {
  hub          = data.terraform_remote_state.hub.outputs
  cluster_name = "${var.name_prefix}-${var.environment}"
}

data "aws_iam_policy_document" "argocd_access_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "AWS"
      identifiers = [local.hub.argocd_role_arn]
    }
  }
}

resource "aws_iam_role" "argocd_access" {
  name               = "${local.cluster_name}-argocd-access"
  assume_role_policy = data.aws_iam_policy_document.argocd_access_trust.json
}

module "cluster" {
  source = "../../modules/cluster"

  name               = local.cluster_name
  cluster_version    = var.cluster_version
  vpc_cidr           = var.vpc_cidr
  scaling_mode       = var.scaling_mode
  single_nat_gateway = var.single_nat_gateway

  external_dns_zone_arns = [data.aws_route53_zone.public.arn]

  access_entries = {
    argocd = {
      principal_arn = aws_iam_role.argocd_access.arn
      policy_associations = {
        admin = {
          policy_arn   = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy"
          access_scope = { type = "cluster" }
        }
      }
    }
  }
}

# Network path to the hub, used for remote write and trace export.

resource "aws_vpc_peering_connection" "hub" {
  vpc_id      = module.cluster.vpc_id
  peer_vpc_id = local.hub.vpc_id
  auto_accept = true

  tags = {
    Name = "${local.cluster_name}-to-hub"
  }
}

resource "aws_route" "to_hub" {
  count                     = length(module.cluster.private_route_table_ids)
  route_table_id            = module.cluster.private_route_table_ids[count.index]
  destination_cidr_block    = local.hub.vpc_cidr
  vpc_peering_connection_id = aws_vpc_peering_connection.hub.id
}

resource "aws_route" "from_hub" {
  count                     = length(local.hub.private_route_table_ids)
  route_table_id            = local.hub.private_route_table_ids[count.index]
  destination_cidr_block    = module.cluster.vpc_cidr
  vpc_peering_connection_id = aws_vpc_peering_connection.hub.id
}

resource "aws_vpc_security_group_ingress_rule" "hub_prometheus" {
  security_group_id = local.hub.node_security_group_id
  cidr_ipv4         = module.cluster.vpc_cidr
  ip_protocol       = "tcp"
  from_port         = 9090
  to_port           = 9090
  description       = "Remote write from ${local.cluster_name}"
}

resource "aws_vpc_security_group_ingress_rule" "hub_otlp" {
  security_group_id = local.hub.node_security_group_id
  cidr_ipv4         = module.cluster.vpc_cidr
  ip_protocol       = "tcp"
  from_port         = 4317
  to_port           = 4317
  description       = "Trace export from ${local.cluster_name}"
}

resource "aws_route53_zone_association" "internal" {
  zone_id = local.hub.internal_zone_id
  vpc_id  = module.cluster.vpc_id
}

# Wildcard certificate for services in this environment.

resource "aws_acm_certificate" "env" {
  domain_name       = "*.${var.environment}.${var.base_domain}"
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_route53_record" "env_validation" {
  for_each = {
    for o in aws_acm_certificate.env.domain_validation_options : o.domain_name => {
      name   = o.resource_record_name
      record = o.resource_record_value
      type   = o.resource_record_type
    }
  }

  zone_id         = data.aws_route53_zone.public.zone_id
  name            = each.value.name
  type            = each.value.type
  records         = [each.value.record]
  ttl             = 60
  allow_overwrite = true
}

resource "aws_acm_certificate_validation" "env" {
  certificate_arn         = aws_acm_certificate.env.arn
  validation_record_fqdns = [for r in aws_route53_record.env_validation : r.fqdn]
}

# Registration in the hub Argo CD.

provider "kubernetes" {
  alias                  = "hub"
  host                   = local.hub.cluster_endpoint
  cluster_ca_certificate = base64decode(local.hub.cluster_ca_data)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", local.hub.cluster_name, "--region", var.region]
  }
}

module "registration" {
  source = "../../modules/argocd_cluster"

  providers = {
    kubernetes = kubernetes.hub
  }

  name            = local.cluster_name
  server          = module.cluster.cluster_endpoint
  ca_data         = module.cluster.cluster_ca_data
  access_role_arn = aws_iam_role.argocd_access.arn

  labels = {
    "launchpad.io/managed" = "true"
    "launchpad.io/role"    = "workload"
    "launchpad.io/env"     = var.environment
    "launchpad.io/scaling" = var.scaling_mode
  }

  annotations = {
    "launchpad.io/region"          = var.region
    "launchpad.io/account-id"      = data.aws_caller_identity.current.account_id
    "launchpad.io/vpc-id"          = module.cluster.vpc_id
    "launchpad.io/private-subnets" = join(",", module.cluster.private_subnet_ids)
    "launchpad.io/node-sg"         = module.cluster.node_security_group_id
    "launchpad.io/karpenter-queue" = module.cluster.karpenter_queue_name
    "launchpad.io/karpenter-role"  = module.cluster.karpenter_node_role_name
    "launchpad.io/base-domain"     = var.base_domain
    "launchpad.io/internal-domain" = local.hub.internal_domain
    "launchpad.io/certificate-arn" = aws_acm_certificate_validation.env.certificate_arn
  }
}
