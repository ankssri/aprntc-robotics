# Framework-agnostic policy production — design (PROPOSED · M1+)

> Status: **proposed design, not built.** Only the M0 LeRobot command path exists today. This doc
> captures the decision so it lives with the code. Visual version: `docs/solution-design.html` §H–J.
> Extends `docs/DESIGN.md` §4 (seams) and §5 (funnel), and ADR 0008 (OSS behind seams).

## The risk it addresses
The champion (parent) policy may be built in any stack — π0/openpi, NVIDIA GR00T/Isaac Lab, LeRobot,
or proprietary. If aprntc **forced every child to be retrained in one framework (e.g. LeRobot)**, it
could **downgrade the model class** and produce a **false "worse" verdict** — the child would lose on
capability, not because the improvement loop failed. Two failure modes:
1. **Training downgrade** — child trained in a weaker framework/architecture than the parent.
2. **Eval bias** — evaluation that uses framework-specific machinery gives one policy a home field.

This would corrupt the gate — and the gate is the product. So the loop must be framework-agnostic.

## The fix — split the seam in two, never downgrade

| Seam | Job | Rule |
|---|---|---|
| `TrainingBackend` | Produce the child — **pluggable**; LeRobot is one adapter | default = **fine-tune the parent in its OWN framework** (capacity ≥ parent) |
| `PolicyProvider` + `EvalRuntime` | Run & score both policies — **framework-neutral**, one shared `SimEnv` | inference via **ONNX / served endpoint** only — no framework internals, no home-field advantage |

- **Never downgrade (invariant 8b):** the safest child is the parent's own weights, continued-trained
  on the corrective data, in the parent's own stack. Starting from the parent guarantees the child
  cannot be structurally weaker. This generalizes M0's `--resume from parent` to any framework.
- **Neutral eval:** both policies are wrapped as `PolicyProvider.act(obs) -> action` (ONNX Runtime /
  TorchScript / served HTTP·gRPC). The eval loop and `SimEnv` never touch framework internals.
- **Gate guardrails (added to the funnel, §D / DESIGN §5):**
  - `no-downgrade` pre-check: candidate framework/model-class/capacity must be ≥ parent's, else the
    comparison is flagged **not apples-to-apples** and blocked from auto-conclusions.
  - parity check: a *broad* (not narrow) regression ⇒ "suspected training regression", not a real loss.

## Integration model — register once, aprntc invokes automatically
The customer wraps their existing trainer to accept **3 standard inputs** (parent checkpoint, curated
dataset, output URI) and registers *how* to call it. aprntc supplies the *what* and *when*, runs it on
the customer's compute, captures the checkpoint, and records lineage. **aprntc never needs the
framework installed.**

```python
class TrainingBackend(Protocol):                         # produce the child
    def train(self, parent: CheckpointRef, dataset: DatasetRef,
              out: URI, cfg: dict) -> CheckpointRef: ...

class PolicyProvider(Protocol):                          # run for eval (framework-blind)
    def act(self, obs) -> Action: ...                    # via ONNX / served endpoint
```

Adapter kinds (thin → thick):

| Adapter kind | Customer provides | Runs on |
|---|---|---|
| `command` | a command + arg contract (exactly what M0 does with `lerobot-train`) | their compute (SSH / HF Jobs / K8s / cloud batch) |
| `container` | a Docker image + entrypoint | their container runtime |
| `webhook` | an endpoint aprntc POSTs a train-request to; returns a checkpoint URI | their training service |
| `python` | a `TrainingBackend` subclass (SDK) | in-process |

**Mental model:** aprntc knows *when* to train, *what* to train on, and *where the result goes*; the
customer says *how* (their command, their compute). aprntc fills the blanks and pulls the trigger;
their pipeline does the training. M0 already proves this with the `command` adapter (LeRobot on HF Jobs).

### Example — an Isaac Lab customer
Customer wraps their trainer once:
```
train_child_isaac.py --resume-from <parent> --dataset <data> --output <out>   # their code, their GPU
```
and registers a `command` adapter (`run_on: ssh://gpu-box-01`). Each generation aprntc renders and
runs it with concrete values, reads back `<out>/checkpoints/best.pt`, records lineage, and hands the
child to the neutral eval + gate.

## Built-in templates (make onboarding trivial)
aprntc ships ready-made adapter templates so users pick a stack instead of writing integration.

| Framework | Train command template (aprntc fills `{{…}}`) | Inference | Status |
|---|---|---|---|
| LeRobot | `lerobot-train --resume {{parent}} --dataset.repo_id {{data}} --output_dir {{out}}` | `lerobot-eval` / ONNX | **reference — from M0** |
| π0 (openpi) | `python openpi/scripts/train.py --resume {{parent}} --data {{data}} --out {{out}}` | openpi serve / ONNX | proposed |
| Isaac Lab | `python train_child_isaac.py --resume-from {{parent}} --dataset {{data}} --output {{out}}` | Isaac / ONNX | proposed |
| Custom | your `command` / `webhook` / `python` adapter | your ONNX / endpoint | proposed |

Web UI: a plain-language **"Set up your model"** screen backs these — the user picks their framework,
points at their robot's current model file and where to train, and runs a trial round. The UI speaks
the user's words (no aprntc vocabulary needed); the precise internal terms (parent checkpoint URI,
`run_on` compute target, `distill/`-curated dataset) stay in the config/API/SDK for engineers.
(Mock in `docs/solution-design.html` §I.)

## Implementation plan
| Phase | Deliverable | Status | Milestone |
|---|---|---|---|
| 0 | Hardcoded LeRobot command path proves the `command`-adapter pattern | **built** | M0 |
| 1 | Define `TrainingBackend` + `PolicyProvider` Protocols; command-adapter runner; refactor M0 into the LeRobot adapter (reference) | proposed | M1 |
| 2 | Framework-neutral eval (ONNX/served); `no-downgrade` gate check; lineage records framework + capacity | proposed | M1 |
| 3 | Built-in templates: LeRobot (ref), π0/openpi, Isaac; BYO `webhook`/`python` adapters | proposed | M1–M2 |
| 4 | Web UI "Connect your policy" picker + config; orchestrator wiring (Prefect) | proposed | M2–M3 |
