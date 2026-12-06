SHELL := /bin/bash
ENV ?= dev
REGION ?= us-east-2
STATE_BUCKET ?= $(shell cd terraform/stacks/00-state && terraform output -raw state_bucket 2>/dev/null)

.PHONY: help fmt lint test state hub workload destroy-workload destroy-hub dashboards config-surface simulate figures report bench-deploy bench-scale bench-cost bench-slo

help:
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "%-18s %s\n", $$1, $$2}'

fmt: ## Format Terraform and Python sources
	terraform fmt -recursive terraform
	ruff format apps bench observability

lint: ## Static checks for Terraform, YAML and Python
	terraform fmt -check -recursive terraform
	yamllint -c .yamllint.yaml .
	ruff check apps bench observability
	helm lint charts/webservice
	for c in gitops/charts/*; do helm lint $$c || exit 1; done

test: ## Unit tests for the benchmark library and the sample service logic
	python3 -m pytest bench/tests apps/hello-api/tests -q

state: ## Create the state bucket, registries and the CI role
	cd terraform/stacks/00-state && terraform init && terraform apply

hub: ## Create the hub cluster and bootstrap Argo CD
	cd terraform/stacks/10-hub && terraform init -backend-config=backend.hcl && terraform apply

workload: ## Create a workload cluster, for example make workload ENV=dev
	cd terraform/stacks/20-workload && terraform init -backend-config=backend.hcl -reconfigure && terraform workspace select -or-create $(ENV) && terraform apply -var-file=envs/$(ENV).tfvars

destroy-workload: ## Tear down a workload cluster
	cd terraform/stacks/20-workload && terraform workspace select $(ENV) && terraform destroy -var-file=envs/$(ENV).tfvars

destroy-hub: ## Tear down the hub cluster
	cd terraform/stacks/10-hub && terraform destroy

dashboards: ## Regenerate the Grafana dashboard JSON files
	python3 observability/dashboards/build.py

bench-deploy: ## Measure time from merge to serving traffic
	python3 bench/deploy_time.py --trials 10 --out bench/results/deploy_time.csv

MODE ?= karpenter
RUN ?= 1

bench-scale: ## Burst scale test, set MODE=karpenter or MODE=cluster-autoscaler and RUN=n
	python3 bench/scale_test.py --mode $(MODE) --run $(RUN) --out bench/results/scale_timeline.csv --events bench/results/scale_events.csv

bench-cost: ## Sample hourly node cost, set MODE to label the run
	python3 bench/cost_report.py --mode $(MODE) --out bench/results/cost_samples.csv

bench-slo: ## Pull SLO figures from Prometheus
	python3 bench/slo_report.py --out bench/results/slo.csv

config-surface: ## Count configuration lines, raw manifests against the values file
	python3 bench/config_surface.py

simulate: ## Run the autoscaling model and write simulated figures and report
	python3 bench/simulate.py
	python3 bench/plot_figures.py --results bench/results/sim --out docs/figures/sim --tag "Simulated data, see docs/simulation.md"
	python3 bench/make_report.py --results bench/results/sim --out docs/results_simulated.md --figdir figures/sim --title "Simulated results" --sections scale,cost --intro "These results come from the model in bench/simulate.py, not from a running cluster. The assumptions behind them are listed in simulation.md. Measured results are in results.md."

figures: ## Render every figure that has data in bench/results
	python3 bench/config_surface.py
	python3 bench/plot_figures.py

report: figures ## Write docs/results.md from the measured data
	python3 bench/make_report.py
