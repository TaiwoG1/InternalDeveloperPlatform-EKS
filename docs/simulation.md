# Simulation

I built a model of the autoscaling comparison so it can be studied without a cluster, since a cluster run costs money and takes hours to repeat. It follows the same burst as the measured run in `bench/scale_test.py` and produces files with the same columns. The model is in `bench/simulate.py`. Its output is kept in `bench/results/sim` and `docs/figures/sim`, and it is reported in [results_simulated.md](results_simulated.md). It is never merged with measured data, and every simulated figure carries a note in its corner saying so.

## What is modelled

A burst of 60 pods, each asking for one vCPU, arrives on a cluster that has only its two system nodes. The burst is held for four minutes, then removed, and the model keeps running for fifteen more minutes to see how each autoscaler shrinks the cluster. The model steps one second at a time.

For Karpenter, pending pods are collected in a batching window (one second idle, ten seconds at most, which are the project defaults). It then launches enough nodes to hold the pods that no incoming node already covers, choosing the smallest instance size that fits what remains and falling back to the largest. Each node is spot with a probability equal to the spot share. After the burst, empty nodes are consolidated after the `consolidateAfter` value in `gitops/charts/karpenter-config`, subject to the 10 percent disruption budget set in the NodePool.

For Cluster Autoscaler, the loop scans every ten seconds from a random offset. When pods are pending that no incoming node covers, it adds enough four vCPU on demand nodes to hold them, up to the node group maximum. It will not scale down until `scale-down-delay-after-add` has passed since the last scale up, and then it removes nodes that have been empty for `scale-down-unneeded-time`, at most ten at once. Both values come from `gitops/addons/cluster-autoscaler/values.yaml`.

## Assumptions

These are in `bench/sim_params.json` and are the part of the model I cannot verify without a cluster.

| Assumption | Value |
| --- | --- |
| Node ready time, Karpenter | lognormal, median 40 s, sigma 0.25 |
| Node ready time, Cluster Autoscaler | lognormal, median 75 s, sigma 0.25 |
| Pod start after its node is ready | lognormal, median 8 s, sigma 0.3 |
| On demand price | 0.048 USD per vCPU hour |
| Spot price | 35 percent of on demand |
| Karpenter spot share | 70 percent |

The node ready times carry the most weight. Karpenter launches instances directly, while a managed node group goes through an Auto Scaling group, which is why I assumed it is slower. That assumption is the main reason the simulated time to ready differs between the two, so the gap in time to ready is a property of that assumption until a measured run confirms it.

## What it leaves out

It does not model instance capacity shortages, spot interruptions, image pull time that varies with image size, multi pod nodes being evicted by consolidation, or pods that have anti affinity or topology constraints. It also assumes the workload is a single deployment with uniform pods, which makes bin packing easier than a real mixed cluster.

## Reading the results

With 30 seeds per mode and the default parameters, the simulated time for all 60 pods to become ready averaged 62.5 s with Karpenter and 140.4 s with Cluster Autoscaler. The mean compute cost over the run was 0.372 USD per hour with Karpenter and 1.643 USD per hour with Cluster Autoscaler.

Most of the cost gap should not be credited to Karpenter itself. Running the model again with the spot share set to zero (`python3 bench/simulate.py --spot-share 0`) gives 0.713 USD per hour for Karpenter. The remaining gap with Cluster Autoscaler comes from the shorter time to scale down and from fitting nodes to the pending pods instead of using one fixed size. Both depend on the settings above, so the figures show how the design behaves when the assumptions hold, and they do not predict a bill.

## Reproducing

```
make simulate
```

The tests in `bench/tests/test_simulate.py` check that a seed always gives the same result, that every pod becomes ready in both modes, that the cluster returns to its system nodes, and that the node group maximum is respected.
