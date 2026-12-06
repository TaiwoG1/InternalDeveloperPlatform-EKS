data "aws_caller_identity" "current" {}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRole", "sts:TagSession"]

    principals {
      type        = "Service"
      identifiers = ["pods.eks.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "assume_spokes" {
  statement {
    sid     = "AssumeSpokeAccessRoles"
    actions = ["sts:AssumeRole"]
    resources = [
      "arn:aws:iam::${data.aws_caller_identity.current.account_id}:role/${var.name_prefix}-*-argocd-access",
    ]
  }
}

resource "aws_iam_role" "argocd" {
  name               = "${var.cluster_name}-argocd"
  assume_role_policy = data.aws_iam_policy_document.trust.json
  tags               = var.tags
}

resource "aws_iam_role_policy" "assume_spokes" {
  name   = "assume-spoke-access-roles"
  role   = aws_iam_role.argocd.id
  policy = data.aws_iam_policy_document.assume_spokes.json
}

resource "aws_eks_pod_identity_association" "argocd" {
  for_each = toset([
    "argocd-application-controller",
    "argocd-server",
    "argocd-applicationset-controller",
  ])

  cluster_name    = var.cluster_name
  namespace       = "argocd"
  service_account = each.value
  role_arn        = aws_iam_role.argocd.arn
  tags            = var.tags
}

resource "helm_release" "argocd" {
  name             = "argocd"
  namespace        = "argocd"
  create_namespace = true
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-cd"
  version          = var.chart_version
  timeout          = 900

  values = [yamlencode({
    global = {
      domain = "argocd.${var.base_domain}"
    }
    configs = {
      repositories = {
        karpenter-oci = {
          type      = "helm"
          name      = "karpenter"
          url       = "public.ecr.aws/karpenter"
          enableOCI = "true"
        }
      }
      params = {
        "server.insecure" = true
      }
      cm = {
        "application.resourceTrackingMethod" = "annotation"
        "timeout.reconciliation"             = "120s"
      }
    }
    server = {
      ingress = {
        enabled          = true
        ingressClassName = "alb"
        annotations = {
          "alb.ingress.kubernetes.io/scheme"           = "internet-facing"
          "alb.ingress.kubernetes.io/target-type"      = "ip"
          "alb.ingress.kubernetes.io/listen-ports"     = jsonencode([{ HTTPS = 443 }])
          "alb.ingress.kubernetes.io/certificate-arn"  = var.certificate_arn
          "alb.ingress.kubernetes.io/healthcheck-path" = "/healthz"
        }
      }
    }
  })]

  depends_on = [aws_eks_pod_identity_association.argocd]
}

resource "helm_release" "argocd_apps" {
  name       = "argocd-apps"
  namespace  = "argocd"
  repository = "https://argoproj.github.io/argo-helm"
  chart      = "argocd-apps"
  version    = var.apps_chart_version

  values = [yamlencode({
    projects = {
      platform = {
        namespace                = "argocd"
        description              = "Platform addons and controllers"
        sourceRepos              = ["*"]
        destinations             = [{ server = "*", namespace = "*" }]
        clusterResourceWhitelist = [{ group = "*", kind = "*" }]
      }
      workloads = {
        namespace    = "argocd"
        description  = "Team services deployed through the golden path"
        sourceRepos  = [var.repo_url]
        destinations = [{ server = "*", namespace = "*" }]
        clusterResourceWhitelist = [
          { group = "", kind = "Namespace" },
        ]
      }
    }
    applications = {
      platform-appsets = {
        namespace = "argocd"
        project   = "platform"
        source = {
          repoURL        = var.repo_url
          targetRevision = var.revision
          path           = "gitops/charts/platform-appsets"
          helm = {
            valuesObject = {
              repoURL  = var.repo_url
              revision = var.revision
            }
          }
        }
        destination = {
          server    = "https://kubernetes.default.svc"
          namespace = "argocd"
        }
        syncPolicy = {
          automated = {
            prune    = true
            selfHeal = true
          }
        }
      }
    }
  })]

  depends_on = [helm_release.argocd]
}
