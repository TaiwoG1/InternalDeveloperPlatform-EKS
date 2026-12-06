#!/usr/bin/env python3
"""Burst scale test for one cluster.

A Deployment of small CPU-requesting pods is created with more replicas than the
current nodes can hold. The script samples node and pod counts every few seconds and
records how long each pod took to become Ready. Run it once per scaling mode
(Karpenter, then Cluster Autoscaler) on the same cluster shape and label the run with
--mode so the figures can compare them.
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import kube, timeutil

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "scale-test"
NAME = "burst"

MANIFEST = """\
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {name}
  namespace: {ns}
spec:
  replicas: {replicas}
  selector:
    matchLabels:
      app: {name}
  template:
    metadata:
      labels:
        app: {name}
    spec:
      terminationGracePeriodSeconds: 0
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: {cpu}
              memory: {memory}
"""


def counts(context: str) -> tuple[int, int, int]:
    nodes = kube.kubectl_json(context, "get", "nodes")["items"]
    ready_nodes = 0
    for n in nodes:
        for c in n["status"].get("conditions", []):
            if c["type"] == "Ready" and c["status"] == "True":
                ready_nodes += 1
    pods = kube.kubectl_json(
        context, "-n", NAMESPACE, "get", "pods", "-l", f"app={NAME}"
    )["items"]
    ready_pods = 0
    pending = 0
    for p in pods:
        if p["status"].get("phase") == "Pending":
            pending += 1
        for c in p["status"].get("conditions", []):
            if c["type"] == "Ready" and c["status"] == "True":
                ready_pods += 1
    return ready_nodes, ready_pods, pending


def pod_latencies(context: str) -> list[float]:
    pods = kube.kubectl_json(
        context, "-n", NAMESPACE, "get", "pods", "-l", f"app={NAME}"
    )["items"]
    out = []
    for p in pods:
        created = timeutil.parse_k8s_time(p["metadata"]["creationTimestamp"])
        for c in p["status"].get("conditions", []):
            if c["type"] == "Ready" and c["status"] == "True":
                ready = timeutil.parse_k8s_time(c["lastTransitionTime"])
                out.append(timeutil.seconds_between(created, ready))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--context", default="lp-dev")
    ap.add_argument(
        "--mode", required=True, choices=["karpenter", "cluster-autoscaler"]
    )
    ap.add_argument("--replicas", type=int, default=60)
    ap.add_argument("--cpu", default="1")
    ap.add_argument("--memory", default="1Gi")
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--timeout", type=float, default=900)
    ap.add_argument(
        "--settle", type=float, default=600, help="Seconds to watch scale down"
    )
    ap.add_argument(
        "--out", type=Path, default=ROOT / "bench/results/scale_timeline.csv"
    )
    ap.add_argument(
        "--events", type=Path, default=ROOT / "bench/results/scale_events.csv"
    )
    ap.add_argument(
        "--run", type=int, default=1, help="Repeat number, kept in the output"
    )
    args = ap.parse_args()

    subprocess.run(
        ["kubectl", "--context", args.context, "create", "namespace", NAMESPACE],
        check=False,
        capture_output=True,
    )
    doc = MANIFEST.format(
        name=NAME,
        ns=NAMESPACE,
        replicas=args.replicas,
        cpu=args.cpu,
        memory=args.memory,
    )

    timeline: list[tuple[int, str, float, int, int, int, str]] = []
    start = time.monotonic()
    subprocess.run(
        ["kubectl", "--context", args.context, "apply", "-f", "-"],
        input=doc,
        text=True,
        check=True,
        capture_output=True,
    )

    def sample(phase: str) -> tuple[int, int, int]:
        nodes, ready, pending = counts(args.context)
        timeline.append(
            (
                args.run,
                args.mode,
                time.monotonic() - start,
                nodes,
                ready,
                pending,
                phase,
            )
        )
        return nodes, ready, pending

    full_at = None
    while time.monotonic() - start < args.timeout:
        _, ready, _ = sample("up")
        if ready >= args.replicas:
            full_at = time.monotonic() - start
            break
        time.sleep(args.interval)

    latencies = pod_latencies(args.context)

    down_start = time.monotonic()
    subprocess.run(
        [
            "kubectl",
            "--context",
            args.context,
            "-n",
            NAMESPACE,
            "delete",
            "deployment",
            NAME,
        ],
        check=True,
        capture_output=True,
    )
    while time.monotonic() - down_start < args.settle:
        sample("down")
        time.sleep(args.interval)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    new = not args.out.exists()
    with args.out.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(
                [
                    "run",
                    "mode",
                    "t",
                    "nodes_ready",
                    "pods_ready",
                    "pods_pending",
                    "phase",
                ]
            )
        w.writerows(timeline)

    new = not args.events.exists()
    with args.events.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["run", "mode", "metric", "value"])
        w.writerow(
            [
                args.run,
                args.mode,
                "all_ready_seconds",
                "" if full_at is None else f"{full_at:.1f}",
            ]
        )
        for v in latencies:
            w.writerow([args.run, args.mode, "pod_ready_seconds", f"{v:.1f}"])

    if full_at is None:
        print(f"{args.mode}: replicas not all ready within {args.timeout:.0f}s")
    else:
        print(f"{args.mode}: {args.replicas} pods ready in {full_at:.1f}s")


if __name__ == "__main__":
    main()
