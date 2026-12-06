#!/usr/bin/env python3
"""Measure how long it takes to get a new service running.

Two paths are timed against the dev cluster, with a fresh service name per trial.

platform  Commit a values file to the gitops repository and push. The clock starts at
          the push and stops when the Deployment reports all replicas available.
baseline  Apply the plain manifests with kubectl. The clock starts at the apply and
          stops at the same condition.

The platform number includes the Git poll or webhook delay, Argo CD sync, image pull,
and scheduling, which is the real path a developer takes.
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import kube, stats

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "bench"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


def available(context: str, name: str) -> bool:
    try:
        d = kube.kubectl_json(context, "-n", NAMESPACE, "get", "deployment", name)
    except subprocess.CalledProcessError:
        return False
    want = d["spec"].get("replicas", 1)
    return d["status"].get("availableReplicas", 0) >= want > 0


def wait_available(context: str, name: str, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if available(context, name):
            return
        time.sleep(1.0)
    raise TimeoutError(f"{name} not available after {timeout:.0f}s")


def wait_gone(context: str, name: str, timeout: float = 300) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        out = kube.kubectl(
            context,
            "-n",
            NAMESPACE,
            "get",
            "deployment",
            name,
            "--ignore-not-found",
            "-o",
            "name",
        )
        if not out.strip():
            return
        time.sleep(2.0)
    raise TimeoutError(f"{name} still present after {timeout:.0f}s")


def platform_trial(
    repo: Path, context: str, trial: int, timeout: float, branch: str
) -> float:
    name = f"bench-p{trial}"
    values_src = (ROOT / "services/dev/platform/hello-api/values.yaml").read_text()
    target = repo / "services" / "dev" / NAMESPACE / name
    target.mkdir(parents=True, exist_ok=True)
    (target / "values.yaml").write_text(values_src)
    git(repo, "add", str(target))
    git(repo, "commit", "-m", f"bench: add {name}")
    start = time.monotonic()
    git(repo, "push", "origin", branch)
    try:
        wait_available(context, name, timeout)
        return time.monotonic() - start
    finally:
        git(repo, "rm", "-r", "-q", str(target))
        git(repo, "commit", "-m", f"bench: remove {name}")
        git(repo, "push", "origin", branch)
        wait_gone(context, name)


def baseline_trial(context: str, trial: int, timeout: float) -> float:
    name = f"bench-b{trial}"
    manifests = []
    for f in sorted((ROOT / "bench/baseline/hello-api").glob("*.yaml")):
        text = f.read_text()
        text = re.sub(r"\bhello-api\b", name, text)
        text = re.sub(r"namespace: platform", f"namespace: {NAMESPACE}", text)
        manifests.append(text)
    doc = "\n---\n".join(manifests)
    start = time.monotonic()
    subprocess.run(
        ["kubectl", "--context", context, "apply", "-f", "-"],
        input=doc,
        text=True,
        check=True,
        capture_output=True,
    )
    try:
        wait_available(context, name, timeout)
        return time.monotonic() - start
    finally:
        subprocess.run(
            [
                "kubectl",
                "--context",
                context,
                "delete",
                "-f",
                "-",
                "--ignore-not-found",
            ],
            input=doc,
            text=True,
            check=False,
            capture_output=True,
        )
        wait_gone(context, name)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--context", default="lp-dev")
    ap.add_argument(
        "--gitops-repo", type=Path, default=ROOT, help="Local clone Argo CD watches"
    )
    ap.add_argument("--branch", default="main")
    ap.add_argument("--trials", type=int, default=10)
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--out", type=Path, default=ROOT / "bench/results/deploy_time.csv")
    args = ap.parse_args()

    subprocess.run(
        ["kubectl", "--context", args.context, "create", "namespace", NAMESPACE],
        check=False,
        capture_output=True,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    rows: list[tuple[int, str, float]] = []
    for i in range(1, args.trials + 1):
        # Alternate the order each trial so a warm image cache does not favour one path.
        order = ["baseline", "platform"] if i % 2 else ["platform", "baseline"]
        for path in order:
            if path == "platform":
                secs = platform_trial(
                    args.gitops_repo, args.context, i, args.timeout, args.branch
                )
            else:
                secs = baseline_trial(args.context, i, args.timeout)
            rows.append((i, path, secs))
            print(f"trial {i:2d} {path:9s} {secs:7.1f}s")

    with args.out.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["trial", "path", "seconds"])
        w.writerows(rows)

    for path in ("baseline", "platform"):
        vals = [s for _, p, s in rows if p == path]
        s = stats.summarize(vals)
        print(f"{path}: mean {s['mean']:.1f}s, p95 {s['p95']:.1f}s, n={int(s['n'])}")


if __name__ == "__main__":
    main()
