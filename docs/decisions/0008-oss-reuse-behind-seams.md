# ADR 0008 — Reuse OSS behind swappable seams (anti-lock-in)

**Status:** Accepted (2026-09-24)

## Context
The robotics ecosystem already provides most of what we'd otherwise build: LeRobot (policies, dataset
format, training, eval benchmarks, HIL, reward models), ROS 2 (middleware), MuJoCo/Isaac (sim), MCAP
(episode container), rerun.io (viz). Building these ourselves would lose to them and waste effort
(Part B scoping: most components are ~70–90% reuse). But betting the product on any single vendor is a
lock-in risk.

## Decision
**Reuse OSS, but always behind our own seam.** Every external tool sits behind a Protocol from
DESIGN §4 (`SimEnv`, `PolicyProvider`, `EpisodeStore`, `Labeler`, `Distiller`, `ShadowRunner`,
`PromotionGate`, `LineageRegistry`). Adapters import vendor libs; **core + tests target the seam.**
Permissive licenses only (MIT/Apache-2.0). Heavy vendor deps live in optional extras
(`[sim]`, `[ros]`, `[lerobot]`) and are imported only inside their adapter module.

## Consequences
- Swappable backends (MuJoCo↔Isaac, LeRobot↔another policy format) without touching the core loop.
- Core stays dependency-light and unit-testable without any heavy dep installed.
- Our defensible value is the **ops/safety layer**, not a re-implementation of LeRobot.

## Rejected alternatives
- **Fork/vendor a specific stack deeply:** faster short-term, but lock-in + can't follow the fast-moving OSS frontier.
- **Build our own sim/policy/training:** out of scope and a losing battle (ADR-level scoping principle).
