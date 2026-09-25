"""Wilson score interval + paired-comparison win-rate — the statistical core of the promotion gate.

Substrate-agnostic (ported from the text ``aprntc`` repo's ``promote/stats.py``, ADR 0002): the
same math decides "is the challenger better than the champion, with enough evidence?" whether the
episodes are text answers or robot rollouts.

Why Wilson (not the normal approximation `p ± z·√(p(1-p)/n)`): the Wilson score interval stays
inside [0, 1], behaves well for small n and for p near 0/1, and never produces the impossible bounds
the naive interval gives — exactly the regime a promotion decision lives in (tens of eval seeds,
win-rates pushed toward the extremes). The gate promotes only when the interval's *lower* bound
clears 0.5: we require positive evidence the child wins the majority of comparisons, not just a
point estimate above 50%.

Stdlib only (invariant: dependency-light core).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# 95% two-sided normal quantile. Kept as a default so callers rarely pass z explicitly.
Z_95 = 1.959963984540054


def wilson_interval(successes: float, n: int, z: float = Z_95) -> tuple[float, float]:
    """Return the (low, high) Wilson score confidence interval for a binomial proportion.

    ``successes`` may be fractional (a tie counts as half a success in a win-rate), which the
    score interval handles fine since it depends only on the point estimate p̂ and n.

    Degenerate ``n == 0`` returns the maximally-uninformative ``(0.0, 1.0)`` rather than dividing
    by zero — an empty comparison set is "we know nothing", and its lower bound (0.0) can never
    clear a promotion threshold, which is the safe default.
    """
    if n <= 0:
        return (0.0, 1.0)
    if successes < 0 or successes > n:
        raise ValueError(f"successes ({successes}) must be in [0, n] with n={n}")

    p = successes / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2 * n)) / denom
    margin = (z / denom) * math.sqrt(p * (1.0 - p) / n + z2 / (4 * n * n))
    low = center - margin
    high = center + margin
    # Numerical guard: keep the interval inside [0, 1].
    return (max(0.0, low), min(1.0, high))


@dataclass(frozen=True)
class WinRateResult:
    """Outcome of a paired child-vs-parent comparison over an eval suite.

    ``win_rate`` counts a tie as half a win (standard for paired-comparison / A-B win-rate), so a
    suite of all ties yields exactly 0.5. ``ci_low``/``ci_high`` is the Wilson interval on that
    same fractional-success proportion.
    """

    wins: int
    losses: int
    ties: int
    n: int
    win_rate: float
    ci_low: float
    ci_high: float

    def passes(self, threshold: float = 0.5) -> bool:
        """True iff the challenger clears the gate: Wilson lower bound strictly above ``threshold``.

        Strict ``>`` so an all-tie / no-evidence suite (ci_low == 0.5 at best, usually lower) never
        promotes. This is the M0/M1 acceptance rule: CI-low > 50%.
        """
        return self.ci_low > threshold


def win_rate_ci(
    wins: int, losses: int, ties: int = 0, z: float = Z_95
) -> WinRateResult:
    """Compute the win-rate and its Wilson CI from paired win/loss/tie counts.

    A "win" is an eval scenario where the child's outcome beat the parent's; a "tie" is an
    equal outcome (both succeeded or both failed identically). Ties count as half a win.
    """
    if wins < 0 or losses < 0 or ties < 0:
        raise ValueError("counts must be non-negative")

    n = wins + losses + ties
    if n == 0:
        return WinRateResult(0, 0, 0, 0, 0.0, 0.0, 1.0)

    successes = wins + 0.5 * ties
    win_rate = successes / n
    ci_low, ci_high = wilson_interval(successes, n, z)
    return WinRateResult(
        wins=wins,
        losses=losses,
        ties=ties,
        n=n,
        win_rate=win_rate,
        ci_low=ci_low,
        ci_high=ci_high,
    )
