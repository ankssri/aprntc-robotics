# ADR 0002 — Port proven abstractions from the text `aprntc` repo

**Status:** Accepted (2026-09-24)

## Context
The text `aprntc` repo is feature-complete and live-verified (288 tests) with battle-tested pieces
that are **substrate-agnostic**: the promotion gate's statistics, the lineage/generation registry, the
label-fusion logic, tenancy/auth, the FastAPI + React web/API scaffolding, and ops (scheduler/retry/
metrics). Rebuilding these from scratch wastes proven work and risks new bugs.

## Decision
**Port (copy + adapt) the substrate-agnostic abstractions; build the robotics-specific parts fresh.**

**Port:**
- `gate/stats.py` — Wilson score CI + all-gates-must-hold `GateReport`.
- `lineage/` — generation DAG, promote/rollback pointers (extend for fleet/embodiment).
- `label/fusion.py` — confidence-weighted fusion + learned weights (re-anchor on interventions).
- `tenancy/`, `auth/`, `ops/` — hashed API keys + per-tenant isolation, sign-in, scheduler/retry/metrics.
- `serving/` — registry + artifact/config-fetch API pattern.
- `web/` — FastAPI-serves-SPA scaffolding + the dashboard shell.

**Build fresh (robotics-specific):** `episode/` (robot schema), `sim/`, `policy/`, `tap/` collectors,
`distill/` (LeRobot training), `shadow/`, the staged-funnel part of `gate/`, `orchestrate/`.

## Consequences
- Fast start on the plumbing; effort concentrates on the net-new ops/safety core.
- Keep ported module interfaces recognizably similar to the text repo so bug fixes can flow both ways.

## Rejected alternatives
- **Fresh build, mirror patterns only:** zero coupling but redundant work and re-introduces solved bugs.
- **Import from the text repo as a dependency:** rejected with the monorepo option (ADR 0001) — drags the text package into the robotics dependency graph.
