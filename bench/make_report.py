#!/usr/bin/env python3
"""Assemble docs/results.md from the measured CSV files and the rendered figures.

Every number in the report is computed here from bench/results. A section whose data
has not been collected yet says so instead of showing a value.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import stats

ROOT = Path(__file__).resolve().parents[1]

NAMES = {
    "baseline": "Raw manifests",
    "platform": "Platform",
    "karpenter": "Karpenter",
    "cluster-autoscaler": "Cluster Autoscaler",
}


def table(header: list[str], rows: list[list[str]]) -> str:
    out = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


FIGDIR = "figures"


def fig(name: str) -> str:
    return f"{FIGDIR}/{name}.png"


def section_config(res: Path) -> str:
    f = res / "config_surface.csv"
    head = "## Configuration surface\n\n"
    if not f.exists():
        return (
            head
            + "No data collected yet. The file is produced by `make config-surface`.\n"
        )
    df = pd.read_csv(f)
    base = int(df[df.approach == "baseline"].lines.sum())
    files = int((df.approach == "baseline").sum())
    plat = int(df[df.approach == "platform"].lines.sum())
    cut = 100 * (base - plat) / base
    body = table(
        ["Approach", "Files", "Lines"],
        [
            ["Raw manifests", str(files), str(base)],
            ["Platform values file", "1", str(plat)],
        ],
    )
    return (
        head
        + "Blank lines and comments are not counted. The raw manifests are the ones in "
        + "`bench/baseline/hello-api`, rendered to the same behaviour as the chart.\n\n"
        + body
        + f"\n\nThe values file is {cut:.1f} percent shorter than the manifests it replaces.\n\n"
        + "![Configuration surface]("
        + fig("config_surface")
        + ")\n"
    )


def section_deploy(res: Path) -> str:
    f = res / "deploy_time.csv"
    head = "## Time to a running service\n\n"
    if not f.exists():
        return (
            head
            + "No data collected yet. The file is produced by `make bench-deploy`.\n"
        )
    df = pd.read_csv(f)
    rows = []
    means = {}
    for path in ("baseline", "platform"):
        v = df[df.path == path].seconds.tolist()
        if not v:
            continue
        s = stats.summarize(v)
        means[path] = s["mean"]
        rows.append(
            [
                NAMES[path],
                str(int(s["n"])),
                f"{s['mean']:.1f}",
                f"{s['stdev']:.1f}",
                f"{s['p50']:.1f}",
                f"{s['p95']:.1f}",
                f"{s['ci_low']:.1f} to {s['ci_high']:.1f}",
            ]
        )
    text = head + table(
        [
            "Path",
            "Trials",
            "Mean (s)",
            "Stdev (s)",
            "p50 (s)",
            "p95 (s)",
            "95% CI of mean (s)",
        ],
        rows,
    )
    if len(means) == 2:
        diff = means["platform"] - means["baseline"]
        word = "slower" if diff > 0 else "faster"
        text += (
            f"\n\nOn average the platform path was {abs(diff):.1f} seconds {word} than applying "
            "manifests directly. The platform number includes the Git sync delay.\n"
        )
    return text + "\n![Time to deploy](" + fig("deploy_time") + ")\n"


def section_scale(res: Path) -> str:
    f = res / "scale_events.csv"
    head = "## Autoscaling\n\n"
    if not f.exists():
        return (
            head
            + "No data collected yet. The files are produced by `make bench-scale`, run once per scaling mode.\n"
        )
    df = pd.read_csv(f)
    rows = []
    for mode in ("karpenter", "cluster-autoscaler"):
        d = df[df["mode"] == mode]
        if d.empty:
            continue
        full = [float(x) for x in d[d.metric == "all_ready_seconds"].value.dropna()]
        lat = [float(x) for x in d[d.metric == "pod_ready_seconds"].value]
        rows.append(
            [
                NAMES[mode],
                str(len(full)),
                f"{stats.mean(full):.1f}" if full else "n/a",
                f"{stats.percentile(lat, 50):.1f}" if lat else "n/a",
                f"{stats.percentile(lat, 95):.1f}" if lat else "n/a",
            ]
        )
    text = head + table(
        [
            "Mode",
            "Runs",
            "Mean time for all pods Ready (s)",
            "Pod p50 (s)",
            "Pod p95 (s)",
        ],
        rows,
    )
    return (
        text
        + "\n\n![Scale up]("
        + fig("scale_up")
        + ")\n\n![Pod startup]("
        + fig("pod_ready_cdf")
        + ")\n\n"
        + "![Scale down]("
        + fig("scale_down")
        + ")\n"
    )


def section_cost(res: Path) -> str:
    f = res / "cost_samples.csv"
    head = "## Compute cost\n\n"
    if not f.exists():
        return (
            head
            + "No data collected yet. The file is produced by `make bench-cost` while a workload is running.\n"
        )
    df = pd.read_csv(f)
    rows = []
    for mode in ("karpenter", "cluster-autoscaler"):
        d = df[df["mode"] == mode]
        if d.empty:
            continue
        rows.append(
            [
                NAMES[mode],
                str(len(d)),
                f"{d.nodes.mean():.1f}",
                f"{d.vcpus.mean():.1f}",
                f"{d.hourly_usd.mean():.3f}",
                f"{100 * d.spot_nodes.sum() / d.nodes.sum():.0f}%",
            ]
        )
    return (
        head
        + "Prices are the ones recorded with each sample. Real runs read them from the AWS "
        + "Pricing API and the EC2 spot price history, as described in evaluation.md.\n\n"
        + table(
            [
                "Mode",
                "Samples",
                "Mean workload nodes",
                "Mean workload vCPU",
                "Mean USD per hour",
                "Spot share",
            ],
            rows,
        )
        + "\n\n![Cost]("
        + fig("cost")
        + ")\n"
    )


def section_slo(res: Path) -> str:
    f = res / "slo.csv"
    head = "## Service level objectives\n\n"
    if not f.exists():
        return (
            head + "No data collected yet. The file is produced by `make bench-slo`.\n"
        )
    df = pd.read_csv(f).dropna(subset=["availability"])
    rows = []
    for _, r in (
        df.sort_values("timestamp").groupby(["service", "window"]).tail(1).iterrows()
    ):
        rows.append(
            [
                r.service,
                r.window,
                f"{int(r.requests)}",
                f"{100 * r.availability:.3f}%",
                f"{1000 * r.p95_seconds:.0f}",
                "yes" if r.availability_met == 1 else "no",
            ]
        )
    return (
        head
        + table(
            ["Service", "Window", "Requests", "Availability", "p95 (ms)", "Target met"],
            rows,
        )
        + "\n\n![SLO]("
        + fig("slo")
        + ")\n"
    )


def main() -> None:
    global FIGDIR
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=ROOT / "bench/results")
    ap.add_argument("--out", type=Path, default=ROOT / "docs/results.md")
    ap.add_argument(
        "--figdir", default="figures", help="Figure directory relative to the report"
    )
    ap.add_argument("--title", default="Results")
    ap.add_argument("--intro", default="")
    ap.add_argument(
        "--sections",
        default="config,deploy,scale,cost,slo",
        help="Comma separated subset of config, deploy, scale, cost, slo",
    )
    args = ap.parse_args()
    FIGDIR = args.figdir

    builders = {
        "config": section_config,
        "deploy": section_deploy,
        "scale": section_scale,
        "cost": section_cost,
        "slo": section_slo,
    }
    intro = args.intro or (
        "Built from the files in `bench/results` by `bench/make_report.py`. "
        "Method and caveats are in [evaluation.md](evaluation.md)."
    )
    parts = [f"# {args.title}\n\n{intro}\n"]
    for key in args.sections.split(","):
        parts.append(builders[key.strip()](args.results))
    args.out.write_text("\n".join(parts))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
