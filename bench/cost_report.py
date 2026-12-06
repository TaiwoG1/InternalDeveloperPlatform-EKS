#!/usr/bin/env python3
"""Sample the hourly compute cost of a cluster from live node data.

Node instance type, capacity type and zone come from the Kubernetes API. On demand
prices come from the AWS Pricing API and spot prices from the EC2 spot price history,
both queried at run time and cached in bench/results/.price_cache.json, so no price is
written into this repository by hand.

Run it on an interval while a workload runs. Each invocation appends one row.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import kube

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "bench/results/.price_cache.json"
REGION_NAMES = {
    "us-east-1": "US East (N. Virginia)",
    "us-east-2": "US East (Ohio)",
    "us-west-2": "US West (Oregon)",
}


def load_cache() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    return {}


def save_cache(cache: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, indent=2, sort_keys=True))


def on_demand_price(pricing, region: str, instance_type: str) -> float:
    filters = [
        ("TERM_MATCH", "instanceType", instance_type),
        ("TERM_MATCH", "location", REGION_NAMES[region]),
        ("TERM_MATCH", "operatingSystem", "Linux"),
        ("TERM_MATCH", "tenancy", "Shared"),
        ("TERM_MATCH", "preInstalledSw", "NA"),
        ("TERM_MATCH", "capacitystatus", "Used"),
    ]
    resp = pricing.get_products(
        ServiceCode="AmazonEC2",
        Filters=[{"Type": t, "Field": f, "Value": v} for t, f, v in filters],
        MaxResults=1,
    )
    if not resp["PriceList"]:
        raise RuntimeError(f"no on demand price for {instance_type} in {region}")
    product = json.loads(resp["PriceList"][0])
    term = next(iter(product["terms"]["OnDemand"].values()))
    dim = next(iter(term["priceDimensions"].values()))
    return float(dim["pricePerUnit"]["USD"])


def spot_price(ec2, instance_type: str, zone: str) -> float:
    resp = ec2.describe_spot_price_history(
        InstanceTypes=[instance_type],
        ProductDescriptions=["Linux/UNIX"],
        AvailabilityZone=zone,
        MaxResults=1,
    )
    if not resp["SpotPriceHistory"]:
        raise RuntimeError(f"no spot price for {instance_type} in {zone}")
    return float(resp["SpotPriceHistory"][0]["SpotPrice"])


def main() -> None:
    import boto3

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--context", default="lp-dev")
    ap.add_argument("--region", default="us-east-2")
    ap.add_argument(
        "--mode", required=True, help="Label such as karpenter or cluster-autoscaler"
    )
    ap.add_argument("--out", type=Path, default=ROOT / "bench/results/cost_samples.csv")
    args = ap.parse_args()

    pricing = boto3.client("pricing", region_name="us-east-1")
    ec2 = boto3.client("ec2", region_name=args.region)
    cache = load_cache()

    nodes = kube.kubectl_json(args.context, "get", "nodes")["items"]
    total = 0.0
    spot_nodes = 0
    vcpus = 0
    for n in nodes:
        labels = n["metadata"]["labels"]
        itype = labels["node.kubernetes.io/instance-type"]
        zone = labels["topology.kubernetes.io/zone"]
        capacity = labels.get("karpenter.sh/capacity-type", "on-demand")
        vcpus += int(float(n["status"]["capacity"]["cpu"]))
        if capacity == "spot":
            key = f"spot/{itype}/{zone}"
            if key not in cache or time.time() - cache[key]["at"] > 900:
                cache[key] = {"price": spot_price(ec2, itype, zone), "at": time.time()}
            spot_nodes += 1
        else:
            key = f"od/{args.region}/{itype}"
            if key not in cache:
                cache[key] = {
                    "price": on_demand_price(pricing, args.region, itype),
                    "at": time.time(),
                }
        total += cache[key]["price"]
    save_cache(cache)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    new = not args.out.exists()
    with args.out.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(
                ["timestamp", "mode", "nodes", "spot_nodes", "vcpus", "hourly_usd"]
            )
        w.writerow(
            [int(time.time()), args.mode, len(nodes), spot_nodes, vcpus, f"{total:.4f}"]
        )
    print(f"{args.mode}: {len(nodes)} nodes, {vcpus} vCPU, {total:.4f} USD per hour")


if __name__ == "__main__":
    main()
