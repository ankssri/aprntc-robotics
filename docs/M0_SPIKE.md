# M0 SPIKE — prove child-beats-parent in sim (de-risk the premise)

> **Purpose:** before building any of the ops/safety layer, prove on our actual stack that the loop's
> core assumption holds — *a child policy distilled from a parent's failures can measurably beat the
> parent in simulation, reproducibly.* No robot. No net-new framework code. If this fails, we rethink
> the thesis before spending months on `gate/`, `shadow/`, etc.
>
> Belongs at `docs/M0_SPIKE.md` in the `aprntc-robotics` repo. Read `CLAUDE.md` + `docs/DESIGN.md` +
> `docs/TEST_PLAN.md` first. This is ROADMAP milestone **M0**.

## ⚠️ The trap to avoid (lesson ported from the text `aprntc` repo)
In the text product, the demo child **could not beat the demo parent** because the base model was
**already optimal on easy tasks — no headroom to improve** (RAG lookups: parent already correct →
judge ties → ~50% ceiling). **A parent can only be beaten where it genuinely fails and there is ground
truth to steer toward.** So M0 must create **real headroom by construction:** a deliberately **weak
parent** (undertrained / few demos) vs. a **stronger child** trained on the parent's failures +
corrective data. Do NOT use a fully-trained strong policy as the parent — you'll hit the 50% ceiling
and learn nothing.

## Experimental design (the honest loop, minimal)
1. **Task (sim, auto success-detection):** one LeRobot-supported task. **Recommended: PushT**
   (fast to train, canonical LeRobot tutorial, clear success metric). Alternative: a single **LIBERO**
   task (more "robotic" manipulation, heavier). Pick PushT for M0 speed.
2. **Parent (weak, by design):** train the base policy on a **small/noisy subset** of demos (or few
   steps) so it has real, repeatable failure modes.
3. **Observe:** roll out the parent in sim on a set of seeds; record successes and **failures**
   (episodes where it misses the goal / times out). Failures are the learning signal (the "interventions"
   proxy for M0 — see TEST_PLAN L3; a scripted-oracle or the full-demo action is the correction).
4. **Distill (data curation, not net-new code):** build a child training set = parent's successful
   rollouts + **corrective trajectories on the failed situations** (from the oracle / full demo set).
   This is the M0 stand-in for the real `distill/` engine.
5. **Child:** retrain the same policy architecture on the augmented set.
6. **Evaluate:** run parent and child on a **held-out seed suite** (never used in training — the clean
   ruler, invariant 4). Compute success rate for each + **win-rate with a Wilson 95% CI**.
7. **Verdict:** child beats parent, reproducibly, one command.

## Base policy & framework
- **LeRobot** (`pip install -e '.[lerobot,sim]'`). Base policy = **Diffusion Policy** (PushT default) or
  **ACT**. Use LeRobot's training + rollout/eval scripts — **do not write a trainer.**
- Everything runs on a **GPU box / cloud instance**. **No robot.**

## Repo layout for the spike (only these — no framework code yet)
```
scripts/
  spike_child_vs_parent.py     # orchestrates: train weak parent → rollout → curate → train child → eval both → print win-rate+CI
src/aprntc_robotics/
  gate/stats.py                # PORT the Wilson-CI win-rate helper from the text aprntc repo (the ONLY reused code in M0)
tests/
  test_gate_stats.py           # L1 unit test for the Wilson CI (synthetic counts) — first permanent regression test
docs/
  M0_SPIKE.md                  # this file
```
Keep `spike_child_vs_parent.py` a straight script (argparse: `--task pusht --parent-demos 20
--child-demos 200 --eval-seeds 50 --seed 0`). Deterministic seeds. Persist results to
`data/m0/results.json` (parent vs child success rate, win/loss/tie counts, CI).

## Commands (targets)
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev,lerobot,sim]'
.venv/bin/python -m pytest -q -m "not hw and not live"      # gate-stats test green FIRST
.venv/bin/python scripts/spike_child_vs_parent.py --task pusht --seed 0
# → prints: parent success X%, child success Y%, win-rate W% [CI_low, CI_high], verdict PASS/FAIL
```

## Acceptance bar (this becomes M0's permanent record in STATUS.md)
- **PASS if:** on the held-out suite, **child success rate > parent** with the **win-rate Wilson CI
  lower bound > 50%**, and the result **reproduces** across ≥2 seeds. (Powered N: use ≥50 eval seeds so
  the CI can actually clear 50%.)
- **Also acceptable as a PASS signal:** parent success clearly low (e.g. 40%) and child clearly higher
  (e.g. 75%) — the headroom is real and visible.
- **If FAIL** (child ≈ parent): first check you didn't over-train the parent (kill the headroom). If a
  genuinely weak parent still can't be beaten, STOP and report — the thesis or task choice needs rework
  before M1.

## The one piece of real code: port `gate/stats.py` + its test
Port the Wilson score interval + win-rate from the text `aprntc` repo's `promote/stats.py`
(substrate-agnostic, ADR 0002). Seed `tests/test_gate_stats.py` with synthetic counts:
- 40 wins / 10 losses → win-rate 0.8, CI-low > 0.5 → **PASS**.
- 26 wins / 24 losses → CI-low < 0.5 → **not** a pass.
- 0/0 → handled (no division error).
This is the first brick of the real `gate/` and the first entry in the permanent test suite.

## Explicitly NOT in M0 (defer to M1+)
Episode schema/store, tap, the real distiller, the full promotion gate/funnel, shadow, lineage, web
UI/API. M0 is a throwaway-ish spike whose *only* keeper is `gate/stats.py` + its test and the
`results.json` evidence. Its job is a yes/no on the premise.

## Time / resources
~2–3 days, 1 engineer, one GPU. No hardware, no external services.

## Update STATUS.md when done
Add an `## M0 — spike ✅/❌ (date)` entry: parent vs child success, win-rate + CI, seeds, PASS/FAIL,
and any finding (e.g. "needed parent trained on ≤20 demos to show headroom"). Then M1 begins.

---

## HANDOFF PROMPT (paste into a fresh Claude Code session in the aprntc-robotics repo)
> "Read `CLAUDE.md`, `docs/DESIGN.md`, `docs/TEST_PLAN.md`, and `docs/M0_SPIKE.md`. Execute milestone
> **M0** exactly as `docs/M0_SPIKE.md` specifies: port `gate/stats.py` (Wilson CI) from the text aprntc
> repo with a passing `tests/test_gate_stats.py` FIRST, then write `scripts/spike_child_vs_parent.py`
> using LeRobot on the PushT task with a **deliberately weak parent** vs a child trained on the parent's
> failures + corrective data, and evaluate both on a held-out seed suite. Do not build any other
> framework component. Get the gate-stats test green before anything else, keep the full suite green,
> and stop to show me the parent-vs-child win-rate + Wilson CI before proposing M1. Don't commit until I
> ask."
