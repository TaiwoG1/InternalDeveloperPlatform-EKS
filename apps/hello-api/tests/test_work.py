import time

from app.work import (
    MAX_BURN_MS,
    burn_cpu,
    clamp,
    parse_burn_ms,
    parse_fail_rate,
    should_fail,
)


def test_clamp_limits_both_ends():
    assert clamp(5, 0, 3) == 3
    assert clamp(-1, 0, 3) == 0
    assert clamp(2, 0, 3) == 2


def test_parse_burn_ms_handles_bad_input():
    assert parse_burn_ms("abc") == 50
    assert parse_burn_ms(None) == 50
    assert parse_burn_ms("-10") == 0
    assert parse_burn_ms("999999") == MAX_BURN_MS
    assert parse_burn_ms("120") == 120


def test_parse_fail_rate_is_a_probability():
    assert parse_fail_rate("0.25") == 0.25
    assert parse_fail_rate("7") == 1.0
    assert parse_fail_rate("-1") == 0.0
    assert parse_fail_rate("nope") == 0.0


def test_should_fail_boundaries():
    assert should_fail(1.0, 0.999) is True
    assert should_fail(0.0, 0.0) is False
    assert should_fail(0.5, 0.49) is True
    assert should_fail(0.5, 0.5) is False


def test_burn_cpu_runs_for_about_the_requested_time():
    started = time.perf_counter()
    loops = burn_cpu(40)
    elapsed = time.perf_counter() - started
    assert loops > 0
    assert 0.035 <= elapsed < 0.5
