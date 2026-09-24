# ADR 0006 — Staged safety funnel + zero-tolerance safety gate is the acceptance bar

**Status:** Accepted (2026-09-24)

## Context
Promoting a worse or unsafe robot policy can injure people or destroy hardware — an existential
failure. A single sim win-rate is not enough evidence, and the sim-to-real gap means sim alone can
mislead. We need a defense-in-depth acceptance bar that is the product's core value.

## Decision
Promotion requires clearing a **staged funnel, in order, none skipped:**
1. Sim eval (win-rate w/ Wilson CI) + **safety/collision regression set = zero-tolerance**.
2. Hardware-in-the-loop (when hardware exists).
3. Shadow mode (ghost outputs on live-ish traffic).
4. Supervised canary (few robots, human on e-stop).
5. Gradual fleet rollout with **auto-rollback** on any safety regression.

**Hard gates (no override):** any regression on the held-out safety suite, or any collision/near-miss
above baseline, **blocks promotion** regardless of win-rate. Human sign-off is mandatory (Phase 1).
The held-out safety + gold suite is **never seen by distillation/training** (clean ruler).

## Consequences
- The gate is built in **M1**, not bolted on later (invariant; ROADMAP).
- Auto-promotion is default-off and carries a stricter bar than the text product (invariant 9).
- Tiers 1/3/5 are exercisable in sim with no hardware (ADR 0003).

## Rejected alternatives
- **Single sim win-rate gate:** ignores sim-to-real risk and safety regressions.
- **Soft/weighted safety score:** a policy could "buy" a safety regression with a big task-win; unacceptable for physical systems.
