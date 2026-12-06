provider "aws" {
  region = var.region

  default_tags {
    tags = {
      "launchpad.io/stack" = "hub"
      "managed-by"         = "terraform"
    }
  }
}

data "aws_caller_identity" "current" {}

data "aws_route53_zone" "public" {
  name         = var.base_domain
  private_zone = false
}

locals {
  cluster_name = "${var.name_prefix}-hub"
}

resource "aws_route53_zone" "internal" {
  name = var.internal_domain

  vpc {
    vpc_id = module.cluster.vpc_id
  }

  lifecycle {
    ignore_changes = [vpc]
  }
}

resource "aws_acm_certificate" "wildcard" {
  domain_name       = "*.${var.base_domain}"
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_route53_record" "wildcard_validation" {
  for_each = {
    for o in aws_acm_certificate.wildcard.domain_validation_options : o.domain_name => {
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

resource "aws_acm_certificate_validation" "wildcard" {
  certificate_arn         = aws_acm_certificate.wildcard.arn
  validation_record_fqdns = [for r in aws_route53_record.wildcard_validation : r.fqdn]
}

module "cluster" {
  source = "../../modules/cluster"

  name            = local.cluster_name
  cluster_version = var.cluster_version
  vpc_cidr        = var.vpc_cidr
  scaling_mode    = "karpenter"

  external_dns_zone_arns = [
    data.aws_route53_zone.public.arn,
    "arn:aws:route53:::hostedzone/${aws_route53_zone.internal.zone_id}",
  ]

  enable_crossplane_identity = false
}

provider "kubernetes" {
  host                   = module.cluster.cluster_endpoint
  cluster_ca_certificate = base64decode(module.cluster.cluster_ca_data)

  exec {
    api_version = "client.authentication.k8s.io/v1beta1"
    command     = "aws"
    args        = ["eks", "get-token", "--cluster-name", local.cluster_name, "--region", var.region]
  }
}

provider "helm" {
  kubernetes {
    host                   = module.cluster.cluster_endpoint
    cluster_ca_certificate = base64decode(module.cluster.cluster_ca_data)

    exec {
      api_version = "client.authentication.k8s.io/v1beta1"
      command     = "aws"
      args        = ["eks", "get-token", "--cluster-name", local.cluster_name, "--region", var.region]
    }
  }
}

module "argocd" {
  source = "../../modules/argocd"

  cluster_name    = local.cluster_name
  name_prefix     = var.name_prefix
  repo_url        = var.repo_url
  revision        = var.repo_revision
  base_domain     = var.base_domain
  certificate_arn = aws_acm_certificate_validation.wildcard.certificate_arn
}

module "hub_registration" {
  source = "../../modules/argocd_cluster"

  name       = local.cluster_name
  server     = "https://kubernetes.default.svc"
  in_cluster = true

  labels = {
    "launchpad.io/managed" = "true"
    "launchpad.io/role"    = "hub"
    "launchpad.io/env"     = "hub"
    "launchpad.io/scaling" = "karpenter"
  }

  annotations = {
    "launchpad.io/region"            = var.region
    "launchpad.io/account-id"        = data.aws_caller_identity.current.account_id
    "launchpad.io/vpc-id"            = module.cluster.vpc_id
    "launchpad.io/private-subnets"   = join(",", module.cluster.private_subnet_ids)
    "launchpad.io/node-sg"           = module.cluster.node_security_group_id
    "launchpad.io/karpenter-queue"   = module.cluster.karpenter_queue_name
    "launchpad.io/karpenter-role"    = module.cluster.karpenter_node_role_name
    "launchpad.io/base-domain"       = var.base_domain
    "launchpad.io/internal-domain"   = var.internal_domain
    "launchpad.io/certificate-arn"   = aws_acm_certificate_validation.wildcard.certificate_arn
  }

  depends_on = [module.argocd]
}
