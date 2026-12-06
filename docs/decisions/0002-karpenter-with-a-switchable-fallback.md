# 2. Karpenter with a switchable fallback

## Status
Accepted

## Context
Karpenter is the main autoscaler, but the claim that it improves on the Cluster Autoscaler is only worth making if it is measured.

## Decision
The cluster module takes a `scaling_mode` variable. In `karpenter` mode only a small system node group is created. In `cluster-autoscaler` mode a managed node group and the Cluster Autoscaler addon are created instead. Both are selected by a cluster label so the ApplicationSets install the right one.

## Consequences
The same workload can be run under both modes and compared with the scripts in `bench`. The module carries some extra code for the mode that is not the default.
