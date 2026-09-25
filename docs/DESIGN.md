# DESIGN — aprntc-robotics (canonical)

> The source of truth for **what** we build and **why**. Terse and high-signal. When code and this
> doc disagree, one of them is a bug — reconcile before proceeding. Companion: `TEST_PLAN.md`,
> `PROJECT_STRUCTURE.md`, `decisions/` (ADRs).

## 1. Problem & thesis
Production robot policies don't safely improve from deployment on their own; the industry's "data
flywheel / learning while deploying" is real but **bespoke, in-house, and closed**. The models, data
engine, training, and sim-eval are increasingly **open** (LeRobot v0.6, π0, Isaac). **The gap — and
our product — is the open, safe *ops layer*:** observe deployment (incl. interventions) → label →
distill a candidate policy → evaluate through a staged safety funnel → promote/rollback across a
fleet, with lineage. See the Robotics Track brief for the full market analysis.

## 2. Core concepts
- **Parent** — the policy currently serving (per robot / fleet). Versioned, immutable artifact (weights/config + metadata hash).
- **Child / candidate** — a policy distilled/fine-tuned from the parent's experience. Never serves users until promoted.
- **Episode** — one task attempt: observations (by reference), action steps, tool/skill calls,
  **interventions**, outcome, safety events, telemetry. Atomic unit of learning. (See ADR 0009.)
- **Intervention** — a human takeover / teleop correction / e-stop. The **anchor** label.
- **Reward / trust score** — fused `(reward, confidence)` from interventions (dominant) + success/collision scorers + reward-model/judge (weak prior).
- **Promotion** — gated swap of child for parent, per staged funnel, with rollback pointer.
- **Generation / lineage** — G0 → G1 → … per agent/embodiment; DAG of experiments, linear promoted path; records decisions + rollback pointers, fleet-aware.
- **Shadow mode** — challenger runs on the same live inputs, **ghost outputs only, never actuates**; measures divergence + would-be interventions.

## 3. Architecture (components ↔ package)
Data flow: `robot/sim → PARENT (serves, unchanged) → Tap (async, fail-open) → Episode Store (+ interventions, + outcomes) → Labeler (fusion, interventions anchor) → Distiller (mine failures/interventions → curate set → LeRobot fine-tune/imitation → candidate child) → Sim eval + Shadow runner → Promotion Gate (staged funnel + safety + Wilson-CI win-rate + human) → promote/rollback → Lineage → next child`.

| Component | Package | Net-new vs. reused (ADR 0002) |
|---|---|---|
| Config | `config.py` | port pattern |
| Episode schema + store + MCAP | `episode/` | fresh (robot schema, ADR 0009) |
| Tap (ROS 2 + LeRobot-rollout collectors + intervention detector) | `tap/` | fresh; **async fail-open** (invariant 6) |
| Labeler / fusion / scorers / reward-model / drift | `label/` | **port** fusion (Wilson/weights) + fresh scorers |
| Sim harness (`SimEnv` seam + MuJoCo/Isaac/LIBERO/Meta-World + scripted-oracle intervention + domain-randomization) | `sim/` | fresh |
| Policy seam (`PolicyProvider`: LeRobot/ONNX parent+child) | `policy/` | fresh |
| Distiller (failure/intervention mining → training-set curation → LeRobot training → candidate) | `distill/` | fresh (training via LeRobot) |
| **Shadow runner** (ghost outputs, never actuates) | `shadow/` | **fresh — net-new #6** |
| **Promotion gate** (staged funnel + zero-tolerance safety + win-rate + auto-rollback) | `gate/` | **port** Wilson CI + fresh funnel — net-new #7 |
| **Lineage** (fleet + decision, per-embodiment) | `lineage/` | **port** + extend — net-new #8 |
| Fleet (multi-robot aggregation + shared replay) | `fleet/` | port + extend |
| **Orchestrator** (safety-aware loop controller/scheduler) | `orchestrate/` | fresh — net-new #9 |
| Serving (policy registry + artifact/config-fetch API) | `serving/` | **port** |
| Tenancy / auth / ops | `tenancy/` `auth/` `ops/` | **port** |
| Web (FastAPI API + serves UI) | `web/` + `web/` (React) | **port** scaffolding, fresh screens |
| Demos (MuJoCo pick-place reference loop) | `demos/` | fresh |

**Effort concentrates in the net-new core:** `gate/` (#7), `shadow/` (#6), `lineage/` fleet parts (#8),
`label/` fusion+drift (#3), `orchestrate/` (#9). Everything else is glue over OSS or a port.

## 4. Key interfaces (provider-agnostic seams)
```python
class SimEnv(Protocol):
    def reset(self, seed) -> Obs: ...
    def step(self, action) -> tuple[Obs, Reward, Done, Info]: ...   # Info carries safety events
    def scripted_intervention(self, obs) -> Action | None: ...      # oracle proxy for teleop (M0/M1)

class PolicyProvider(Protocol):        # wraps a LeRobot/ONNX policy
    def act(self, obs) -> Action: ...
    def artifact_hash(self) -> str: ...

class EpisodeStore(Protocol):
    def put_episode(self, ep) -> EpisodeId: ...            # scrub-at-ingest
    def attach_intervention(self, ep_id, iv) -> None: ...
    def attach_outcome(self, ep_id, oc) -> None: ...
    def query(self, filter) -> Iterable[Episode]: ...
    def delete_by_subject(self, subject_id) -> int: ...    # privacy

class Labeler(Protocol):
    def fuse(self, ep_id) -> tuple[float, float]: ...      # (reward, confidence); interventions anchor

class Distiller(Protocol):
    def mine(self, episodes) -> TrainingSet: ...           # failures + intervention corrections
    def produce_candidate(self, parent, training_set) -> PolicyArtifact: ...  # via TrainingBackend

class TrainingBackend(Protocol):       # framework-agnostic child production (PROPOSED M1+; docs/FRAMEWORK_AGNOSTIC.md)
    def train(self, parent, dataset, out, cfg) -> PolicyArtifact: ...
    # adapters: LeRobot / π0(openpi) / Isaac / command|container|webhook|python (BYO).
    # DEFAULT = fine-tune the parent in its OWN framework — never downgrade (invariant 8b).

class ShadowRunner(Protocol):
    def observe(self, obs, parent_action) -> None: ...     # ghost child action; NEVER actuates
    def report(self) -> ShadowReport: ...                  # divergence + would-be interventions

class PromotionGate(Protocol):
    def evaluate(self, child, parent, suite) -> GateReport: ...   # staged funnel
    def decision(self, report, policy) -> Literal["promote","reject","review"]: ...

class LineageRegistry(Protocol):
    def register(self, artifact, parent_hash, provenance, eval) -> GenerationId: ...
    def promote(self, gen) -> None: ...   # + rollback pointer, fleet-aware
    def rollback(self, to_gen) -> None: ...
```
`PolicyArtifact = {weights_or_config_ref, base_model, embodiment, decoding/params, hash}` — content-addressed.

## 5. The staged safety funnel (the acceptance bar) — see TEST_PLAN §Acceptance
A candidate is promoted ONLY if it clears ALL, in order:
0. **No-downgrade pre-check** *(PROPOSED, framework-agnostic — docs/FRAMEWORK_AGNOSTIC.md)* — candidate framework/model-class/capacity ≥ parent's, else flagged **not apples-to-apples**; plus a broad-regression parity check. Prevents a weaker retraining stack from faking a verdict.
1. **Sim eval** — child vs parent on frozen scenarios + **safety/collision regression set (zero-tolerance)**. Win-rate with Wilson CI.
2. **Hardware-in-the-loop** (when hardware exists) — real compute + rig, no people near.
3. **Shadow mode** — ghost outputs on live-ish traffic; divergence + would-be-intervention rate.
4. **Supervised canary** — actuates on a few robots, human on e-stop, constrained envelope.
5. **Gradual fleet rollout** — staged %, **auto-rollback** on any safety-metric regression.
**North-star gate:** intervention rate strictly ↓ · collisions/near-misses = 0 · zero regression on the safety suite · within latency/energy guardrails · human sign-off. (Tiers 1 + 3 + 5 run in sim with no hardware; see TEST_PLAN.)

## 6. Delivery surfaces
- **Web UI** (`web/`): screens — Fleet/Overview · Episodes (+ intervention playback) · Candidates/Runs · **Promotion Gate** (staged evidence + Promote/Rollback) · Lineage · Shadow report · **Try in sim** (run a policy in sim from the browser).
- **API + client SDK** (`serving/`, `web/`): `POST /api/policies/{id}/register` · `POST /api/episodes` (ingest) · `POST /api/episodes/{id}/intervention` · `POST /api/eval` (trigger) · `GET /api/gate/{run}` · `GET /api/policies/{id}/active` (artifact fetch) · `POST /api/policies/{id}/promote|rollback` · `GET /api/fleet`. Tenant-scoped (ported tenancy).

## 7. Build plan (milestones) — detail in ROADMAP.md
- **M0** de-risk spike (sim, zero net-new): does child-beat-parent even work on our stack?
- **M1** MVP closed loop in sim: tap → store → label(+scripted-oracle interventions) → distill → **sim gate (safety + win-rate)** → promote/rollback + lineage + minimal web UI + API.
- **M2** shadow runner (#6) in sim.
- **M3** full staged funnel + **real teleop interventions** (needs 1 arm, e.g. SO-101) + auto-rollback.
- **M4** fleet aggregation + open-source release (ROS 2 pkgs, Apache-2.0, safety disclaimer, demo).

## 8. Non-goals (Phase 1)
Fine-tuning the low-level controller · training foundation models (reuse LeRobot/π0) · full observability/tracing product · sync in-the-loop assist · fully autonomous promotion. See ADR 0007.
