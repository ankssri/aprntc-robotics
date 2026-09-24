# CLAUDE.md — aprntc-robotics

> **This file is auto-loaded every session. Read it first.** It is the orientation card, not
> the full design — follow the pointers below for depth. Sibling product to the text-agent
> `aprntc` repo; **same discipline, different substrate.**

## What aprntc-robotics is
The **safe-promotion + continual-evaluation ops layer** ("RobotOps") for robot policies. A **child**
(candidate) policy is distilled from a live **parent** policy's deployment experience, evaluated
through a **staged safety funnel**, and — gated by a human — **promoted** across a fleet, with full
lineage and one-click rollback. Then the cycle repeats. Codename **"Shadow."**

Loop: **observe → label → distill → evaluate → promote** (human at the promotion gate).

## ⛔ SCOPING PRINCIPLE (governs every decision)
**aprntc-robotics is NOT a robot-learning framework or a policy-training toolkit** — that is
LeRobot / π0 / GR00T / Isaac, and we **reuse** them. We are the **ops layer that decides, safely,
whether a candidate policy is better and promotes/rolls it back across a fleet.** When unsure,
optimize for *"can we safely decide better-or-worse and promote/rollback,"* NOT *"can we train a
better policy."* We wrap existing policies; we do not compete on models or data engines.

## Invariants — DO NOT BREAK (load-bearing)
1. **Shadow never actuates.** A challenger in shadow mode computes *ghost outputs only* and must be
   structurally incapable of sending commands to a real robot. Safety-critical.
2. **Safety gates are zero-tolerance and un-skippable.** A candidate that regresses on the held-out
   safety/collision suite is BLOCKED — no override. Funnel tiers run in order; none skipped.
3. **Interventions are the anchor.** Human takeover / teleop correction is the dominant, override-
   capable label. The reward-model / LLM-judge is a *weak prior*, never the promotion authority.
   (Robotics analog of the text repo's `judge ≠ policy`.)
4. **The eval/gold suite is NEVER seen by distillation/training.** It is the clean ruler; leaking it
   invalidates the acceptance bar.
5. **Sim is the default test rig; hardware is additive.** Every component through shadow-mode must be
   verifiable in sim/synthetic with **no robot**. No test may *hard-require* a physical robot.
6. **Tap is async + fail-open.** Observation never slows or endangers the parent's control loop.
   No learning/heavy compute in a real-time control loop — learning is off the hot path.
7. **We improve the planner/skill layer only.** The promotion loop never auto-modifies the
   safety-critical low-level controller (MPC/PID/motor loops).
8. **Reuse OSS behind seams (anti-lock-in).** LeRobot / ROS 2 / Isaac / MuJoCo / MCAP sit behind our
   interfaces (`SimEnv`, `PolicyProvider`, `EpisodeStore`, `Labeler`, `PromotionGate`), swappable.
   Permissive licenses only (MIT / Apache-2.0).
9. **Human at the promotion gate (Phase 1).** Auto-promotion is default-OFF and hard-gated; robots
   carry a *higher* bar than the text product.
10. **Privacy: scrub at ingest.** Sensor streams may contain faces/PII (home robots) — redact at
    ingest, TTL on raw episodes, never commit secrets (`.env` gitignored, `.env.example` documents vars).

## Working agreement — to prevent regressions (READ EVERY TIME)
- **Run the full test suite GREEN before starting a change AND before every commit.** If red, stop and fix first.
  ```bash
  .venv/bin/python -m pytest        # all unit tests (sim + synthetic; NO hardware needed)
  ```
- **Every stage's "verify" step becomes a PERMANENT regression test.** Never delete/weaken a test to make it pass — fix the code.
- **Add a feature / fix a bug?** Confirm existing tests pass → make the change → confirm they STILL pass. New behavior needs new tests.
- A `Stop` hook auto-runs pytest after a turn (see `.claude/settings.json`) — heed its output.
- **Commit only when the user asks.** Work on a branch, not `main`. End commit messages with the Co-Authored-By line.
- **Follow the funnel:** never let the safety gate become an afterthought — it is built in M1, not bolted on later.

## Current status
See **[docs/STATUS.md](docs/STATUS.md)** — the build log. Read it to know what's done and what's next.
- **Stage 0 (scaffolding) ✅** — this doc set: CLAUDE.md, DESIGN, ROADMAP, STATUS, TEST_PLAN, ADRs, structure.
- **Next: M0 spike** — prove child-beats-parent in sim on LeRobot, zero net-new code (de-risk the premise).

## Where the knowledge lives
- **[docs/DESIGN.md](docs/DESIGN.md)** — full canonical design (components, interfaces, API contracts, data flow, acceptance bar). Source of truth for *what* and *why*.
- **[docs/TEST_PLAN.md](docs/TEST_PLAN.md)** — how we test with NO robot (the layered strategy) + acceptance bars + regression discipline.
- **[docs/PROJECT_STRUCTURE.md](docs/PROJECT_STRUCTURE.md)** — repo layout + what each package owns.
- **[docs/ROADMAP.md](docs/ROADMAP.md)** — milestones M0–M4 + sequencing.
- **[docs/decisions/](docs/decisions/)** — ADRs: load-bearing decisions + rejected alternatives.

## Stack quick-reference
- **Lang:** Python 3.11. **Robot middleware:** ROS 2 (Jazzy). **Sim:** MuJoCo (MJX) first; Isaac later; LIBERO / Meta-World benchmark tasks (via LeRobot).
- **Policies / training / eval / HIL / reward models:** LeRobot (base policy = ACT / diffusion / SmolVLA). Policies interchange via ONNX / LeRobot format.
- **Episode store:** Postgres (index + lineage); episodes as MCAP / `LeRobotDataset`; viz via rerun.io.
- **Control-plane API:** FastAPI. **Web UI:** React + Vite + Tailwind (mirror the text repo dashboard). **Orchestration:** Prefect (from M3).
- **Ported from text `aprntc`:** promotion gate (Wilson CI), lineage registry, eval fusion, tenancy/auth, web+API scaffolding, ops (scheduler/retry/metrics). See ADR 0002.

## Two delivery surfaces (product requirement)
1. **Web UI** — dashboard to run a policy in sim, review the staged gate evidence, promote/rollback, view fleet + lineage + intervention playback.
2. **API + thin client SDK** — custom builders invoke from their own environment: register a parent
   policy, stream episodes, submit interventions, trigger eval, read the gate report, fetch the active
   policy artifact, promote/rollback. This is the OSS integration path.

## How to run (targets — filled in as stages land)
```bash
.venv/bin/python -m pytest                          # unit tests (sim + synthetic, no hardware)
.venv/bin/python -m pytest -m sim                   # sim-backed integration (needs MuJoCo/LeRobot extra)
.venv/bin/python scripts/demo_sim_loop.py           # M1: observe→label→distill→gate→promote in sim
```
