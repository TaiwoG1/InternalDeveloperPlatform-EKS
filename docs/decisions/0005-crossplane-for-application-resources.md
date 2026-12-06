# 5. Crossplane for resources that applications ask for

## Status
Accepted

## Context
Applications need buckets and databases. Terraform can create them, but it runs outside the cluster and a developer cannot use it from a values file.

## Decision
Crossplane compositions expose `ObjectBucket` and `PostgresInstance` claims. The golden path chart creates a claim when the values file asks for one.

## Consequences
A developer requests infrastructure in the same file and the same workflow as the service. Crossplane adds controllers and provider packages to every workload cluster, and the composition code becomes part of what the platform team maintains.
