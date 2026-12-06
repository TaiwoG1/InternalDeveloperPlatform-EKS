#!/usr/bin/env python3
"""Count how much configuration a team writes to ship the reference service.

Two ways are compared. The baseline is the set of plain Kubernetes manifests in
bench/baseline/hello-api. The platform way is the values file under services/dev.
Blank lines and comment lines are not counted, so the numbers are lines a person
actually has to write and keep correct.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def config_lines(path: Path) -> int:
    count = 0
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line == "---":
            continue
        count += 1
    return count


def collect(baseline: Path, values: Path) -> list[tuple[str, str, int]]:
    rows: list[tuple[str, str, int]] = []
    for f in sorted(baseline.glob("*.yaml")):
        rows.append(("baseline", f.name, config_lines(f)))
    rows.append(("platform", values.name, config_lines(values)))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", type=Path, default=ROOT / "bench/baseline/hello-api")
    ap.add_argument(
        "--values",
        type=Path,
        default=ROOT / "services/dev/platform/hello-api/values.yaml",
    )
    ap.add_argument(
        "--out", type=Path, default=ROOT / "bench/results/config_surface.csv"
    )
    args = ap.parse_args()

    rows = collect(args.baseline, args.values)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["approach", "file", "lines"])
        w.writerows(rows)

    base = sum(n for a, _, n in rows if a == "baseline")
    plat = sum(n for a, _, n in rows if a == "platform")
    files = sum(1 for a, _, _ in rows if a == "baseline")
    print(f"baseline: {files} files, {base} lines")
    print(f"platform: 1 file, {plat} lines")
    print(f"reduction: {100 * (base - plat) / base:.1f} percent")


if __name__ == "__main__":
    main()
