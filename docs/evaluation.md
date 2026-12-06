# Evaluation method

The platform makes four claims, and each one is tested by a script in `bench`. This document says what is measured, how, and where the measurement can mislead.

## 1. Less configuration

`bench/config_surface.py` counts non blank, non comment lines in two places: the plain Kubernetes manifests in `bench/baseline/hello-api`, and the values file in `services/dev/platform/hello-api`. Both describe the same service with the same security context, probes, autoscaling, network policy, ingress and monitoring.

Limit: line count is a proxy. It ignores that the chart itself has to be written and maintained once. The saving is real per service and grows with the number of services, but the chart is a fixed cost.

## 2. Time to a running service

`bench/deploy_time.py` runs paired trials against the dev cluster, each with a fresh service name. On the platform path the clock starts when a values file is pushed to Git and stops when the Deployment has all replicas available. On the baseline path the clock starts at `kubectl apply` and stops at the same condition. The order alternates between trials so image caching does not favour one path.

Limit: the platform path includes the Argo CD refresh interval unless a webhook is configured, so it can be slower than a direct apply. That is a cost of the GitOps model, and the result is reported as measured. It also does not include the time a developer spends writing manifests, which the first measurement approximates by counting lines written.

## 3. Autoscaling behaviour

`bench/scale_test.py` creates a Deployment of CPU requesting pods that cannot fit on the existing nodes, then records ready nodes, ready pods and pending pods every five seconds, and the time from creation to Ready for each pod. After the pods are all ready it deletes the Deployment and keeps sampling to see how fast nodes are removed. The test is run once per scaling mode on clusters of the same shape, and repeated several times with `RUN=n`.

Limits: spot capacity and instance availability vary by hour, so single runs are noisy. I report the median across runs in the figures, and the individual pod times in the distribution plot.

## 4. Cost

`bench/cost_report.py` reads the live nodes, looks up the on demand price from the AWS Pricing API and the spot price from the EC2 spot price history, and appends an hourly total. It is meant to be run on a schedule during a test. No price is stored in the repository.

Limit: it covers node compute only. Load balancers, NAT gateways, EBS volumes, data transfer and the EKS control plane fee are the same in both modes and are excluded on purpose. Spot prices move, so cost differences between two runs on different days include market movement.

## 5. Service level objectives

`bench/slo_report.py` queries the hub Prometheus for request availability and p95 latency over one, six and twenty four hour windows for each service. The availability target is the same value used by the burn rate alerts.

## Statistics

`bench/lib/stats.py` provides percentiles and a percentile bootstrap confidence interval (5000 resamples, fixed seed) for the mean. Tables report n, mean, standard deviation, p50, p95 and the 95 percent interval. With ten trials the intervals are wide, and I say so when they overlap.

## Reproducing

```
make bench-deploy
make bench-scale MODE=karpenter RUN=1
make bench-scale MODE=cluster-autoscaler RUN=1
make bench-cost MODE=karpenter
make bench-slo
make report
```

The unit tests in `bench/tests` cover the statistics and time helpers and run in CI.
