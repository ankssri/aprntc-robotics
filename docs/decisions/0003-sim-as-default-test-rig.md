# ADR 0003 — Sim is the default test rig; no test may hard-require hardware

**Status:** Accepted (2026-09-24)

## Context
The user has no robot. The whole loop through shadow mode (M0–M2) must be developable and verifiable
without hardware, or the project stalls. Robotics teams also burn enormous time on flaky hardware
test rigs.

## Decision
**Simulation and synthetic data are the default test rig.** No component's test suite may
*hard-require* a physical robot. Hardware-only tests are marked `hw` and **skipped in CI by default**.
- Framework logic (gate, fusion, lineage, rollback, shadow-never-actuates) → tested on **synthetic
  episodes** (TEST_PLAN L1), no sim needed.
- The learning loop → tested in **sim** with automatic success detection (LIBERO/Meta-World/MuJoCo, L2).
- Interventions → **scripted-oracle / sim-teleop / auto-failure-detector** proxies (L3).
- Fleet + shadow + sim-to-real gap → **N sim workers + domain-randomization shift** (L4).

## Consequences
- Development velocity is decoupled from hardware availability.
- One low-cost arm (SO-101) is needed only at M3 for real-intervention/canary validation.
- We must be honest that sim-only never proves true sim-to-real transfer (called out in DESIGN/ROADMAP).

## Rejected alternatives
- **Hardware-first:** impossible now (no robot) and slow/flaky even later.
- **Sim-only forever:** can't validate real transfer/safety; acceptable through M2, not for a shipped product.
