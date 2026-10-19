# aprntc-robotics

> The **safe-promotion + continual-evaluation ops layer** ("RobotOps") for robot policies.
> A candidate policy is distilled from a live parent's deployment experience, evaluated through a
> **staged safety funnel**, and — gated by a human — **promoted** across a fleet, with full lineage
> and one-click rollback. Then the cycle repeats. Codename **"Shadow."** Sibling to the text-agent
> `aprntc` product.

## Status — M0 spike 🟡 in progress
- **Built:** the promotion-gate statistics (`src/aprntc_robotics/gate/stats.py` — Wilson CI + paired
  win-rate, stdlib-only), the M0 child-vs-parent spike, and a runbook to run it on managed GPUs
  (Hugging Face Jobs) from a laptop. 16 tests green.
- **Proven:** the full loop runs end to end on cloud GPUs — train parent → train child → evaluate both
  on the same held-out scenarios → score with the gate.
- **Latest result** (PushT, Diffusion Policy, 20 vs 200 demos, 50 held-out scenarios):

  | Run | Training steps | Parent | Child | W / L / T | Gate |
  |---|---|---|---|---|---|
  | 1 | 10k | 0% | 2% | 1 / 0 / 49 | FAIL — both undertrained |
  | 2 | 50k | 0% | **18%** | **9 / 0 / 41** | FAIL (barely) — CI lower bound 45.2% < 50% |

  The child fixes every parent failure it is competent enough to contest, with zero regressions, but
  is still undertrained. **Next:** train the child to ~150k steps for a statistical PASS, reproduce on a
  second seed, then start M1. Full log: [`docs/STATUS.md`](docs/STATUS.md).
- **Designed, not built (M1+):** episode store + tap, labeler, distiller, full safety funnel, shadow
  runner, lineage/rollback, Web UI + API, and framework-agnostic policy production
  ([`docs/FRAMEWORK_AGNOSTIC.md`](docs/FRAMEWORK_AGNOSTIC.md)).

## What it is (and is NOT)
- **IS:** the open ops layer that decides *safely* whether a candidate robot policy is better and
  promotes/rolls it back across a fleet. Loop: **observe → label → distill → evaluate → promote.**
- **IS NOT:** a robot-learning framework or policy-training toolkit — that's LeRobot / π0 / Isaac,
  which we **reuse** behind swappable seams. Training is delegated; the product is the safe
  better-or-worse decision, promotion, and rollback. Think progressive-delivery / release governance,
  but for robot policies.

## Why it exists
Production robot policies don't safely self-improve; the industry's "data flywheel / learning while
deploying" is real but bespoke and closed. Models, training, and sim-eval are increasingly open
(LeRobot, π0, Isaac). **The open gap is the safe ops layer** — that's this project.

## Two ways to use it (planned, M1+)
1. **Web UI** — set up your model (pick LeRobot / π0 / Isaac / custom), run it in sim, review the staged
   gate evidence, promote/rollback, view fleet + lineage + intervention playback.
2. **API + client SDK** — stream episodes, submit interventions, trigger eval, read the gate report,
   fetch the active policy artifact, promote/rollback from your own environment.

## No robot? No problem.
~90% is testable with **zero hardware** (see [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md)): framework logic on
synthetic episodes, the learning loop in simulation (PushT / LIBERO / MuJoCo via LeRobot), interventions
via a scripted oracle, and fleet/shadow via parallel sim workers. One low-cost arm (LeRobot **SO-101**)
is needed only at M3. GPU work runs on rented/managed GPUs — no local GPU required.

## Quick start
```bash
# Core + tests (stdlib-only core; works on Python 3.11+)
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m pytest -m "not hw and not live"      # what CI runs

# M0 spike — no-GPU modes
.venv/bin/python scripts/spike_child_vs_parent.py --dry-run --eval-seeds 50 --seed 0   # synthetic wiring check
.venv/bin/python scripts/spike_child_vs_parent.py --print-commands                     # show exact train/eval cmds
.venv/bin/python scripts/spike_child_vs_parent.py --score-from data/m0/<run>           # score eval results
```
To run the real spike on cloud GPUs (needs Python **3.12** for LeRobot 0.6.x, a Hugging Face account
with Jobs billing, and `hf auth login`), follow [`docs/M0_RUNBOOK.md`](docs/M0_RUNBOOK.md) — the job
body is [`scripts/m0_hfjob.sh`](scripts/m0_hfjob.sh). A smoke run costs well under US$1.

## Repo layout (what exists today)
```
src/aprntc_robotics/gate/stats.py   Wilson CI + paired win-rate (the gate's math)
scripts/spike_child_vs_parent.py    M0 spike: real / --dry-run / --print-commands / --score-from
scripts/m0_hfjob.sh                 commands that run inside the HF Jobs GPU container
tests/                              test_gate_stats.py, test_spike_orchestration.py
docs/                               design, test plan, roadmap, status, runbook, ADRs, solution-design.html
```

## Stack
Python 3.11+ (core) · LeRobot 0.6.x + PyTorch (on Python 3.12) · Hugging Face Jobs for GPUs ·
gym-pusht / MuJoCo → Isaac · ROS 2 (Jazzy) · Postgres + MCAP + rerun.io · FastAPI ·
React + Vite + Tailwind. Permissive licenses only.

## Documentation (read in this order)
- [`CLAUDE.md`](CLAUDE.md) / [`AGENTS.md`](AGENTS.md) — orientation: scoping principle, invariants, working agreement.
- [`docs/DESIGN.md`](docs/DESIGN.md) — canonical design (source of truth).
- [`docs/solution-design.html`](docs/solution-design.html) — visual solution design with exact tech per step.
- [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) — how we test with no robot + acceptance bars.
- [`docs/ROADMAP.md`](docs/ROADMAP.md) / [`docs/STATUS.md`](docs/STATUS.md) — milestones / build log.
- [`docs/M0_SPIKE.md`](docs/M0_SPIKE.md) / [`docs/M0_RUNBOOK.md`](docs/M0_RUNBOOK.md) — the M0 experiment and how to run it.
- [`docs/FRAMEWORK_AGNOSTIC.md`](docs/FRAMEWORK_AGNOSTIC.md) — supporting any training stack (proposed).
- [`docs/PROJECT_STRUCTURE.md`](docs/PROJECT_STRUCTURE.md) — target repo layout.
- [`docs/decisions/`](docs/decisions/) — 9 ADRs (load-bearing decisions + rejected alternatives).

## License
Apache-2.0 (permissive + patent grant). **Safety:** not certified for safety-critical deployment —
you own validation. See the safety disclaimer shipped with M4.
