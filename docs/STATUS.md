# STATUS — aprntc-robotics build log

> Updated at the end of every stage. A fresh session reads this to know exactly where to resume.
> Format per stage: what's DONE, what's NEXT, and any LIVE FINDINGS discovered during the work.

---

## Stage 0 — Scaffolding / project foundation ✅ DONE (2026-09-24)
**Done:** the anti-drift documentation set that anchors every future session —
- `CLAUDE.md` (auto-loaded orientation: scoping principle, 10 load-bearing invariants, working agreement, stack, delivery surfaces).
- `docs/DESIGN.md` (canonical: components↔packages, seams/interfaces, staged safety funnel, API + UI surfaces, build plan, non-goals).
- `docs/TEST_PLAN.md` (the no-hardware testing strategy: L1 synthetic / L2 sim / L3 sim-interventions / L4 fleet+shadow+shift; acceptance bars; regression discipline).
- `docs/PROJECT_STRUCTURE.md` (repo layout + ownership rules).
- `docs/ROADMAP.md` (M0–M4 + sequencing + risks).
- `docs/decisions/` (ADRs 0001–0009 — the load-bearing decisions + rejected alternatives).
- `README.md`, `pyproject.toml` (dependency-light core + extras), `.claude/settings.json` (Stop→pytest hook).

**Decisions locked (this session):**
- **New standalone repo** (not a monorepo track) — ADR 0001.
- **Port proven abstractions** from the text `aprntc` repo (gate/lineage/fusion/tenancy/web) — ADR 0002.
- Stack: Python 3.11 · ROS 2 Jazzy · MuJoCo(MJX)→Isaac · LeRobot · Postgres · MCAP/rerun · FastAPI · React.

**Verified:** N/A (docs only). No code yet — next stage writes the first tests.

**Next:** **M0 spike** — `scripts/spike_child_vs_parent.py`: LeRobot base policy on one LIBERO/MuJoCo
task → collect rollouts → label success → fine-tune child → eval child vs parent in sim. Prove the
premise before building the ops layer. (ROADMAP M0; TEST_PLAN L2.) No net-new framework code.

---

<!-- TEMPLATE for each future stage — copy, fill, keep the history:

## <Milestone/Stage> — <name> ✅ DONE (YYYY-MM-DD)
**Done:** <what was built, by module/file>
**Verified:** <which acceptance-bar tests pass; sim/synthetic; N tests total>
**Live findings:** <anything discovered — vendor quirks, sim-to-real notes, gotchas> (or "none — offline stage")
**Next:** <the next milestone/stage>
-->
