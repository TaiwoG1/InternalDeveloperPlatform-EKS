# 3. EKS Pod Identity instead of IRSA

## Status
Accepted

## Context
IRSA needs an OIDC provider per cluster and a trust policy that names the cluster and service account. That makes it awkward to reuse a role across clusters.

## Decision
Use EKS Pod Identity associations for the load balancer controller, external-dns, Cluster Autoscaler, Argo CD and the Crossplane AWS provider.

## Consequences
Trust policies are identical across clusters and no OIDC thumbprints are involved. The pod identity agent addon has to be present, and it is installed by the cluster module.
