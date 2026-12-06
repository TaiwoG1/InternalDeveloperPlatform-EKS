"""Time parsing and polling helpers."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TypeVar

T = TypeVar("T")


def parse_k8s_time(value: str) -> datetime:
    """Parse the RFC 3339 timestamps Kubernetes returns."""
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def seconds_between(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds()


def wait_until(
    probe: Callable[[], T | None],
    timeout: float,
    interval: float = 2.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> T:
    """Call probe until it returns a value that is not None, or raise TimeoutError."""
    deadline = clock() + timeout
    while True:
        result = probe()
        if result is not None:
            return result
        if clock() >= deadline:
            raise TimeoutError(f"condition not met within {timeout:.0f}s")
        sleep(interval)
