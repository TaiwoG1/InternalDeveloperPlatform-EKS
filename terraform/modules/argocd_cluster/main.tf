locals {
  config = var.in_cluster ? jsonencode({
    tlsClientConfig = { insecure = false }
    }) : jsonencode({
    awsAuthConfig = {
      clusterName = var.name
      roleARN     = var.access_role_arn
    }
    tlsClientConfig = {
      insecure = false
      caData   = var.ca_data
    }
  })
}

resource "kubernetes_secret_v1" "cluster" {
  metadata {
    name        = "cluster-${var.name}"
    namespace   = "argocd"
    labels      = merge({ "argocd.argoproj.io/secret-type" = "cluster" }, var.labels)
    annotations = var.annotations
  }

  data = {
    name   = var.name
    server = var.server
    config = local.config
  }
}
