#!/usr/bin/env bash
# Builds the Backstage image used by the hub. The app is generated with the
# upstream scaffolder, then the plugins the platform needs are added.
set -euo pipefail

IMAGE="${IMAGE:-ghcr.io/taiwog1/launchpad-backstage}"
TAG="${TAG:-latest}"
WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

cd "${WORK}"
npx --yes @backstage/create-app@latest --path app --skip-install
cd app

yarn install
yarn --cwd packages/backend add \
  @backstage/plugin-scaffolder-backend-module-github \
  @backstage/plugin-catalog-backend-module-github \
  @backstage/plugin-kubernetes-backend \
  @roadiehq/backstage-plugin-argo-cd-backend
yarn --cwd packages/app add \
  @backstage/plugin-kubernetes \
  @roadiehq/backstage-plugin-argo-cd

yarn tsc
yarn build:backend
docker build -f packages/backend/Dockerfile -t "${IMAGE}:${TAG}" .
docker push "${IMAGE}:${TAG}"
