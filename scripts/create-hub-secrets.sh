#!/usr/bin/env bash
# Creates the secrets the hub addons read. Values come from the environment
# so nothing sensitive is written to the repository.
#
# Required: GITHUB_TOKEN, ARGOCD_TOKEN, DEV_CLUSTER_URL, DEV_CLUSTER_TOKEN,
#           PROD_CLUSTER_URL, PROD_CLUSTER_TOKEN
# Optional: GRAFANA_ADMIN_PASSWORD, POSTGRES_PASSWORD (generated when unset)
set -euo pipefail

: "${GITHUB_TOKEN:?GITHUB_TOKEN is required}"
: "${ARGOCD_TOKEN:?ARGOCD_TOKEN is required}"
: "${DEV_CLUSTER_URL:?DEV_CLUSTER_URL is required}"
: "${DEV_CLUSTER_TOKEN:?DEV_CLUSTER_TOKEN is required}"
: "${PROD_CLUSTER_URL:?PROD_CLUSTER_URL is required}"
: "${PROD_CLUSTER_TOKEN:?PROD_CLUSTER_TOKEN is required}"

CONTEXT="${HUB_CONTEXT:-lp-hub}"
k() { kubectl --context "${CONTEXT}" "$@"; }

rand() { head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24; }

GRAFANA_ADMIN_PASSWORD="${GRAFANA_ADMIN_PASSWORD:-$(rand)}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-$(rand)}"

for ns in monitoring backstage; do
  k create namespace "${ns}" --dry-run=client -o yaml | k apply -f -
done

k -n monitoring create secret generic grafana-admin \
  --from-literal=admin-user=admin \
  --from-literal=admin-password="${GRAFANA_ADMIN_PASSWORD}" \
  --dry-run=client -o yaml | k apply -f -

k -n backstage create secret generic backstage-postgres \
  --from-literal=postgres-password="${POSTGRES_PASSWORD}" \
  --from-literal=password="${POSTGRES_PASSWORD}" \
  --dry-run=client -o yaml | k apply -f -

k -n backstage create secret generic backstage-secrets \
  --from-literal=github-token="${GITHUB_TOKEN}" \
  --from-literal=argocd-token="${ARGOCD_TOKEN}" \
  --from-literal=dev-cluster-url="${DEV_CLUSTER_URL}" \
  --from-literal=dev-cluster-token="${DEV_CLUSTER_TOKEN}" \
  --from-literal=prod-cluster-url="${PROD_CLUSTER_URL}" \
  --from-literal=prod-cluster-token="${PROD_CLUSTER_TOKEN}" \
  --dry-run=client -o yaml | k apply -f -

echo "Secrets applied to ${CONTEXT}. Grafana admin password: ${GRAFANA_ADMIN_PASSWORD}"
