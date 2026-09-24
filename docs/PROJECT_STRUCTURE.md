# PROJECT_STRUCTURE — aprntc-robotics

> The repo layout and what each package owns. Mirrors the text `aprntc` repo's conventions
> (dependency-light core + optional extras, `src/` package, per-module tests, `docs/` + ADRs).

```
aprntc-robotics/
├── CLAUDE.md                     # auto-loaded orientation (read first)
├── README.md                     # what it is + quick start
├── pyproject.toml                # dependency-light core + extras ([sim] [ros] [lerobot] [web] [dev])
├── docker-compose.yml            # single-container deploy (M4)
├── .env.example                  # documents env vars (real .env is gitignored)
├── .claude/settings.json         # Stop hook → runs pytest after each turn
├── .github/workflows/ci.yml      # pytest -m "not hw and not live" on push/PR
├── docs/
│   ├── DESIGN.md                 # canonical design — source of truth (what + why)
│   ├── TEST_PLAN.md              # no-robot testing strategy + acceptance bars
│   ├── PROJECT_STRUCTURE.md      # this file
│   ├── ROADMAP.md                # milestones M0–M4 + sequencing
│   ├── STATUS.md                 # per-stage build log (read to resume)
│   └── decisions/                # ADRs (load-bearing decisions + rejected alternatives)
├── src/aprntc_robotics/
│   ├── config.py                 # env/.env settings (enforces invariants where checkable)
│   ├── episode/                  # canonical robot Episode schema + store (Postgres/SQLite) + MCAP adapter + PII scrub
│   ├── tap/                      # AgentTap core (async, fail-open) + ROS2 collector + LeRobot-rollout collector + intervention detector
│   ├── label/                    # fusion (interventions anchor) + success/collision scorers + reward-model adapter + drift/reward-hacking alarms
│   ├── sim/                      # SimEnv seam + MuJoCo/Isaac/LIBERO/Meta-World adapters + scripted-oracle intervention + domain randomization
│   ├── policy/                   # PolicyProvider seam (LeRobot/ONNX parent+child), artifact hashing
│   ├── distill/                  # failure/intervention mining → training-set curation → LeRobot training → candidate artifact
│   ├── shadow/                   # shadow-mode runner (ghost outputs, NEVER actuates) — net-new #6
│   ├── gate/                     # staged safety funnel + zero-tolerance safety gate + Wilson-CI win-rate + auto-rollback — net-new #7 (ports stats)
│   ├── lineage/                  # fleet + decision lineage registry (per-embodiment) — net-new #8 (ports base)
│   ├── fleet/                    # multi-robot aggregation + shared replay buffer
│   ├── orchestrate/              # safety-aware loop controller/scheduler — net-new #9
│   ├── serving/                  # policy registry + artifact/config-fetch API (external integration)
│   ├── tenancy/                  # API-key auth + per-tenant isolation (ported)
│   ├── auth/                     # console sign-in (ported)
│   ├── ops/                      # scheduler, retry, self-metrics (ported)
│   ├── web/                      # FastAPI app (REST API + serves built UI)
│   └── demos/                    # MuJoCo pick-place reference loop (the proof + marketing artifact)
├── web/                          # React + Vite + Tailwind dashboard (screens per DESIGN §6)
├── scripts/                      # demo_sim_loop.py, run_scheduler.py, live/hardware runners
└── tests/                        # synthetic (L1) + sim (L2/L4) tests; markers: sim / hw / live
```

## Ownership rules
- **Core is dependency-light.** `episode/ tap/core label(fusion) gate/ lineage/ shadow/ orchestrate/`
  import only stdlib + our own code. Heavy deps (MuJoCo, LeRobot, ROS 2, FastAPI) live behind extras
  and are imported only inside their adapter module (invariant 8).
- **Seams are the boundary.** Every external tool sits behind a Protocol from `DESIGN §4`
  (`SimEnv`, `PolicyProvider`, `EpisodeStore`, `Labeler`, `Distiller`, `ShadowRunner`,
  `PromotionGate`, `LineageRegistry`). Tests target the seam, not the vendor.
- **Ported modules keep their proven shape.** `gate/stats.py` (Wilson CI), `lineage/`, `label/fusion.py`,
  `tenancy/`, `auth/`, `ops/`, `serving/`, `web/` scaffolding are adapted from the text `aprntc` repo
  (ADR 0002) — keep the interfaces recognizable so fixes can flow between repos.
- **`sim/` is where "no-hardware testing" lives.** The scripted-oracle intervention and
  domain-randomization shift proxy are first-class here (TEST_PLAN L3/L4).
