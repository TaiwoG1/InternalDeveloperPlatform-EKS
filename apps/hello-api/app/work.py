"""Helpers for the synthetic load endpoints.

These are kept free of web framework imports so they can be unit tested on their
own and reused by the benchmark tooling.
"""

import hashlib
import time

MAX_BURN_MS = 5000
MAX_FAIL_RATE = 1.0


def clamp(value, low, high):
    return max(low, min(high, value))


def parse_burn_ms(raw, default=50):
    """Turn a query string value into a bounded number of milliseconds."""
    try:
        parsed = int(raw)
    except (TypeError, ValueError):
        return default
    return clamp(parsed, 0, MAX_BURN_MS)


def parse_fail_rate(raw, default=0.0):
    """Turn a query string value into a probability between 0 and 1."""
    try:
        parsed = float(raw)
    except (TypeError, ValueError):
        return default
    return clamp(parsed, 0.0, MAX_FAIL_RATE)


def burn_cpu(milliseconds):
    """Spin on a hash loop for roughly the requested time and return the loop count."""
    deadline = time.perf_counter() + milliseconds / 1000.0
    digest = b"launchpad"
    loops = 0
    while time.perf_counter() < deadline:
        digest = hashlib.sha256(digest).digest()
        loops += 1
    return loops


def should_fail(rate, draw):
    """Decide whether a request fails given a rate and a draw in the range 0 to 1."""
    return draw < rate
