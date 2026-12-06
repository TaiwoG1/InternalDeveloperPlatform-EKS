# 4. One chart that renders the ApplicationSets

## Status
Accepted

## Context
Every addon needs an ApplicationSet with the same shape: choose clusters by label, pull a chart and a values file from Git, pass a few cluster facts as parameters. Writing each by hand would repeat the same forty lines more than twenty times.

## Decision
The `platform-appsets` chart holds a list of addons in `values.yaml` and renders one ApplicationSet per entry. A root application deploys that chart.

## Consequences
Adding an addon is a short entry in a list. Argo CD templates use the same brace syntax as Helm, so they are escaped inside the chart, which is awkward to read. The chart is the one place that has to be understood to change how addons are delivered.
