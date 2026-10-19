"""L1 unit tests for the Wilson-CI win-rate — the first permanent regression test (M0).

Seeded with the exact synthetic counts docs/M0_SPIKE.md mandates. This is the clean ruler of the
promotion gate; these bounds must never silently move. If a change here is intentional, the math
changed — justify it in the ADR, don't weaken the test.
"""

import math

import pytest

from aprntc_robotics.gate.stats import (
    Z_95,
    WinRateResult,
    wilson_interval,
    win_rate_ci,
)


def test_strong_win_passes_gate():
    """40 wins / 10 losses → win-rate 0.8, CI-low > 0.5 → PASS."""
    r = win_rate_ci(wins=40, losses=10)
    assert r.n == 50
    assert r.win_rate == pytest.approx(0.8)
    assert r.ci_low > 0.5
    assert r.passes() is True


def test_marginal_majority_does_not_pass_gate():
    """26 wins / 24 losses → point estimate just above 0.5 but CI-low < 0.5 → NOT a pass.

    Guards the core promise: a bare majority without enough evidence must not promote.
    """
    r = win_rate_ci(wins=26, losses=24)
    assert r.n == 50
    assert r.win_rate == pytest.approx(0.52)
    assert r.ci_low < 0.5
    assert r.passes() is False


def test_empty_suite_is_handled_without_error():
    """0/0 → no division error, no-evidence interval, never passes."""
    r = win_rate_ci(wins=0, losses=0)
    assert r.n == 0
    assert r.win_rate == 0.0
    assert (r.ci_low, r.ci_high) == (0.0, 1.0)
    assert r.passes() is False
    # And the raw interval helper is equally safe.
    assert wilson_interval(0, 0) == (0.0, 1.0)


def test_ties_count_as_half_a_win():
    all_ties = win_rate_ci(wins=0, losses=0, ties=10)
    assert all_ties.win_rate == pytest.approx(0.5)
    # All ties is no evidence of superiority → must not clear the gate.
    assert all_ties.passes() is False

    mixed = win_rate_ci(wins=30, losses=10, ties=10)
    assert mixed.n == 50
    assert mixed.win_rate == pytest.approx((30 + 5) / 50)  # 0.7


def test_wilson_interval_bounds_and_ordering():
    low, high = wilson_interval(40, 50)
    assert 0.0 <= low < high <= 1.0
    # Interval brackets the point estimate.
    assert low < 0.8 < high


def test_wilson_interval_matches_known_value():
    """Pin the arithmetic: 40/50 at 95% → CI ≈ (0.6696, 0.8871)."""
    low, high = wilson_interval(40, 50, z=Z_95)
    assert low == pytest.approx(0.6696, abs=1e-3)
    assert high == pytest.approx(0.8871, abs=1e-3)


def test_all_wins_interval_stays_within_unit():
    low, high = wilson_interval(50, 50)
    assert high <= 1.0
    assert low > 0.5


def test_invalid_counts_rejected():
    with pytest.raises(ValueError):
        win_rate_ci(wins=-1, losses=5)
    with pytest.raises(ValueError):
        wilson_interval(60, 50)


def test_result_is_immutable():
    r = win_rate_ci(wins=1, losses=1)
    assert isinstance(r, WinRateResult)
    with pytest.raises((AttributeError, TypeError)):
        r.win_rate = 1.0  # frozen dataclass
