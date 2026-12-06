# Runbook

## An application is stuck OutOfSync or Degraded

1. `kubectl --context lp-hub -n argocd get applications` and find the name.
2. `kubectl --context lp-hub -n argocd describe application hello-api` and read the conditions at the bottom.
3. A `no matches for kind` error during the first bootstrap means a CRD has not arrived yet. The retry policy handles it, so wait a few cycles before acting.
4. A `ComparisonError` mentioning a repository means the chart or values path is wrong. Fix it in Git and let Argo CD refresh.

## A workload cluster is not shown in Argo CD

Check the registration secret: `kubectl --context lp-hub -n argocd get secret -l argocd.argoproj.io/secret-type=cluster --show-labels`. It must carry `launchpad.io/managed=true` plus the role and env labels. If the secret exists but the cluster shows an unknown connection, confirm that the `lp-dev-argocd-access` role (or `lp-prod-argocd-access`) has an access entry on the cluster and that the Argo CD pod identity associations exist for the three Argo CD service accounts.

## Pods stay Pending in a Karpenter cluster

1. `kubectl --context lp-dev get nodeclaims` shows whether a node was requested.
2. `kubectl --context lp-dev -n kube-system logs deploy/karpenter` shows why not. Common causes are an exhausted spot pool, a subnet or security group selector that matches nothing, or an instance profile problem.
3. The `PodsPendingTooLong` alert fires after the pods have waited long enough to matter.

## Metrics from a workload cluster are missing in Grafana

The `RemoteWriteFailing` alert covers this. Check that `prometheus.platform.internal` resolves from inside the cluster, that the security group on the hub node group allows 9090 from the workload CIDR, and that the VPC peering routes exist in both directions.

## A deployment is rejected by Kyverno

The message names the policy. The four policies are `require-resource-requests`, `disallow-latest-tag`, `require-non-root` and `require-team-label`. Fix the values file. In dev the policies only report, so check the policy report with `kubectl get policyreport -A`.

## Rolling back a service

Revert the commit that changed its values file. Argo CD applies the previous revision and the Deployment rolls back with the same rolling update settings.

## Rotating the hub secrets

Run `scripts/create-hub-secrets.sh` again with the new values. The script applies the secrets in place. Restart the Backstage deployment and Grafana so they pick up the new values.
