# Simulated results

These results come from the model in bench/simulate.py, not from a running cluster. The assumptions behind them are listed in simulation.md. Measured results are in results.md.

## Autoscaling

| Mode | Runs | Mean time for all pods Ready (s) | Pod p50 (s) | Pod p95 (s) |
| --- | --- | --- | --- | --- |
| Karpenter | 30 | 62.5 | 49.3 | 70.1 |
| Cluster Autoscaler | 30 | 140.4 | 88.9 | 128.7 |

![Scale up](figures/sim/scale_up.png)

![Pod startup](figures/sim/pod_ready_cdf.png)

![Scale down](figures/sim/scale_down.png)

## Compute cost

Prices are the ones recorded with each sample. Real runs read them from the AWS Pricing API and the EC2 spot price history, as described in evaluation.md.

| Mode | Samples | Mean workload nodes | Mean workload vCPU | Mean USD per hour | Spot share |
| --- | --- | --- | --- | --- | --- |
| Karpenter | 1170 | 0.5 | 14.9 | 0.372 | 73% |
| Cluster Autoscaler | 1170 | 8.6 | 34.2 | 1.643 | 0% |

![Cost](figures/sim/cost.png)
