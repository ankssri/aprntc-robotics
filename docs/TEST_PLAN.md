# TEST_PLAN — aprntc-robotics

> **Premise: you can test ~90% of this with zero hardware.** Simulation is the test rig; the
> net-new safety/promotion/shadow/lineage logic doesn't even need a simulator. This plan is
> load-bearing — invariant 5 ("sim is the default test rig; no test may hard-require a robot").

## The four testing layers (no robot needed for L1–L4)

### L1 — Framework logic on SYNTHETIC episodes (no sim, no robot) — the most important layer
The promotion gate, fusion, rollback, and lineage are just data transforms. Feed **canned episodes
with known labels** and assert behavior:
- child 0.8 vs parent 0.6, zero safety events → **promotes**.
- child regresses one safety-suite case → **rejected** (zero-tolerance, no override).
- after promote, `rollback` restores the exact prior artifact hash + lineage records it.
- fusion: an intervention outranks a high reward-model score (anchor dominates).
Runs in milliseconds, deterministic, in CI. **Validates net-new IP (#3 fusion, #7 gate, #8 lineage, #9 orchestration).**

### L2 — Learning loop in SIMULATION (no robot)
LeRobot sim benchmarks with **automatic success detection**: LIBERO (130+ tasks), Meta-World (50+),
MuJoCo, ManiSkill. Sim gives the reward/success label for free → "did the child beat the parent" is
measured automatically, reproducibly (fixed seeds), with a Wilson-CI win-rate. This is M0 + M1's gate.

### L3 — Interventions WITHOUT a human-on-a-robot
Three legitimate proxies (all in `sim/`):
1. **Scripted oracle / expert** (DAgger-style): sim exposes privileged state → an oracle "takes over"
   on failure; that correction is the intervention label. *Best for automated tests.*
2. **Sim teleoperation** via LeRobot HIL — a human drives the *simulated* robot (keyboard/gamepad); real human interventions, zero hardware.
3. **Automatic failure detector** — collision / timeout / out-of-bounds in sim auto-flags an intervention (also the safety signal).

### L4 — Fleet, shadow, and a sim-to-real PROXY (no robot)
- **Fleet = N parallel sim workers** sharing a replay buffer → tests aggregation + fleet lineage.
- **Shadow mode** is trivial in sim: run the challenger on the same observations, discard outputs,
  compare to champion. Zero risk. Tests #6 fully.
- **Distribution-shift / sim-to-real proxy:** train in sim config A, evaluate in sim config B
  (domain randomization: textures, lighting, friction, masses). Tests whether the gate *catches* an
  overfit policy — the software analog of the sim-to-real gap.

## What genuinely needs hardware (M3+; be honest)
- True sim-to-real transfer (does the promoted policy work on a real arm).
- Real teleop-intervention quality / human-takeover ergonomics.
- Physical safety (real collisions, wear, e-stop timing).
**Cheapest entry:** one **LeRobot SO-101** arm (~US$100–500, purpose-built for this workflow), or
rent/cloud-robotics, or a lab/startup partner (also fixes cold-start data). One arm suffices for M3.

## Acceptance bars (per milestone; each becomes a permanent regression test)
| Milestone | Passes when… | Layer / robot |
|---|---|---|
| **M0** | child beats parent on a held-out sim suite, reproducibly, one command | L2 · no robot |
| **M1** | loop runs unattended; gate promotes ONLY a child that beats parent (Wilson CI-low > 50%) with **zero** safety-suite regression; rollback works | L1 (gate logic) + L2 (real loop) · no robot |
| **M2** | shadow report compares child vs parent on live-ish sim traffic; child never actuates | L4 · no robot |
| **M3** | a promotion decision carries the full evidence chain (sim→HIL→shadow→canary) + human sign-off; real interventions labeled | + one arm |
| **M4** | external user `pip install`s and runs the demo loop on their own LeRobot policy; N-worker fleet aggregates | L4 · mostly no robot |

## Regression & CI discipline (mirrors the text repo)
- **Full suite GREEN before starting a change and before every commit.**
- **Every "verify" step becomes a PERMANENT test** — never weaken a test to pass; fix the code.
- `Stop` hook runs pytest after each turn (`.claude/settings.json`).
- pytest markers: `sim` (needs MuJoCo/LeRobot extra), `hw` (needs a robot — **skipped in CI by default**), `live` (real services). Default CI run = synthetic + sim only.
- GitHub Actions: run `pytest -m "not hw and not live"` on push/PR.
- **Determinism:** all sim eval uses fixed seeds; win-rate CIs must be powered (N large enough to clear 50%).

## Test layout
```
tests/
  test_gate_logic.py        # L1: promote/reject/rollback on synthetic episodes (safety zero-tolerance)
  test_fusion.py            # L1: interventions anchor over reward-model
  test_lineage.py           # L1: generation DAG, rollback pointer, fleet-aware
  test_episode_schema.py    # L1: round-trip, interventions/safety events first-class
  test_tap_failopen.py      # L1: sink error never breaks the parent loop
  test_shadow.py            # L1/L4: ghost outputs, never actuates; divergence report
  test_sim_env.py           # L2: SimEnv seam + scripted-oracle intervention
  test_loop_sim.py          # L2 (marker: sim): end-to-end observe→…→gate in sim
  test_domain_shift.py      # L4 (marker: sim): gate catches an overfit policy
  test_web_api.py           # port: API contract (register/ingest/eval/gate/promote/fetch)
  ...                       # every stage adds its verify-as-test here
```
