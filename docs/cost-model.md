# Cost model

Compute is the only part of the bill that depends on the scaling mode, so that is the part I model.

## What is counted

For every node in a cluster at the time of a sample:

```
hourly cost = sum over nodes of price(instance type, capacity type, zone)
```

On demand price comes from the AWS Pricing API for Linux, shared tenancy. Spot price is the latest entry in the spot price history for that instance type and zone. Both are fetched when the script runs and cached for the session.

## What is not counted

The EKS control plane fee, NAT gateways, load balancers, EBS volumes, RDS instances created by Crossplane, data transfer and CloudWatch. They exist in both scaling modes at similar levels and would hide the difference being measured.

## Where the two modes differ

Karpenter picks instance sizes to fit pending pods, can use spot, and removes nodes it can consolidate. Cluster Autoscaler grows a fixed node group of one instance type and removes a node only when it is underused for a period. The expected difference is mostly in how well the nodes are packed and how much of the fleet is spot, but the measurement decides, not the expectation.

## Controlling for noise

Run both modes with the same workload shape and, where possible, within the same few hours. Record the spot share with each sample, since a difference that comes from spot share alone is a pricing effect and not a scheduling one.
