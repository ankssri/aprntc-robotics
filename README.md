# aprntc-robotics

> The **safe-promotion + continual-evaluation ops layer** ("RobotOps") for robot policies.
> A candidate policy is distilled from a live parent's deployment experience, evaluated through a
> **staged safety funnel**, and — gated by a human — **promoted** across a fleet, with full lineage
> and one-click rollback. Then the cycle repeats. Codename **"Shadow."** Sibling to the text-agent
> `aprntc` product.

**Status:** Stage 0 (scaffolding) complete — design/plan/test-plan/ADRs written. No code yet.
**Next:** M0 spike (prove child-beats-parent in sim on LeRobot).

## What it is (and is NOT)
- **IS:** the open ops layer that decides *safely* whether a candidate robot policy is better and
  promotes/rolls it back across a fleet. Loop: **observe → label → distill → evaluate → promote.**
- **IS NOT:** a robot-learning framework or policy-training toolkit — that's LeRobot / π0 / Isaac,
  which we **reuse** behind swappable seams. We don't compete on models or data engines.

## Why it exists
Production robot policies don't safely self-improve; the industry's "data flywheel / learning while
deploying" is real but bespoke and closed. Models, training, and sim-eval are increasingly open
(LeRobot v0.6, π0, Isaac). **The open gap is the safe ops layer** — that's this project.

## Two ways to use it
1. **Web UI** — run a policy in sim, review the staged gate evidence, promote/rollback, view fleet +
   lineage + intervention playback.
2. **API + client SDK** — custom builders invoke from their own environment: register a parent policy,
   stream episodes, submit interventions, trigger eval, read the gate report, fetch the active policy
   artifact, promote/rollback.

## No robot? No problem.
~90% is testable with **zero hardware** (see `docs/TEST_PLAN.md`): framework logic on synthetic
episodes, the learning loop in simulation (LIBERO/Meta-World/MuJoCo via LeRobot), interventions via a
scripted oracle, and fleet/shadow via parallel sim workers. One low-cost arm (LeRobot **SO-101**,
~US$100–500) is needed only at M3 for real-intervention/canary validation.

## Stack
Python 3.11 · ROS 2 (Jazzy) · MuJoCo (MJX) → Isaac · LeRobot (policies/dataset/eval/HIL/reward models) ·
Postgres + MCAP + rerun.io · FastAPI · React + Vite + Tailwind. Permissive licenses only.

## Documentation (read in this order)
- **`CLAUDE.md`** — auto-loaded orientation: scoping principle, invariants, working agreement.
- **`docs/DESIGN.md`** — canonical design (source of truth).
- **`docs/TEST_PLAN.md`** — how we test with no robot + acceptance bars.
- **`docs/PROJECT_STRUCTURE.md`** — repo layout.
- **`docs/ROADMAP.md`** / **`docs/STATUS.md`** — milestones / build log.
- **`docs/decisions/`** — 9 ADRs (load-bearing decisions + rejected alternatives).

## Quick start (targets — filled in as stages land)
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'                 # core is dependency-light; add [sim]/[ros]/[lerobot] as needed
.venv/bin/python -m pytest              # unit tests (synthetic + sim), no hardware
```

## License
Apache-2.0 (permissive + patent grant). **Safety:** not certified for safety-critical deployment —
you own validation. See the safety disclaimer shipped with M4.
