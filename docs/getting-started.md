# Getting started

## Prerequisites

An AWS account with permission to create EKS, VPC, IAM, Route 53 and ECR resources, a public Route 53 hosted zone for the base domain, a GitHub account, and these tools installed: Terraform 1.10 or newer, kubectl, Helm, the AWS CLI and Python 3.12.

## 1. State and registries

The defaults in `terraform/stacks/00-state/variables.tf`, including `github_owner`, can be overridden with a `terraform.tfvars` file. Then:

```
make state
```

This creates the state bucket, the container registries, the GitHub OIDC provider and the role that CI assumes.

## 2. Hub

```
cd terraform/stacks/10-hub
cp backend.hcl.example backend.hcl
cp terraform.tfvars.example terraform.tfvars
# backend.hcl holds the state bucket and region, terraform.tfvars the base domain and repository URL
cd ../../..
make hub
```

When it finishes, `aws eks update-kubeconfig --name lp-hub --alias lp-hub` gives kubectl access. Argo CD starts reconciling the addon ApplicationSets on its own.

## 3. Hub secrets

Backstage and Grafana read their credentials from secrets that are not stored in Git. Export the values listed at the top of `scripts/create-hub-secrets.sh` and run it.

## 4. Workload clusters

```
cd terraform/stacks/20-workload
cp backend.hcl.example backend.hcl
cp terraform.tfvars.example terraform.tfvars
cd ../../..
make workload ENV=dev
make workload ENV=prod
```

Each run creates the cluster, peers it with the hub, and writes the registration secret into Argo CD. Within a few sync cycles the cluster has Karpenter, Kyverno, Crossplane, the monitoring agents and the sample service.

To compare scaling modes, set `scaling_mode = "cluster-autoscaler"` in the tfvars of a second dev cluster.

## 5. Check it

```
kubectl --context lp-hub -n argocd get applications
kubectl --context lp-dev -n platform get pods
```

Grafana is served at `https://grafana.platform.example.com` and Backstage at `https://backstage.platform.example.com`, where `platform.example.com` is the base domain.

## Tearing it down

```
make destroy-workload ENV=prod
make destroy-workload ENV=dev
make destroy-hub
```

Destroy the workload clusters first. Load balancers created by the controllers can hold subnets, so delete the services and ingresses in Argo CD before destroying if a destroy stalls.
