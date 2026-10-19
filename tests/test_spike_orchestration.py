"""L1 unit tests for the M0 spike's pure orchestration helpers.

The spike script itself is throwaway-ish (docs/M0_SPIKE.md), but two pieces decide whether its
evidence is *valid* and must not silently break:
  * ``paired_win_rate`` — the per-seed pairing + tie logic feeding the real gate.
  * ``_read_per_seed_success`` — parsing ``eval_info.json`` and ordering by seed so the parent and
    child lists align seed-for-seed (a misalignment would fabricate wins/losses).

These run with no LeRobot/GPU/account — pure-Python logic only.
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_SPIKE = Path(__file__).resolve().parent.parent / "scripts" / "spike_child_vs_parent.py"
_spec = importlib.util.spec_from_file_location("spike_child_vs_parent", _SPIKE)
spike = importlib.util.module_from_spec(_spec)
sys.modules["spike_child_vs_parent"] = spike  # needed so @dataclass can resolve annotations (py3.14)
_spec.loader.exec_module(spike)


def test_paired_win_rate_counts_wins_losses_ties():
    parent = [False, True, False, True, False]
    child = [True, True, False, False, True]
    # seed0 child-only win; seed1 both ok (tie); seed2 both fail (tie);
    # seed3 parent-only (loss); seed4 child-only win.
    r = spike.paired_win_rate(parent, child)
    assert (r.wins, r.losses, r.ties) == (2, 1, 2)
    assert r.n == 5


def test_paired_win_rate_rejects_mismatched_suites():
    with pytest.raises(ValueError):
        spike.paired_win_rate([True, False], [True])


def test_verdict_requires_both_higher_rate_and_ci_clear():
    # child clearly better + CI clears 50% → PASS
    wr = spike.win_rate_ci(wins=40, losses=10)
    assert spike._verdict(child_rate=0.8, parent_rate=0.4, wr=wr) == "PASS"
    # higher point rate but CI does not clear → FAIL
    marginal = spike.win_rate_ci(wins=26, losses=24)
    assert spike._verdict(child_rate=0.52, parent_rate=0.5, wr=marginal) == "FAIL"


def test_read_per_seed_success_orders_by_seed(tmp_path):
    # Deliberately out-of-order episodes; success must come back ordered by seed.
    info = {
        "overall": {"pc_success": 66.6, "n_episodes": 3},
        "per_episode": [
            {"episode_ix": 2, "success": True, "seed": 202},
            {"episode_ix": 0, "success": False, "seed": 200},
            {"episode_ix": 1, "success": True, "seed": 201},
        ],
    }
    (tmp_path / "eval_info.json").write_text(json.dumps(info))
    assert spike._read_per_seed_success(tmp_path) == [False, True, True]  # seeds 200,201,202


def test_read_per_seed_success_lerobot_06_schema(tmp_path):
    """LeRobot 0.6.x writes per_task[].metrics.successes — flatten in task order."""
    info = {
        "per_task": [
            {"task_id": 0, "metrics": {"successes": [False, True, False]}},
        ],
        "overall": {"pc_success": 33.3, "n_episodes": 3},
    }
    (tmp_path / "eval_info.json").write_text(json.dumps(info))
    assert spike._read_per_seed_success(tmp_path) == [False, True, False]


def test_read_per_seed_success_missing_file_is_actionable(tmp_path):
    with pytest.raises(RuntimeError, match="eval_info.json"):
        spike._read_per_seed_success(tmp_path)


def _write_eval(dir_: Path, successes: list[bool], start_seed: int = 0) -> None:
    dir_.mkdir(parents=True, exist_ok=True)
    info = {
        "overall": {"pc_success": 100 * sum(successes) / len(successes), "n_episodes": len(successes)},
        "per_episode": [
            {"episode_ix": i, "success": s, "seed": start_seed + i}
            for i, s in enumerate(successes)
        ],
    }
    (dir_ / "eval_info.json").write_text(json.dumps(info))


def test_run_score_from_eval_json_produces_verdict(tmp_path):
    """End-to-end local scoring: two eval_info.json → tested gate → verdict, no GPU."""
    import argparse

    # Child wins clearly: parent 2/5, child 5/5.
    _write_eval(tmp_path / "parent_eval", [True, True, False, False, False])
    _write_eval(tmp_path / "child_eval", [True, True, True, True, True])
    args = argparse.Namespace(
        score_from=str(tmp_path), task="pusht", seed=0, parent_demos=20, child_demos=200
    )
    res = spike.run_score(args)
    assert res.mode == "scored_from_eval_json"
    assert res.valid_as_evidence is True
    assert res.eval_seeds == 5
    assert res.parent_success_rate == 0.4
    assert res.child_success_rate == 1.0
    assert (res.wins, res.losses, res.ties) == (3, 0, 2)  # seeds 2,3,4 flipped; 0,1 tie
    assert res.verdict in ("PASS", "FAIL")  # (n=5 too small to clear CI, but shape is exercised)
