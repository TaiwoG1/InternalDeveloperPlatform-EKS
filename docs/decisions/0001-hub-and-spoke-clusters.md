# 1. Hub and spoke clusters

## Status
Accepted

## Context
Argo CD, Backstage, Grafana and the central metrics store need to outlive any single workload cluster and should not compete with workloads for resources.

## Decision
One hub cluster runs the platform tools. Each environment gets its own workload cluster. Argo CD on the hub manages every cluster.

## Consequences
A failed workload cluster cannot take the control tools with it, and prod can be recreated without touching the hub. The cost is an extra cluster and the network plumbing between them: VPC peering, a private zone and internal load balancers.
