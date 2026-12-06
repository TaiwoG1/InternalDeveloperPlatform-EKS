#!/usr/bin/env python3
"""Report service level objectives from the hub Prometheus.

For each service and window it records request availability (share of non 5xx
responses) and the p95 latency from the request duration histogram. The availability
target matches sloTarget in gitops/charts/platform-rules. The latency target is a
reporting threshold used only here.
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import kube

ROOT = Path(__file__).resolve().parents[1]
AVAILABILITY_TARGET = 0.995
LATENCY_TARGET_SECONDS = 0.25


def scalar(result: list[dict]) -> float | None:
    if not result:
        return None
    value = float(result[0]["value"][1])
    return None if math.isnan(value) else value


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--prometheus", default="http://prometheus.platform.internal:9090")
    ap.add_argument("--service", action="append", default=["hello-api"])
    ap.add_argument("--window", action="append", default=["1h", "6h", "24h"])
    ap.add_argument("--label", default="", help="Free text such as the scenario name")
    ap.add_argument("--out", type=Path, default=ROOT / "bench/results/slo.csv")
    args = ap.parse_args()

    now = time.time()
    rows = []
    for svc in sorted(set(args.service)):
        for win in args.window:
            total = f'sum(increase(http_requests_total{{service="{svc}"}}[{win}]))'
            bad = f'sum(increase(http_requests_total{{service="{svc}",status=~"5.."}}[{win}]))'
            p95 = (
                "histogram_quantile(0.95, sum by (le) "
                f'(rate(http_request_duration_seconds_bucket{{service="{svc}"}}[{win}])))'
            )
            t = scalar(kube.prom_query(args.prometheus, total, now))
            b = scalar(kube.prom_query(args.prometheus, bad, now)) or 0.0
            lat = scalar(kube.prom_query(args.prometheus, p95, now))
            avail = None if not t else 1.0 - b / t
            rows.append(
                (
                    int(now),
                    args.label,
                    svc,
                    win,
                    "" if t is None else f"{t:.0f}",
                    "" if avail is None else f"{avail:.5f}",
                    "" if lat is None else f"{lat:.4f}",
                    "" if avail is None else int(avail >= AVAILABILITY_TARGET),
                    "" if lat is None else int(lat <= LATENCY_TARGET_SECONDS),
                )
            )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    new = not args.out.exists()
    with args.out.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(
                [
                    "timestamp",
                    "label",
                    "service",
                    "window",
                    "requests",
                    "availability",
                    "p95_seconds",
                    "availability_met",
                    "latency_met",
                ]
            )
        w.writerows(rows)
    for r in rows:
        print(f"{r[2]} {r[3]}: requests={r[4]} availability={r[5]} p95={r[6]}s")


if __name__ == "__main__":
    main()
