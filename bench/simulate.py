#!/usr/bin/env python3
"""One second step model of a burst on a Karpenter cluster and a Cluster Autoscaler cluster.

This is a simulation. I use it to study how the two designs behave under the same burst
when a real cluster is not available. Its output goes to bench/results/sim so it is never
mixed with measured data. Autoscaler timings follow each project's defaults and the
settings in this repository. Node and pod startup latencies and prices are assumptions
kept in bench/sim_params.json, and any conclusion drawn from the output is only as
good as those assumptions.

A run is one seed, and the same seed always gives the same result.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Node:
    vcpu: int
    spot: bool
    ready_at: float
    pods: int = 0
    empty_since: float | None = None
    deleting_until: float | None = None


@dataclass
class Pod:
    node: Node | None = None
    ready_at: float | None = None


@dataclass
class Result:
    timeline: list[tuple[float, int, int, int, str]] = field(default_factory=list)
    pod_ready: list[float] = field(default_factory=list)
    all_ready: float | None = None
    cost: list[tuple[float, int, int, int, float]] = field(default_factory=list)


def lognormal(rng: random.Random, median: float, sigma: float) -> float:
    return rng.lognormvariate(math.log(median), sigma)


def slots(vcpu: int, overhead: float, pod_cpu: float) -> int:
    return int((vcpu - overhead) // pod_cpu)


def hourly_cost(nodes: list[Node], price: dict) -> float:
    total = 0.0
    for n in nodes:
        rate = price["on_demand_per_vcpu_hour"]
        if n.spot:
            rate *= price["spot_fraction_of_on_demand"]
        total += n.vcpu * rate
    return total


def run(mode: str, seed: int, p: dict) -> Result:
    rng = random.Random(seed)
    w = p["workload"]
    ov = p["node"]["allocatable_overhead_vcpu"]
    cpu = w["pod_cpu"]
    ps = p["pod_start"]
    kc = p["karpenter"]
    cc = p["cluster_autoscaler"]
    res = Result()

    nodes: list[Node] = []
    pods = [Pod() for _ in range(w["replicas"])]
    removed = False
    last_add = -1e9
    next_scan = rng.uniform(0, cc["scan_interval_seconds"])
    next_disrupt = 0.0
    batch_start: float | None = None
    last_change = 0.0
    seen_pending = len(pods)
    cost_next = 0.0

    horizon = w["burst_hold_seconds"] + w["settle_seconds"]
    t = 0.0
    while t <= horizon:
        if t >= w["burst_hold_seconds"] and not removed:
            removed = True
            res.pod_ready = [pd.ready_at for pd in pods if pd.ready_at is not None]
            pods = []
            for n in nodes:
                n.pods = 0

        live = [n for n in nodes if n.ready_at <= t and n.deleting_until is None]
        pending = [pd for pd in pods if pd.node is None]

        if not removed:
            for n in live:
                room = slots(n.vcpu, ov, cpu) - n.pods
                while room > 0 and pending:
                    pd = pending.pop()
                    pd.node = n
                    pd.ready_at = t + lognormal(rng, ps["median_seconds"], ps["sigma"])
                    n.pods += 1
                    room -= 1

            in_flight = sum(
                slots(n.vcpu, ov, cpu) - n.pods for n in nodes if n.ready_at > t
            )
            unplaced = len(pending) - in_flight

            if mode == "karpenter":
                if len(pending) != seen_pending:
                    seen_pending = len(pending)
                    last_change = t
                if pending and batch_start is None:
                    batch_start = t
                if batch_start is not None and unplaced > 0:
                    idle = t - last_change >= kc["batch_idle_seconds"]
                    maxed = t - batch_start >= kc["batch_max_seconds"]
                    if idle or maxed:
                        options = sorted(kc["instance_vcpu_options"])
                        need = unplaced
                        while need > 0:
                            fit = [v for v in options if slots(v, ov, cpu) >= need]
                            size = fit[0] if fit else options[-1]
                            ready = t + lognormal(
                                rng,
                                kc["node_ready_median_seconds"],
                                kc["node_ready_sigma"],
                            )
                            nodes.append(
                                Node(size, rng.random() < kc["spot_share"], ready)
                            )
                            need -= slots(size, ov, cpu)
                        batch_start = None
                if not pending:
                    batch_start = None
            elif t >= next_scan:
                next_scan += cc["scan_interval_seconds"]
                if unplaced > 0:
                    per = slots(cc["instance_vcpu"], ov, cpu)
                    want = min(math.ceil(unplaced / per), cc["max_nodes"] - len(nodes))
                    for _ in range(max(0, want)):
                        ready = t + lognormal(
                            rng, cc["node_ready_median_seconds"], cc["node_ready_sigma"]
                        )
                        nodes.append(Node(cc["instance_vcpu"], False, ready))
                    if want > 0:
                        last_add = t
        else:
            for n in live:
                if n.empty_since is None:
                    n.empty_since = t
            if mode == "karpenter":
                if t >= next_disrupt:
                    next_disrupt = t + 5.0
                    budget = max(
                        1, math.ceil(kc["disruption_budget_fraction"] * len(nodes))
                    )
                    eligible = [
                        n
                        for n in live
                        if t - n.empty_since >= kc["consolidate_after_seconds"]
                    ]
                    for n in eligible[:budget]:
                        n.deleting_until = t + kc["termination_seconds"]
            elif t >= next_scan:
                next_scan += cc["scan_interval_seconds"]
                if t - last_add >= cc["scale_down_delay_after_add_seconds"]:
                    eligible = [
                        n
                        for n in live
                        if t - n.empty_since >= cc["scale_down_unneeded_seconds"]
                    ]
                    for n in eligible[: cc["max_empty_bulk_delete"]]:
                        n.deleting_until = t + cc["termination_seconds"]

        nodes = [n for n in nodes if n.deleting_until is None or n.deleting_until > t]

        ready_pods = sum(
            1 for pd in pods if pd.ready_at is not None and pd.ready_at <= t
        )
        if res.all_ready is None and not removed and ready_pods == len(pods):
            res.all_ready = t
        if int(t) % 5 == 0:
            n_ready = w["system_nodes"] + sum(1 for n in nodes if n.ready_at <= t)
            phase = "up" if not removed else "down"
            res.timeline.append((t, n_ready, ready_pods, len(pending), phase))
        if t >= cost_next:
            cost_next += 30
            up = [n for n in nodes if n.ready_at <= t]
            res.cost.append(
                (
                    t,
                    len(up),
                    sum(1 for n in up if n.spot),
                    sum(n.vcpu for n in up),
                    hourly_cost(up, p["price"]),
                )
            )
        t += 1.0
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--params", type=Path, default=ROOT / "bench/sim_params.json")
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", type=Path, default=ROOT / "bench/results/sim")
    ap.add_argument(
        "--spot-share", type=float, help="Override the Karpenter spot share"
    )
    args = ap.parse_args()

    params = json.loads(args.params.read_text())
    if args.spot_share is not None:
        params["karpenter"]["spot_share"] = args.spot_share
    args.out.mkdir(parents=True, exist_ok=True)
    hold = params["workload"]["burst_hold_seconds"]

    with (
        (args.out / "scale_timeline.csv").open("w", newline="") as tl,
        (args.out / "scale_events.csv").open("w", newline="") as ev,
        (args.out / "cost_samples.csv").open("w", newline="") as co,
    ):
        wt, we, wc = csv.writer(tl), csv.writer(ev), csv.writer(co)
        wt.writerow(
            ["run", "mode", "t", "nodes_ready", "pods_ready", "pods_pending", "phase"]
        )
        we.writerow(["run", "mode", "metric", "value"])
        wc.writerow(["timestamp", "mode", "nodes", "spot_nodes", "vcpus", "hourly_usd"])
        for mode in ("karpenter", "cluster-autoscaler"):
            for i in range(1, args.runs + 1):
                # The same seeds are used for both modes so that run i of each sees
                # comparable random draws.
                r = run(mode, args.seed + i, params)
                for t, nodes, ready, pending, phase in r.timeline:
                    wt.writerow([i, mode, f"{t:.0f}", nodes, ready, pending, phase])
                we.writerow(
                    [
                        i,
                        mode,
                        "all_ready_seconds",
                        "" if r.all_ready is None else f"{r.all_ready:.1f}",
                    ]
                )
                for v in r.pod_ready:
                    we.writerow([i, mode, "pod_ready_seconds", f"{v:.1f}"])
                for t, nodes, spot, vcpus, usd in r.cost:
                    wc.writerow([int(t), mode, nodes, spot, vcpus, f"{usd:.4f}"])
    print(f"wrote {args.runs} runs per mode to {args.out} (hold {hold}s)")


if __name__ == "__main__":
    main()
