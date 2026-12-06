# Launchpad

Launchpad is an internal developer platform I built on AWS. A developer fills in a short form, and a few minutes later a new service is running in a Kubernetes cluster with autoscaling, metrics, traces, dashboards, alerts, network policy and a TLS endpoint, without writing any Kubernetes YAML.

I built it to answer a practical question: how much of the work around shipping a service can be moved from each team into one shared platform, and what does that cost in time, money and complexity? The `bench` directory measures that, and [docs/results.md](docs/results.md) reports what I measured.

## What it is made of

| Layer | Choice |
| --- | --- |
| Clusters | One hub EKS cluster and one EKS cluster per environment (`lp-dev`, `lp-prod`), all created with Terraform |
| Delivery | Argo CD on the hub, driven by ApplicationSets, with every cluster and addon described in Git |
| Compute scaling | Karpenter, with Cluster Autoscaler kept as a switchable alternative so the two can be compared |
| Cloud resources for apps | Crossplane compositions for object storage and PostgreSQL, requested with a few lines of values |
| Guardrails | Kyverno policies, enforced in prod and audited in dev |
| Observability | Prometheus on every cluster with remote write to the hub, OpenTelemetry collector, Tempo, Grafana |
| Self service | Backstage template that creates the repository, the CI pipeline and the deployment pull request |
| Golden path | One Helm chart, `charts/webservice`, that every service uses |

## Layout

```
terraform/          modules and the three stacks (state, hub, workload)
gitops/             Argo CD ApplicationSets, addon values and the in repo charts
charts/webservice/  the golden path chart
services/           one values file per service and environment
apps/hello-api/     reference service used for testing and measurement
backstage/          scaffolder template, skeleton and catalog
observability/      dashboard generator
bench/              benchmark scripts, baseline manifests and tests
docs/               architecture, runbook, evaluation method, decisions and results
scripts/            helper scripts for the hub secrets
```

## Quick start

The full walk through is in [docs/getting-started.md](docs/getting-started.md). In short:

```
make state                # state bucket, registries, CI role
make hub                  # hub cluster and Argo CD
./scripts/create-hub-secrets.sh
make workload ENV=dev     # a workload cluster that registers itself with the hub
```

After that, Argo CD installs every addon on its own, and `services/dev/platform/hello-api` shows what a deployed service looks like.

## Measuring it

```
make test                 # unit tests
make config-surface       # lines of configuration, baseline against the platform
make bench-deploy         # time to a running service
make bench-scale MODE=karpenter RUN=1
make bench-scale MODE=cluster-autoscaler RUN=1
make bench-cost MODE=karpenter
make bench-slo
make report               # figures and docs/results.md
```

The autoscaling comparison can also be run as a model with `make simulate`, which needs no AWS account. Its figures and report are labeled as simulated and kept apart from measured results, see [docs/simulation.md](docs/simulation.md).

Nothing in the report is typed in by hand. Each figure is drawn from a CSV in `bench/results`, and the cost numbers come from the AWS Pricing API when the script runs. The method and its limits are in [docs/evaluation.md](docs/evaluation.md).

## Known limits

- The Crossplane claims create the cloud resource but do not yet wire an IAM role to the workload. A service that requests a bucket reads its name from an environment variable and relies on the namespace level role of the cluster.
- Backstage uses the PostgreSQL that ships with its chart. A managed database would be the next step for a long lived install.
- The scaffolder creates public repositories and the Argo CD repository entry assumes a public gitops repository.
- Chart versions are pinned in `gitops/charts/platform-appsets/values.yaml` and the Terraform modules. They were set to the versions current when the platform was written and have not been run against a live account.
- Addon ordering is eventually consistent. Argo CD retries until CRDs exist, so the first bootstrap takes several sync cycles.

## License

MIT, see [LICENSE](LICENSE).
