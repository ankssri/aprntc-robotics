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

## M0 — spike 🟡 IN PROGRESS (2026-09-26) — seed 0 PASS (2026-11-30), seed 1 pending
**Done:**
- `src/aprntc_robotics/gate/stats.py` — Wilson score interval + paired win-rate (the one M0 keeper). Stdlib-only, substrate-agnostic (ADR 0002).
- `scripts/spike_child_vs_parent.py` — runs the whole honest loop (train parent + train child + eval both + gate) on ONE GPU; modes: default (real, needs GPU), `--print-commands` (rehearse, no spend), `--dry-run` (synthetic wiring check), `--score-from DIR` (score eval JSONs with the tested gate, no GPU).
- `docs/M0_RUNBOOK.md` + `scripts/m0_hfjob.sh` — run the spike on **Hugging Face Jobs** (managed GPUs, `hf jobs run huggingface/lerobot-gpu:latest`) from a laptop, no local GPU. LeRobot 0.6.2 can dispatch training to Jobs but NOT eval, so the whole loop runs in one GPU job; scoring is local via `--score-from`.
- Design added: `docs/FRAMEWORK_AGNOSTIC.md` + `docs/solution-design.html` (framework-agnostic policy production, PROPOSED M1+).

**Verified:** full suite **16 tests green** (Python 3.12). **Smoke run on HF Jobs** (l4x1, 200 steps, 6 eval eps, seed 0) completed end-to-end: parent 0% / child 0% → tie → **FAIL as expected** (both undertrained; proves the pipeline train→eval→upload→download→score works).

**Live findings (LeRobot 0.6.2 on HF Jobs — all fixed in the runbook/script):**
- lerobot 0.6.2 needs **Python 3.12** (0.4.4 on PyPI lacks `--job.target`).
- `hf jobs run … bash -lc` → the `-l` collides with hf's `--label`; use **`bash -c`**.
- diffusion policy has **no `scheduler_decay_steps`** flag → omit it.
- train locally-only → **`--policy.push_to_hub=false`** (else it demands a repo_id).
- training image lacks the sim env → **`uv pip install --python /lerobot/.venv/bin/python gym-pusht`** and verify import before training.
- eval async workers don't re-import gym_pusht → **`--eval.use_async_envs=false`**.
- eval schema is **`per_task[].metrics.successes`** (not `per_episode`) — parser handles both.

**Real run 1 (2026-09-26, HF Jobs l4x1, 10k steps, 20 vs 200 demos, 50 eval seeds, seed 0):**
parent **0%** (0/50) · child **2%** (1/50) · win-rate 51% [37.6%, 64.3%] · W/L/T 1/0/49 → **FAIL**.
*Finding:* not a loop failure — **both policies undertrained**, so no headroom (the mirror of the M0 doc's
"parent too strong" trap: here the child is too weak). Diffusion Policy on PushT needs far more than 10k
steps (canonical `diffusion_pusht` ≈ 200k); 10k = ~3 epochs for the child → it never became competent, so
its 200-demo advantage can't show. Against a 0% parent the child only needs ~30–40% to clear the gate.

**Real run 2 (2026-09-27, HF Jobs l4x1, 50k steps, 20 vs 200 demos, 50 eval seeds, seed 0 → `anksri/m0-pusht-s0`):**
parent **0%** (0/50) · child **18%** (9/50) · win-rate 59% [45.2%, 71.5%] · **W/L/T 9/0/41** → **FAIL (barely)**.
*Finding:* directionally strong — child fixed **9** parent failures, **0** regressions; clear trend 2%→18%
as steps went 10k→50k. Not yet a statistical PASS because the CI lower bound (45.2%) is just under 50%:
**41/50 scenarios are still both-fail ties** (child only 18% competent), which drags the win-rate toward
0.5. On *decided* scenarios the child is 9–0. Diffusion/PushT converges ~200k steps; 50k isn't enough yet.

**150k attempt 1 (2026-10-20, single job, 150k steps both models):** stopped by the job time limit after
~12 h at ~83% of the child's training. Nothing survived — the single-job script uploads only at the end.
*Fix:* staged jobs (`scripts/m0_stage.sh`, branch `feat/m0-staged-jobs`) that push checkpoints to the Hub
and can resume. See `docs/M0_RUNBOOK.md` → "Long runs".

**Real run 3 (2026-11-29 → 30, HF Jobs l4x1 job `6b0c1edc54072e8b7170574c`, 150k steps both models, 20 vs 200
demos, 50 eval seeds, seed 0 → `anksri/m0-pusht-s0-150k`):** single job with a longer time limit; ~13 h total
(~400 steps/min ≈ 6.4 steps/s per model, ~2 min eval each).
parent **4%** (2/50) · child **40%** (20/50) · win-rate **68.0% [54.2%, 79.2%]** · **W/L/T 20/2/28** → **PASS** ✅.
*Finding:* the child crossed the ~40% competence the run-2 analysis predicted, ties flipped to wins, and
CI-low cleared 50% with margin. Trend over steps (child): 2% → 18% → 40% at 10k → 50k → 150k. The parent is
no longer pinned at 0% (4% at 150k), but stays data-starved — ~20k steps is still enough for it in
staged runs, since 0/50 → 2/50 barely moves the gate.

**Next:** reproduce at **seed 1** (M0 bar = PASS on ≥2 seeds) using the staged jobs: parent 20k steps and
child 150k steps in parallel (~7 h wall clock), then the eval stage. Record the result here; if it passes,
M0 is ✅ and M1 begins.

---

<!-- TEMPLATE for each future stage — copy, fill, keep the history:

## <Milestone/Stage> — <name> ✅ DONE (YYYY-MM-DD)
**Done:** <what was built, by module/file>
**Verified:** <which acceptance-bar tests pass; sim/synthetic; N tests total>
**Live findings:** <anything discovered — vendor quirks, sim-to-real notes, gotchas> (or "none — offline stage")
**Next:** <the next milestone/stage>
-->
