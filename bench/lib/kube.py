"""Thin wrappers around kubectl and the Prometheus HTTP API."""

from __future__ import annotations

import json
import subprocess
import urllib.parse
import urllib.request
from typing import Any


def kubectl_json(context: str, *args: str) -> Any:
    out = subprocess.run(
        ["kubectl", "--context", context, *args, "-o", "json"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(out)


def kubectl(context: str, *args: str) -> str:
    return subprocess.run(
        ["kubectl", "--context", context, *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def prom_query(base_url: str, query: str, at: float | None = None) -> list[dict]:
    params = {"query": query}
    if at is not None:
        params["time"] = f"{at:.3f}"
    url = f"{base_url}/api/v1/query?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        body = json.load(resp)
    if body.get("status") != "success":
        raise RuntimeError(f"prometheus error: {body}")
    return body["data"]["result"]


def prom_range(
    base_url: str, query: str, start: float, end: float, step: int
) -> list[dict]:
    params = {
        "query": query,
        "start": f"{start:.3f}",
        "end": f"{end:.3f}",
        "step": str(step),
    }
    url = f"{base_url}/api/v1/query_range?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=60) as resp:
        body = json.load(resp)
    if body.get("status") != "success":
        raise RuntimeError(f"prometheus error: {body}")
    return body["data"]["result"]
