# Results

Built from the files in `bench/results` by `bench/make_report.py`. Method and caveats are in [evaluation.md](evaluation.md).

## Configuration surface

Blank lines and comments are not counted. The raw manifests are the ones in `bench/baseline/hello-api`, rendered to the same behaviour as the chart.

| Approach | Files | Lines |
| --- | --- | --- |
| Raw manifests | 8 | 233 |
| Platform values file | 1 | 15 |

The values file is 93.6 percent shorter than the manifests it replaces.

![Configuration surface](figures/config_surface.png)

## Time to a running service

No data collected yet. The file is produced by `make bench-deploy`.

## Autoscaling

No data collected yet. The files are produced by `make bench-scale`, run once per scaling mode.

## Compute cost

No data collected yet. The file is produced by `make bench-cost` while a workload is running.

## Service level objectives

No data collected yet. The file is produced by `make bench-slo`.
