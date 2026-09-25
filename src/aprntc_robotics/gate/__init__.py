"""gate/ — promotion gate primitives.

M0 ships only the substrate-agnostic statistics (`stats.py`): the Wilson score interval
and the paired-comparison win-rate with a confidence bound. The staged safety funnel and
the all-gates-must-hold ``GateReport`` land in M1 (see docs/DESIGN.md, ADR 0006).
"""

from aprntc_robotics.gate.stats import WinRateResult, wilson_interval, win_rate_ci

__all__ = ["WinRateResult", "wilson_interval", "win_rate_ci"]
