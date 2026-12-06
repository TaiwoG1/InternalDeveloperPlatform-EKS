#!/usr/bin/env python3
"""Render the evaluation figures from the CSV files in bench/results.

A figure is drawn only when its input file exists, so the script can be run after each
benchmark. Output goes to docs/figures as PNG and SVG.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import stats

ROOT = Path(__file__).resolve().parents[1]

PALETTE = {
    "baseline": "#6b7280",
    "platform": "#1d6fb8",
    "karpenter": "#1d6fb8",
    "cluster-autoscaler": "#c2610c",
}
LABELS = {
    "baseline": "Raw manifests",
    "platform": "Platform values file",
    "karpenter": "Karpenter",
    "cluster-autoscaler": "Cluster Autoscaler",
}


def style() -> None:
    plt.rcParams.update(
        {
            "figure.figsize": (7.2, 4.2),
            "figure.dpi": 120,
            "savefig.dpi": 200,
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "legend.frameon": False,
        }
    )


TAG = ""


def save(fig, out: Path, name: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    if TAG:
        fig.text(
            0.995,
            0.005,
            TAG,
            ha="right",
            va="bottom",
            fontsize=8,
            color="#6b7280",
            style="italic",
        )
    fig.savefig(out / f"{name}.png")
    fig.savefig(out / f"{name}.svg")
    plt.close(fig)
    print(f"wrote {name}")


def fig_config_surface(results: Path, out: Path) -> None:
    src = results / "config_surface.csv"
    if not src.exists():
        print("skip config_surface")
        return
    df = pd.read_csv(src)
    base = df[df.approach == "baseline"].sort_values("lines", ascending=True)
    plat = int(df[df.approach == "platform"].lines.sum())
    total = int(base.lines.sum())

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(8.4, 4.0), gridspec_kw={"width_ratios": [1, 1.6]}
    )
    ax1.bar(
        ["Raw manifests", "Values file"],
        [total, plat],
        color=[PALETTE["baseline"], PALETTE["platform"]],
    )
    for i, v in enumerate([total, plat]):
        ax1.text(
            i, v + total * 0.01, str(v), ha="center", va="bottom", fontweight="bold"
        )
    ax1.set_ylabel("Configuration lines")
    ax1.set_title("Lines a team writes")
    ax1.set_ylim(0, total * 1.12)

    ax2.barh(base.file, base.lines, color=PALETTE["baseline"])
    ax2.set_xlabel("Lines")
    ax2.set_title("Where the raw manifest lines go")
    ax2.grid(axis="y", visible=False)
    save(fig, out, "config_surface")


def fig_deploy_time(results: Path, out: Path) -> None:
    src = results / "deploy_time.csv"
    if not src.exists():
        print("skip deploy_time")
        return
    df = pd.read_csv(src)
    fig, ax = plt.subplots()
    order = [p for p in ("baseline", "platform") if p in set(df.path)]
    for i, path in enumerate(order):
        vals = df[df.path == path].seconds.tolist()
        low, high = stats.bootstrap_ci(vals)
        jitter = [i + (j - len(vals) / 2) * 0.02 for j in range(len(vals))]
        ax.scatter(jitter, vals, color=PALETTE[path], alpha=0.55, s=22, zorder=3)
        m = stats.mean(vals)
        ax.errorbar(
            [i],
            [m],
            yerr=[[m - low], [high - m]],
            fmt="D",
            color="black",
            capsize=6,
            zorder=4,
        )
        ax.text(i + 0.12, m, f"{m:.0f}s", va="center")
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([LABELS[p] for p in order])
    ax.set_xlim(-0.5, len(order) - 0.5)
    ax.set_ylabel("Seconds until all replicas are available")
    ax.set_title(
        "Time to a running service (each dot is a trial, diamond is the mean with 95% CI)"
    )
    ax.title.set_fontsize(9.5)
    ax.set_ylim(bottom=0)
    save(fig, out, "deploy_time")


def fig_scale(results: Path, out: Path) -> None:
    src = results / "scale_timeline.csv"
    if not src.exists():
        print("skip scale_timeline")
        return
    df = pd.read_csv(src)
    up = df[df.phase == "up"].copy()
    up["tbin"] = (up.t // 5 * 5).astype(int)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 6.0), sharex=True)
    for mode, g in up.groupby("mode"):
        agg = g.groupby("tbin")[["nodes_ready", "pods_ready"]].median().reset_index()
        ax1.plot(
            agg.tbin, agg.nodes_ready, color=PALETTE[mode], label=LABELS[mode], lw=2
        )
        ax2.plot(
            agg.tbin, agg.pods_ready, color=PALETTE[mode], label=LABELS[mode], lw=2
        )
    ax1.set_ylabel("Ready nodes")
    ax1.set_title("Node count during a burst")
    ax1.legend()
    ax2.set_ylabel("Ready pods")
    ax2.set_xlabel("Seconds since the burst")
    ax2.set_title("Pods serving during a burst")
    save(fig, out, "scale_up")

    down = df[df.phase == "down"]
    if not down.empty:
        down = down.copy()
        down["tbin"] = (down.t // 5 * 5).astype(int)
        t0 = down.groupby("mode").tbin.transform("min")
        down["since"] = down.tbin - t0
        fig, ax = plt.subplots()
        for mode, g in down.groupby("mode"):
            agg = g.groupby("since").nodes_ready.median().reset_index()
            ax.plot(
                agg.since,
                agg.nodes_ready,
                color=PALETTE[mode],
                label=LABELS[mode],
                lw=2,
            )
        ax.set_xlabel("Seconds since the workload was removed")
        ax.set_ylabel("Ready nodes")
        ax.set_title("Scale down behaviour")
        ax.legend()
        save(fig, out, "scale_down")


def fig_pod_latency(results: Path, out: Path) -> None:
    src = results / "scale_events.csv"
    if not src.exists():
        print("skip pod latency")
        return
    df = pd.read_csv(src)
    lat = df[df.metric == "pod_ready_seconds"].copy()
    if lat.empty:
        return
    lat["value"] = lat.value.astype(float)
    fig, ax = plt.subplots()
    for mode, g in lat.groupby("mode"):
        v = g.value.sort_values().to_numpy()
        y = (pd.Series(range(1, len(v) + 1)) / len(v)).to_numpy()
        ax.step(v, y, where="post", color=PALETTE[mode], label=LABELS[mode], lw=2)
        p95 = stats.percentile(v.tolist(), 95)
        ax.axvline(p95, color=PALETTE[mode], ls=":", lw=1)
    ax.set_xlabel("Seconds from pod creation to Ready")
    ax.set_ylabel("Share of pods")
    ax.set_title("Pod startup time (dotted lines mark p95)")
    ax.legend(loc="lower right")
    save(fig, out, "pod_ready_cdf")


def fig_cost(results: Path, out: Path) -> None:
    src = results / "cost_samples.csv"
    if not src.exists():
        print("skip cost")
        return
    df = pd.read_csv(src)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 4.0))
    for mode, g in df.groupby("mode"):
        g = (
            g.groupby("timestamp", as_index=False)
            .hourly_usd.mean()
            .sort_values("timestamp")
        )
        minutes = (g.timestamp - g.timestamp.min()) / 60
        ax1.plot(minutes, g.hourly_usd, color=PALETTE[mode], label=LABELS[mode], lw=2)
    ax1.set_xlabel("Minutes into the run")
    ax1.set_ylabel("Compute cost, USD per hour")
    ax1.set_title("Hourly compute cost over time")
    ax1.legend()

    modes = sorted(df["mode"].unique())
    means = [df[df["mode"] == m].hourly_usd.mean() for m in modes]
    ax2.bar([LABELS[m] for m in modes], means, color=[PALETTE[m] for m in modes])
    for i, v in enumerate(means):
        ax2.text(i, v, f"{v:.2f}", ha="center", va="bottom", fontweight="bold")
    ax2.set_ylabel("Mean USD per hour")
    ax2.set_title("Average over the run")
    save(fig, out, "cost")


def fig_slo(results: Path, out: Path) -> None:
    src = results / "slo.csv"
    if not src.exists():
        print("skip slo")
        return
    df = pd.read_csv(src)
    df = df.dropna(subset=["availability"])
    if df.empty:
        return
    latest = df.sort_values("timestamp").groupby(["service", "window"]).tail(1)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 4.0))
    wins = list(dict.fromkeys(latest.window))
    for svc, g in latest.groupby("service"):
        g = g.set_index("window").loc[wins]
        ax1.plot(
            wins,
            g.availability * 100,
            marker="o",
            lw=2,
            label=svc,
            color=PALETTE["platform"],
        )
        ax2.plot(
            wins,
            g.p95_seconds * 1000,
            marker="o",
            lw=2,
            label=svc,
            color=PALETTE["platform"],
        )
    ax1.axhline(99.5, color="#b91c1c", ls="--", lw=1)
    ax1.text(0, 99.5, " target 99.5%", va="bottom", color="#b91c1c")
    ax1.set_ylabel("Availability, percent")
    ax1.set_xlabel("Window")
    ax1.set_title("Request availability")
    ax2.axhline(250, color="#b91c1c", ls="--", lw=1)
    ax2.text(0, 250, " threshold 250 ms", va="bottom", color="#b91c1c")
    ax2.set_ylabel("p95 latency, ms")
    ax2.set_xlabel("Window")
    ax2.set_title("Request latency")
    save(fig, out, "slo")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=ROOT / "bench/results")
    ap.add_argument("--out", type=Path, default=ROOT / "docs/figures")
    ap.add_argument(
        "--tag", default="", help="Small note printed in the corner of every figure"
    )
    args = ap.parse_args()
    global TAG
    TAG = args.tag
    style()
    for fn in (
        fig_config_surface,
        fig_deploy_time,
        fig_scale,
        fig_pod_latency,
        fig_cost,
        fig_slo,
    ):
        fn(args.results, args.out)


if __name__ == "__main__":
    main()
