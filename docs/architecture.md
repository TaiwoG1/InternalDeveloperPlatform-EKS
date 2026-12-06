# Architecture

## Clusters

I use a hub and spoke layout. The hub cluster, `lp-hub`, runs the tools that serve the whole platform: Argo CD, Backstage, Grafana, Tempo and the central Prometheus. The workload clusters, `lp-dev` and `lp-prod`, run only workloads and the agents they need.

Keeping the control tools out of the workload clusters means a bad deployment in dev cannot take down Argo CD, and prod can be rebuilt without touching the hub.

## Network

Each workload VPC is peered with the hub VPC. The hub exposes Prometheus (port 9090) and Tempo (port 4317) through internal load balancers, and external-dns publishes them in a private Route 53 zone, `platform.internal`, which is associated with every workload VPC. Workload clusters therefore reach the hub by name without any public exposure. Security group rules on the hub node group allow only those two ports from the peered CIDR ranges.

## Identity

Pods get AWS access through EKS Pod Identity rather than IRSA, which removes the need for per cluster OIDC providers and trust policy edits. Cluster access uses access entries instead of the aws-auth ConfigMap.

Argo CD reaches the workload clusters by role chaining. The Argo CD service accounts on the hub assume an `lp-dev-argocd-access` or `lp-prod-argocd-access` role in the target account, and that role has an access entry on the workload cluster. No long lived cluster credentials exist.

## GitOps

A single root application deploys the `platform-appsets` chart. That chart renders one ApplicationSet for each addon listed in its `values.yaml`. Each ApplicationSet selects clusters by label, so adding a cluster means registering it with the right labels and nothing else.

Cluster registration is a Kubernetes secret that carries labels (`launchpad.io/role`, `launchpad.io/env`, `launchpad.io/scaling`) and annotations (region, account, VPC, subnets, Karpenter queue and role, domains, certificate). The ApplicationSets inject these annotations into Helm values, which is how the same chart configures itself differently in each cluster.

Services use a second pattern. A matrix generator combines the cluster list with the Git directory layout `services/dev/platform/hello-api`, so creating a values file at that path creates the application.

## Scaling

The cluster module takes a `scaling_mode`. With `karpenter`, the cluster keeps only a small tainted system node group and Karpenter provisions everything else from the `general` NodePool, mixing spot and on demand capacity and consolidating under used nodes. With `cluster-autoscaler`, a managed node group named `workers` is created and the Cluster Autoscaler addon is enabled instead. The same workload can then be run under each mode and compared.

## Cloud resources for applications

Crossplane runs in each workload cluster with the Upbound AWS providers. Two composite resources are defined: `ObjectBucket` (bucket, public access block, encryption, versioning) and `PostgresInstance` (security group, subnet group, RDS instance, connection secret). The golden path chart creates a claim when `bucket.enabled` or `postgres.enabled` is set.

## Guardrails

Kyverno policies require resource requests, forbid the `latest` tag, require a non root user and require a team label. In dev they audit, and in prod they enforce, so mistakes show up early without blocking experiments.

## Observability

Every workload cluster runs Prometheus and remote writes to the hub, so Grafana on the hub sees all clusters. Services emit OTLP to an OpenTelemetry gateway collector, which forwards traces to Tempo and derives RED metrics through the spanmetrics connector. Dashboards are generated from Python by `observability/dashboards/build.py` and shipped as ConfigMaps that the Grafana sidecar loads. Alert rules in `platform-rules` cover multi window burn rate on availability, pods stuck pending, nodes not ready and failing remote write.

## Self service

The Backstage template `new-service` runs five steps. It generates a service repository from the skeleton, publishes it, generates a values file, opens a pull request against this repository, and registers the component in the catalog. When the pull request is merged, Argo CD creates the application in `lp-dev`.
