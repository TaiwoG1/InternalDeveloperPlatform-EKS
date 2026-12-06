import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib import stats, timeutil


def test_percentile_endpoints_and_middle():
    data = [1, 2, 3, 4, 5]
    assert stats.percentile(data, 0) == 1
    assert stats.percentile(data, 100) == 5
    assert stats.percentile(data, 50) == 3


def test_percentile_interpolates():
    assert stats.percentile([10, 20], 50) == 15


def test_percentile_rejects_bad_input():
    with pytest.raises(ValueError):
        stats.percentile([], 50)
    with pytest.raises(ValueError):
        stats.percentile([1], 101)


def test_stdev_matches_known_value():
    assert math.isclose(stats.stdev([2, 4, 4, 4, 5, 5, 7, 9]), 2.13809, rel_tol=1e-4)


def test_bootstrap_ci_brackets_mean_and_is_repeatable():
    data = [10, 11, 9, 10, 12, 8, 10, 11, 9, 10]
    low, high = stats.bootstrap_ci(data)
    assert low <= stats.mean(data) <= high
    assert (low, high) == stats.bootstrap_ci(data)


def test_relative_change():
    assert stats.relative_change(100, 60) == pytest.approx(-0.4)
    with pytest.raises(ValueError):
        stats.relative_change(0, 1)


def test_wait_until_returns_and_times_out():
    calls = {"n": 0}

    def probe():
        calls["n"] += 1
        return "done" if calls["n"] == 3 else None

    assert timeutil.wait_until(probe, timeout=10, sleep=lambda s: None) == "done"

    ticks = iter(range(100))
    with pytest.raises(TimeoutError):
        timeutil.wait_until(
            lambda: None, timeout=3, sleep=lambda s: None, clock=lambda: next(ticks)
        )


def test_parse_k8s_time():
    a = timeutil.parse_k8s_time("2026-01-01T00:00:00Z")
    b = timeutil.parse_k8s_time("2026-01-01T00:01:30Z")
    assert timeutil.seconds_between(a, b) == 90
