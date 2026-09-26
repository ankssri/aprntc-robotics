# ROADMAP — aprntc-robotics

> Milestone plan. Each milestone has an acceptance bar (see TEST_PLAN) that becomes permanent tests.
> Sequencing is deliberate: **de-risk the premise first, build the safety gate early, add hardware last.**

## Guiding strategy
Don't build a robot-learning platform (LeRobot / π0 / Isaac already own that, mostly open). Build the
**safe-promotion + continual-eval ops layer**. Effort goes into the net-new core (`gate/`, `shadow/`,
`lineage/` fleet, `label/` fusion, `orchestrate/`); everything else is glue over OSS or a port from
the text `aprntc` repo.

## Milestones

### M0 — De-risk spike (sim, ZERO net-new code)
Prove the whole premise before building custom safety/promotion machinery.
Take a LeRobot base policy on one LIBERO/MuJoCo task → collect rollouts → label success → fine-tune a
child → eval child vs parent in sim → pick the winner manually.
- **Deliverable:** `scripts/spike_child_vs_parent.py`, reproducible with one command.
- **Passes when:** a child measurably beats the parent on a held-out sim suite, reproducibly. (TEST_PLAN L2)
- **If it fails:** stop and rethink the thesis before writing the ops layer — this saves months.
- **No robot.**

### M1 — MVP closed loop in sim (+ the safety gate, + minimal UI/API)
The core product loop, end to end, in simulation.
- `episode/` schema+store (ADR 0009) · `tap/` async fail-open + intervention detector **+ ingestion paths: SDK/REST stream + bulk import (LeRobotDataset/MCAP/ROS 2 rosbag)** · `sim/` SimEnv +
  scripted-oracle intervention (TEST_PLAN L3) · `label/` fusion (interventions anchor) · `distill/`
  candidate via LeRobot · `gate/` **staged sim tier + zero-tolerance safety gate + Wilson-CI win-rate**
  · `lineage/` promote/rollback · minimal `web/` (Gate + Promote/Rollback) + core API.
- **Passes when:** loop runs unattended and promotes ONLY a child that beats the parent (CI-low > 50%)
  with **zero** safety-suite regression; rollback restores the prior artifact. (TEST_PLAN L1 + L2)
- **No robot.** `scripts/demo_sim_loop.py` is the reference.

### M2 — Shadow-mode runner (net-new #6)
- `shadow/` — challenger runs on the same sim observations, **ghost outputs only, never actuates**;
  emits divergence + would-be-intervention report; feeds the gate as tier 3.
- **Passes when:** a shadow report compares child vs parent on live-ish sim traffic and the child
  provably never actuates. (TEST_PLAN L4)
- **No robot.**

### M3 — Full staged funnel + REAL interventions (first hardware)
- Extend `gate/` to the full funnel (sim → HIL → shadow → supervised canary); wire **real teleop
  interventions** as labels (LeRobot HIL); safety regression suite as a hard gate; auto-rollback triggers.
- **Needs:** one low-cost arm (e.g. LeRobot **SO-101**, ~US$100–500) or a partner.
- **Passes when:** a promotion decision carries the full evidence chain + human sign-off; real
  interventions are captured and labeled. (TEST_PLAN + one arm)

### M4 — Fleet + open-source release
- `fleet/` multi-robot aggregation + shared replay (N sim workers = fleet, TEST_PLAN L4); fleet-aware
  lineage; package as ROS 2 packages + LeRobot integration; Apache-2.0; **loud safety disclaimer**; docs;
  the MuJoCo demo as the reference loop.
- **Passes when:** an external user can `pip install` + run the demo loop on their own LeRobot policy;
  an N-worker fleet aggregates experience. (TEST_PLAN L4)
- **Mostly no robot** (SO-101 demo optional for credibility).

## Framework-agnostic track (PROPOSED, folds into M1–M3)
The champion may be built in any stack (π0 / Isaac / LeRobot / proprietary). aprntc must not force a
child into a weaker framework (that would fake a "worse" verdict). Design: a pluggable
`TrainingBackend` seam (default = fine-tune parent in its own stack; **no-downgrade**, invariant 8b),
framework-neutral eval via ONNX/served endpoint, built-in templates (LeRobot/π0/Isaac) + a Web UI
"Connect your policy" picker so onboarding needs no integration code. Full design + phased plan:
**docs/FRAMEWORK_AGNOSTIC.md** (visual: docs/solution-design.html §H–J).

## Rough timeline (indicative)
- Solo/prototype: ~4–5 months to M4 (aggressive).
- Small team (2–3 eng: 1 RL/robot-learning, 1 systems/backend, 1 part-time sim/ROS): ~3 months to a credible OSS M4.
- Hardware: none through M2; one arm at M3.

## Risks to retire early (in order)
1. Does the loop actually improve the policy on our stack? → **M0** answers it.
2. Sim-to-real gap → M2 shadow (sim) + M3 hardware; don't trust sim-only.
3. The safety gate IS the product → built in M1, never bolted on.
4. Cold-start data / no fleet → line up an arm/partner, or ship a sim-only OSS demo first.

## Parked / later
- Isaac Sim adapter (MuJoCo first) · VLM-planner playbook-distillation track (reuse text-repo playbook
  approach for the high-level layer) · PEFT/LoRA weight compression of validated lessons · fully
  autonomous promotion (default-off, higher bar than text) · sync in-the-loop assist.
