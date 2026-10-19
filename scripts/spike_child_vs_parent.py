#!/usr/bin/env python3
"""M0 spike — prove a child distilled from a parent's failures beats the parent in sim.

Read docs/M0_SPIKE.md first. This is the *honest loop, minimal*: a deliberately WEAK parent
(few demos) vs a child trained on the parent's successes + corrective trajectories on its
failures, both evaluated on a HELD-OUT seed suite (the clean ruler, invariant 4), scored with the
real Wilson-CI win-rate from ``aprntc_robotics.gate.stats`` — the one piece of keeper code in M0.

Two modes
---------
* **real** (default): trains BOTH policies + evals BOTH via LeRobot on PushT, all on the GPU of
  the machine it runs on. LeRobot 0.6.2 can only dispatch *training* (not eval) to HF Jobs, so
  the reliable design is to land the whole loop on one GPU. Get that GPU by running this on a
  rented GPU box, OR by wrapping this script in ONE ``hf jobs run huggingface/lerobot-gpu:latest``
  call (see docs/M0_RUNBOOK.md). This is the ONLY mode whose ``results.json`` is M0 evidence.
* **--dry-run**: NO LeRobot, NO robot, NO GPU, NO account. Models a weak-parent / stronger-child
  as seeded Bernoulli success processes and pushes their per-seed outcomes through the *real*
  gate. Verifies the orchestration + reproducibility + verdict wiring only. Its ``results.json``
  is stamped ``"valid_as_evidence": false`` and must NEVER be reported as proving child>parent.

The LeRobot-specific steps live behind small functions (``train_policy``, ``eval_success_rate``)
so the plumbing is testable without the heavy stack. Use ``--print-commands`` to see exactly what
would run, with no spend, before launching for real.

Usage
-----
    # rehearse (no spend): prints every lerobot-train / lerobot-eval command
    python scripts/spike_child_vs_parent.py --print-commands
    # real run — ON A GPU (rented box, or inside `hf jobs run ...`; see docs/M0_RUNBOOK.md)
    python scripts/spike_child_vs_parent.py --seed 0
    # wiring self-check, no account/GPU
    python scripts/spike_child_vs_parent.py --dry-run --eval-seeds 50 --seed 0
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

# The spike lives in scripts/; make the src package importable when run directly.
_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "src"))

from aprntc_robotics.gate.stats import WinRateResult, win_rate_ci  # noqa: E402

RESULTS_PATH = _REPO_ROOT / "data" / "m0" / "results.json"
PROMOTE_THRESHOLD = 0.5  # gate promotes only when the Wilson lower bound clears 50%.


# --------------------------------------------------------------------------------------
# LeRobot seam — the real experiment. Runs the WHOLE honest loop (train both policies +
# eval both) on ONE GPU, because LeRobot 0.6.2's `lerobot-eval` cannot be dispatched to HF
# Jobs (only `lerobot-train` has `--job.target`). So the reliable design is: land the whole
# script on a single GPU and run everything locally there. You get that GPU either by:
#   * running this on a rented GPU box (RunPod/Lambda/…), or
#   * wrapping this script in ONE `hf jobs run huggingface/lerobot-gpu:latest ...` call
#     (see docs/M0_RUNBOOK.md) — the job IS the GPU box; results stream back to your terminal.
# Either way the script itself is identical: train local → eval local → score → verdict.
#
# How the pieces map to the M0 doc:
#   * Weak parent vs child = the DATASET-EPISODE lever on public `lerobot/pusht`: parent
#     trains on the first `--parent-demos` episodes (data-starved → real, repeatable
#     failures); child on the first `--child-demos`. The extra expert episodes ARE the
#     "corrective trajectories from the oracle / full demo set" the spike doc sanctions as
#     the M0 stand-in for a real distiller (docs/M0_SPIKE.md step 4). Same arch (diffusion),
#     same steps, same seed — only the data budget differs, so the headroom is honest.
#   * `train_policy` → `lerobot-train` to a LOCAL output dir (no `--job.target`).
#   * `eval_success_rate` → `lerobot-eval` on the held-out seed suite; parse `eval_info.json`
#     `per_episode[].success` (schema verified against lerobot_eval.py). Paired by seed.
# --------------------------------------------------------------------------------------
DATASET_REPO = "lerobot/pusht"
POLICY_TYPE = "diffusion"  # PushT default; ACT is the lighter/cheaper alternative (docs/M0_SPIKE.md).


def _require_gpu_tools() -> None:
    """Fail loudly if the LeRobot CLIs aren't present (needed to train + eval on this box)."""
    missing = [c for c in ("lerobot-train", "lerobot-eval") if shutil.which(c) is None]
    if missing:
        raise RuntimeError(
            "Real mode runs LeRobot on THIS machine's GPU, but these CLIs are missing: "
            f"{', '.join(missing)}.\n"
            "  This mode is meant to run on a GPU box (rented, or inside `hf jobs run\n"
            "  huggingface/lerobot-gpu:latest`). On a laptop, use --dry-run to check wiring,\n"
            "  or --print-commands to see the exact commands. See docs/M0_RUNBOOK.md.\n"
            f"  (host: {platform.python_version()} on {platform.system()}/{platform.machine()})"
        )


def _run(cmd: list[str], *, dry: bool) -> None:
    """Echo and run a command. With ``dry`` (a --print-commands rehearsal), only echo."""
    print("  $ " + " ".join(cmd))
    if dry:
        return
    subprocess.run(cmd, check=True)


def train_policy(
    role: str,
    n_demos: int,
    seed: int,
    steps: int,
    out_dir: Path,
    *,
    print_only: bool = False,
) -> Path:
    """Train Diffusion Policy on the first ``n_demos`` PushT episodes on the local GPU.

    Returns the checkpoint path to hand to eval. ``role`` is "parent" or "child" — the only
    difference is ``n_demos`` (the data budget), which is the whole point of the M0 headroom.
    """
    episodes = "[" + ",".join(str(i) for i in range(n_demos)) + "]"
    cmd = [
        "lerobot-train",
        f"--policy.type={POLICY_TYPE}",
        f"--dataset.repo_id={DATASET_REPO}",
        f"--dataset.episodes={episodes}",  # confirmed present in lerobot 0.6.2
        f"--output_dir={out_dir}",
        f"--seed={seed}",
        f"--steps={steps}",
        f"--save_freq={steps}",  # save one checkpoint at the end
        "--policy.push_to_hub=false",  # train locally only; we eval the local checkpoint
        "--policy.device=cuda",
    ]
    print(f"[train:{role}] {n_demos} demos, {steps} steps, seed {seed} → {out_dir}")
    _run(cmd, dry=print_only)
    return _resolve_checkpoint(out_dir, print_only=print_only)


def _resolve_checkpoint(out_dir: Path, *, print_only: bool) -> Path:
    """Return the trained policy dir (`checkpoints/last/pretrained_model`, else newest step)."""
    if print_only:
        return out_dir / "checkpoints" / "last" / "pretrained_model"
    last = out_dir / "checkpoints" / "last" / "pretrained_model"
    if last.exists():
        return last
    ckpts = sorted((out_dir / "checkpoints").glob("*/pretrained_model"))
    if not ckpts:
        raise RuntimeError(f"No checkpoint found under {out_dir}/checkpoints after training.")
    return ckpts[-1]


def eval_success_rate(
    policy_path: Path,
    n_episodes: int,
    seed: int,
    out_dir: Path,
    *,
    print_only: bool = False,
) -> list[bool]:
    """Evaluate a policy on ``n_episodes`` PushT seeds on the local GPU; per-seed success by seed.

    Same seed + n_episodes for parent & child ⇒ identical per-episode seeds ⇒ a clean paired
    comparison. Reads `eval_info.json` (schema verified against lerobot_eval.py).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "lerobot-eval",
        f"--policy.path={policy_path}",
        "--env.type=pusht",
        f"--eval.n_episodes={n_episodes}",
        "--eval.batch_size=10",
        "--eval.use_async_envs=false",  # sync envs: spawned workers don't re-import gym_pusht
        f"--seed={seed}",
        f"--output_dir={out_dir}",
        "--policy.use_amp=false",
        "--policy.device=cuda",
    ]
    print(f"[eval] {policy_path} on {n_episodes} seeds (start_seed={seed})")
    _run(cmd, dry=print_only)
    if print_only:
        return []
    return _read_per_seed_success(out_dir)


def _read_per_seed_success(out_dir: Path) -> list[bool]:
    """Parse `eval_info.json` → ordered per-episode success list (aligned across parent/child).

    Handles two LeRobot schemas:
      * 0.6.x: ``per_task[].metrics.successes`` — a list of per-episode booleans (no per-episode
        seed field). Parent and child are evaluated with the SAME ``--seed`` and ``n_episodes``,
        so episode *i* is the same scenario for both ⇒ pairing by index is a valid paired
        comparison (the held-out ruler is identical, invariant 4). Tasks are flattened in
        ``task_id`` order for determinism.
      * older: ``per_episode[]`` with per-episode ``success`` (+ ``seed``) — ordered by seed.
    """
    info_path = out_dir / "eval_info.json"
    if not info_path.exists():
        raise RuntimeError(
            f"Expected {info_path} after eval but it's missing. Check the lerobot-eval output above "
            "for the actual results path/filename."
        )
    info = json.loads(info_path.read_text())

    if "per_task" in info:  # LeRobot 0.6.x
        successes: list[bool] = []
        for task in sorted(info["per_task"], key=lambda t: t.get("task_id", 0)):
            successes.extend(bool(s) for s in task["metrics"]["successes"])
        return successes

    episodes = sorted(  # older schema
        info["per_episode"],
        key=lambda e: (e["seed"] if e.get("seed") is not None else e["episode_ix"]),
    )
    return [bool(e["success"]) for e in episodes]


# --------------------------------------------------------------------------------------
# Scoring — shared by both modes. Pairs parent vs child per held-out seed and runs the gate.
# --------------------------------------------------------------------------------------
def paired_win_rate(parent_success: list[bool], child_success: list[bool]) -> WinRateResult:
    """Per-seed paired comparison → Wilson-CI win-rate (the real gate)."""
    if len(parent_success) != len(child_success):
        raise ValueError("parent/child suites must cover the same held-out seeds")
    wins = losses = ties = 0
    for p, c in zip(parent_success, child_success):
        if c and not p:
            wins += 1
        elif p and not c:
            losses += 1
        else:
            ties += 1  # both succeeded or both failed on this seed
    return win_rate_ci(wins=wins, losses=losses, ties=ties)


@dataclass
class SpikeResult:
    mode: str
    valid_as_evidence: bool
    task: str
    seed: int
    parent_demos: int
    child_demos: int
    eval_seeds: int
    parent_success_rate: float
    child_success_rate: float
    win_rate: float
    ci_low: float
    ci_high: float
    wins: int
    losses: int
    ties: int
    verdict: str  # PASS / FAIL
    reproduced_seeds: list[int]
    timestamp: str
    host: str
    note: str


def _verdict(child_rate: float, parent_rate: float, wr: WinRateResult) -> str:
    return "PASS" if (child_rate > parent_rate and wr.passes(PROMOTE_THRESHOLD)) else "FAIL"


# --------------------------------------------------------------------------------------
# Dry-run: seeded synthetic outcomes → real gate. Wiring self-check ONLY (not evidence).
# --------------------------------------------------------------------------------------
def _synthetic_success(rng: random.Random, p_success: float, n: int) -> list[bool]:
    return [rng.random() < p_success for _ in range(n)]


def run_dry_run(args: argparse.Namespace) -> SpikeResult:
    """Model a weak parent (~40% success) vs a stronger child (~75%) as Bernoulli processes.

    These numbers mirror the doc's illustrative headroom (parent 40% → child 75%). The point is
    to prove the ORCHESTRATION + gate verdict path, deterministically, with no heavy deps.
    """
    rng = random.Random(args.seed)
    seeds = list(range(args.eval_seeds))
    parent = _synthetic_success(rng, p_success=0.40, n=len(seeds))
    child = _synthetic_success(rng, p_success=0.75, n=len(seeds))
    wr = paired_win_rate(parent, child)
    parent_rate = sum(parent) / len(parent)
    child_rate = sum(child) / len(child)

    # Reproducibility check: re-run on ≥2 seeds and confirm the verdict is stable.
    reproduced = []
    for s in (args.seed, args.seed + 1):
        r = random.Random(s)
        pv = _synthetic_success(r, 0.40, len(seeds))
        cv = _synthetic_success(r, 0.75, len(seeds))
        if _verdict(sum(cv) / len(cv), sum(pv) / len(pv), paired_win_rate(pv, cv)) == "PASS":
            reproduced.append(s)

    return SpikeResult(
        mode="dry_run_synthetic",
        valid_as_evidence=False,
        task=args.task,
        seed=args.seed,
        parent_demos=args.parent_demos,
        child_demos=args.child_demos,
        eval_seeds=args.eval_seeds,
        parent_success_rate=round(parent_rate, 4),
        child_success_rate=round(child_rate, 4),
        win_rate=round(wr.win_rate, 4),
        ci_low=round(wr.ci_low, 4),
        ci_high=round(wr.ci_high, 4),
        wins=wr.wins,
        losses=wr.losses,
        ties=wr.ties,
        verdict=_verdict(child_rate, parent_rate, wr),
        reproduced_seeds=reproduced,
        timestamp=datetime.now(timezone.utc).isoformat(),
        host=f"{platform.python_version()} {platform.system()}/{platform.machine()}",
        note="SYNTHETIC wiring self-check — NOT evidence of the M0 premise. Real run uses LeRobot on HF Jobs.",
    )


def run_real(args: argparse.Namespace) -> SpikeResult:
    """The genuine premise-proving experiment. Trains + evals on THIS machine's GPU.

    Run it on a GPU box, or inside one `hf jobs run huggingface/lerobot-gpu:latest` call
    (docs/M0_RUNBOOK.md). With ``--print-commands`` it echoes every command and stops (no spend,
    no verdict) so you can review exactly what will run before launching for real.
    """
    if not args.print_commands:
        _require_gpu_tools()

    work = _REPO_ROOT / "data" / "m0" / f"seed{args.seed}"

    # PushT eval uses start_seed=args.seed; parent & child share it ⇒ identical per-episode seeds.
    print(f"\n[M0] parent={args.parent_demos} demos vs child={args.child_demos} demos "
          f"| {POLICY_TYPE} on {DATASET_REPO} | {args.steps} steps | seed {args.seed}")

    # 1. weak parent (data-starved) — 5. child (more of the expert oracle = corrective demos).
    parent_ckpt = train_policy("parent", args.parent_demos, args.seed, args.steps,
                               work / "parent", print_only=args.print_commands)
    child_ckpt = train_policy("child", args.child_demos, args.seed, args.steps,
                              work / "child", print_only=args.print_commands)

    # 6. evaluate BOTH on the held-out seed suite (the clean ruler, invariant 4).
    parent_success = eval_success_rate(parent_ckpt, args.eval_seeds, args.seed, work / "parent_eval",
                                       print_only=args.print_commands)
    child_success = eval_success_rate(child_ckpt, args.eval_seeds, args.seed, work / "child_eval",
                                      print_only=args.print_commands)

    if args.print_commands:
        raise RuntimeError(
            "--print-commands: rehearsal only, nothing ran. Remove it to run for real on a GPU "
            "(this WILL use GPU time / incur cost)."
        )

    wr = paired_win_rate(parent_success, child_success)
    parent_rate = sum(parent_success) / len(parent_success)
    child_rate = sum(child_success) / len(child_success)

    return SpikeResult(
        mode="real_lerobot_gpu",
        valid_as_evidence=True,
        task=args.task,
        seed=args.seed,
        parent_demos=args.parent_demos,
        child_demos=args.child_demos,
        eval_seeds=args.eval_seeds,
        parent_success_rate=round(parent_rate, 4),
        child_success_rate=round(child_rate, 4),
        win_rate=round(wr.win_rate, 4),
        ci_low=round(wr.ci_low, 4),
        ci_high=round(wr.ci_high, 4),
        wins=wr.wins,
        losses=wr.losses,
        ties=wr.ties,
        verdict=_verdict(child_rate, parent_rate, wr),
        reproduced_seeds=[args.seed],  # run again with --seed N+1 to fill the reproduce bar
        timestamp=datetime.now(timezone.utc).isoformat(),
        host=f"{platform.python_version()} {platform.system()}/{platform.machine()}",
        note="Real LeRobot/PushT run on GPU. Reproduce across >=2 seeds for the M0 acceptance bar.",
    )


def run_score(args: argparse.Namespace) -> SpikeResult:
    """Score an already-run experiment from its two eval_info.json files (the tested gate, locally).

    ``--score-from DIR`` expects ``DIR/parent_eval/eval_info.json`` and ``DIR/child_eval/eval_info.json``
    — exactly the layout the HF Jobs run uploads. This is how the canonical (unit-tested) gate turns
    the cloud job's raw eval output into the official M0 verdict, on your laptop, no GPU needed.
    """
    base = Path(args.score_from)
    parent_success = _read_per_seed_success(base / "parent_eval")
    child_success = _read_per_seed_success(base / "child_eval")
    wr = paired_win_rate(parent_success, child_success)
    parent_rate = sum(parent_success) / len(parent_success)
    child_rate = sum(child_success) / len(child_success)
    return SpikeResult(
        mode="scored_from_eval_json",
        valid_as_evidence=True,
        task=args.task,
        seed=args.seed,
        parent_demos=args.parent_demos,
        child_demos=args.child_demos,
        eval_seeds=len(parent_success),
        parent_success_rate=round(parent_rate, 4),
        child_success_rate=round(child_rate, 4),
        win_rate=round(wr.win_rate, 4),
        ci_low=round(wr.ci_low, 4),
        ci_high=round(wr.ci_high, 4),
        wins=wr.wins,
        losses=wr.losses,
        ties=wr.ties,
        verdict=_verdict(child_rate, parent_rate, wr),
        reproduced_seeds=[args.seed],
        timestamp=datetime.now(timezone.utc).isoformat(),
        host=f"{platform.python_version()} {platform.system()}/{platform.machine()}",
        note=f"Scored from {base} with the unit-tested gate. Reproduce across >=2 seeds for M0.",
    )


def _print_report(res: SpikeResult) -> None:
    print("\n=== M0 spike: child vs parent ===")
    print(f"mode           : {res.mode}  (valid_as_evidence={res.valid_as_evidence})")
    print(f"task/seed      : {res.task} / {res.seed}   eval_seeds={res.eval_seeds}")
    print(f"parent success : {res.parent_success_rate:.1%}")
    print(f"child  success : {res.child_success_rate:.1%}")
    print(
        f"win-rate       : {res.win_rate:.1%}  "
        f"[{res.ci_low:.1%}, {res.ci_high:.1%}]  "
        f"(W/L/T = {res.wins}/{res.losses}/{res.ties})"
    )
    print(f"VERDICT        : {res.verdict}   (gate needs child>parent AND CI-low>50%)")
    if not res.valid_as_evidence:
        print("  ⚠  synthetic wiring check — does NOT prove the premise. Run real mode on a GPU.")
    print(f"results.json   : {RESULTS_PATH}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="M0 spike: child-beats-parent in sim (see docs/M0_SPIKE.md).")
    ap.add_argument("--task", default="pusht", help="LeRobot sim task (default: pusht).")
    ap.add_argument("--parent-demos", type=int, default=20, help="Weak parent's demo budget.")
    ap.add_argument("--child-demos", type=int, default=200, help="Child's augmented demo budget.")
    ap.add_argument("--eval-seeds", type=int, default=50, help="Held-out eval suite size (>=50 to power the CI).")
    ap.add_argument("--seed", type=int, default=0, help="Master seed (deterministic).")
    ap.add_argument("--steps", type=int, default=10_000, help="Training steps per policy.")
    ap.add_argument("--print-commands", action="store_true",
                    help="Rehearse: echo every command WITHOUT running it (no spend, no verdict).")
    ap.add_argument("--dry-run", action="store_true", help="Synthetic wiring self-check; no LeRobot/GPU/robot.")
    ap.add_argument("--score-from", default=None,
                    help="Score from DIR/{parent,child}_eval/eval_info.json with the tested gate (no GPU).")
    args = ap.parse_args(argv)

    t0 = time.time()
    try:
        if args.score_from:
            res = run_score(args)
        elif args.dry_run:
            res = run_dry_run(args)
        else:
            res = run_real(args)
    except RuntimeError as e:  # env not ready / rehearsal stop — actionable, not a bug.
        print(f"\n[M0 spike] {e}", file=sys.stderr)
        return 2

    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(asdict(res), indent=2) + "\n")
    _print_report(res)
    print(f"(elapsed {time.time() - t0:.2f}s)\n")

    # Exit non-zero on FAIL so CI / the caller can gate on it — but only for real evidence.
    return 0 if (res.verdict == "PASS" or not res.valid_as_evidence) else 1


if __name__ == "__main__":
    raise SystemExit(main())
