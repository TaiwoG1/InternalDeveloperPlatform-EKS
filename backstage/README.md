# Backstage

The hub runs Backstage as the front door of the platform. A developer opens the
New web service template, answers a short form, and gets a repository with CI plus a
pull request against this repository that deploys the service to `lp-dev`.

| Path | Purpose |
| --- | --- |
| `templates/new-service/template.yaml` | Scaffolder template and its steps |
| `templates/new-service/skeleton/` | Code generated into the new service repository |
| `templates/new-service/gitops/` | Values file generated into the pull request |
| `catalog/all.yaml` | Seed entities and the template location |
| `build-image.sh` | Builds and pushes the Backstage image |

Runtime configuration lives in `gitops/charts/hub-config/files/app-config.extra.yaml`
and the credentials are created by `scripts/create-hub-secrets.sh`.
