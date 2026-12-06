"""Small statistics helpers shared by the benchmark scripts.

Everything here is pure Python so it can be unit tested without a cluster.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Iterable, Sequence


def percentile(values: Iterable[float], q: float) -> float:
    """Linear interpolation percentile, q in [0, 100]."""
    data = sorted(values)
    if not data:
        raise ValueError("percentile of empty sequence")
    if not 0 <= q <= 100:
        raise ValueError("q must be between 0 and 100")
    if len(data) == 1:
        return float(data[0])
    rank = (len(data) - 1) * q / 100.0
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return float(data[low])
    return data[low] + (data[high] - data[low]) * (rank - low)


def mean(values: Sequence[float]) -> float:
    if not values:
        raise ValueError("mean of empty sequence")
    return sum(values) / len(values)


def stdev(values: Sequence[float]) -> float:
    """Sample standard deviation."""
    if len(values) < 2:
        return 0.0
    m = mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


def bootstrap_ci(
    values: Sequence[float],
    stat: Callable[[Sequence[float]], float] = mean,
    confidence: float = 0.95,
    resamples: int = 5000,
    seed: int = 7,
) -> tuple[float, float]:
    """Percentile bootstrap confidence interval for a statistic."""
    if not values:
        raise ValueError("bootstrap of empty sequence")
    rng = random.Random(seed)
    n = len(values)
    estimates = [
        stat([values[rng.randrange(n)] for _ in range(n)]) for _ in range(resamples)
    ]
    alpha = (1.0 - confidence) / 2.0
    return percentile(estimates, alpha * 100), percentile(
        estimates, (1.0 - alpha) * 100
    )


def summarize(values: Sequence[float]) -> dict[str, float]:
    """Summary used in tables: n, mean, stdev, p50, p95 and a 95 percent CI of the mean."""
    low, high = bootstrap_ci(values)
    return {
        "n": float(len(values)),
        "mean": mean(values),
        "stdev": stdev(values),
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "ci_low": low,
        "ci_high": high,
    }


def relative_change(before: float, after: float) -> float:
    """Fractional change from before to after. Negative means it went down."""
    if before == 0:
        raise ValueError("baseline is zero")
    return (after - before) / before
