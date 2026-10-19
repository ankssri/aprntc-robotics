# M0 RUNBOOK — run the child-vs-parent spike on Hugging Face Jobs (no local GPU)

> Companion to `docs/M0_SPIKE.md`. That doc says *what* M0 proves and *why*; this one is the exact
> button-pushing to run it on rented cloud GPUs from a laptop.

## Why it's shaped this way
LeRobot 0.6.2 can send **training** to HF Jobs (`--job.target`) but **not evaluation**. Since a
laptop has no GPU, the reliable design is to run the **whole loop on one GPU**: train the weak
parent, train the child, evaluate both, upload the two `eval_info.json` files. Then you score
locally with our unit-tested gate — no GPU needed for scoring. One cloud job, one local command.

```
 laptop:  hf jobs run ───────────────►  ONE GPU job (huggingface/lerobot-gpu):
                                          train parent → train child → eval both → upload evals
 laptop:  hf download + --score-from ◄──  eval_info.json ×2  →  tested gate  →  PASS/FAIL verdict
```

## Prerequisites (once)
- **Billing on** (HF Jobs needs a positive credit balance): PRO plan or a payment method.
  See <https://huggingface.co/docs/hub/jobs-pricing>.
- **Write token** created and logged in: `.venv/bin/hf auth login` (you're user `anksri`).
- **Project env ready**: the `.venv` here (Python 3.12, LeRobot 0.6.2). Nothing else to install.

Check available GPUs + live pricing anytime:
```bash
.venv/bin/hf jobs hardware
```

---

## Step A — set your run parameters
Pick ONE config block. Edit the values, then paste the block into your shell.

**Smoke test (do this FIRST — ~10-15 min, ~US$0.50, proves the pipeline end to end):**
```bash
export HF_TOKEN=hf_xxx_your_write_token   # the token you created (needed so the job can upload)
FLAVOR=l4x1        # cheapest 24GB GPU; fits diffusion
STEPS=200          # tiny — just to exercise the loop, NOT to win
PARENT=5; CHILD=30; EVAL=6; SEED=0
RESULTS_REPO=anksri/m0-pusht-smoke
```

**Real run (after smoke passes — hours, ~US$10-30 per seed):**
```bash
export HF_TOKEN=hf_xxx_your_write_token
FLAVOR=l4x1        # or a10g-large for more speed/cost
STEPS=10000
PARENT=20; CHILD=200; EVAL=50; SEED=0
RESULTS_REPO=anksri/m0-pusht-s0
```

## Step B — launch the one cloud job
Paste this verbatim after Step A (it uses the variables you just set):
```bash
.venv/bin/hf jobs run \
  --flavor "$FLAVOR" \
  --timeout 8h \
  --secrets HF_TOKEN \
  huggingface/lerobot-gpu:latest \
  bash -c '
set -euo pipefail
echo ">>> install PushT sim env into the image venv (needed for eval), then verify BEFORE training"
uv pip install --python /lerobot/.venv/bin/python -q gym-pusht
python -c "import gym_pusht; print(\"gym_pusht import OK\")"
EP_PARENT=$(python3 -c "print(\"[\"+\",\".join(map(str,range('"$PARENT"')))+\"]\")")
EP_CHILD=$(python3 -c "print(\"[\"+\",\".join(map(str,range('"$CHILD"')))+\"]\")")

echo ">>> train PARENT ('"$PARENT"' demos)"
lerobot-train --policy.type=diffusion --dataset.repo_id=lerobot/pusht \
  --dataset.episodes=$EP_PARENT --output_dir=/tmp/parent \
  --seed='"$SEED"' --steps='"$STEPS"' --save_freq='"$STEPS"' \
  --policy.push_to_hub=false --policy.device=cuda

echo ">>> train CHILD ('"$CHILD"' demos)"
lerobot-train --policy.type=diffusion --dataset.repo_id=lerobot/pusht \
  --dataset.episodes=$EP_CHILD --output_dir=/tmp/child \
  --seed='"$SEED"' --steps='"$STEPS"' --save_freq='"$STEPS"' \
  --policy.push_to_hub=false --policy.device=cuda

PCK=$(ls -d /tmp/parent/checkpoints/*/pretrained_model | sort | tail -1)
CCK=$(ls -d /tmp/child/checkpoints/*/pretrained_model | sort | tail -1)

echo ">>> eval PARENT"
lerobot-eval --policy.path=$PCK --env.type=pusht --eval.n_episodes='"$EVAL"' \
  --eval.batch_size=10 --eval.use_async_envs=false \
  --seed='"$SEED"' --output_dir=/tmp/parent_eval --policy.device=cuda
echo ">>> eval CHILD"
lerobot-eval --policy.path=$CCK --env.type=pusht --eval.n_episodes='"$EVAL"' \
  --eval.batch_size=10 --eval.use_async_envs=false \
  --seed='"$SEED"' --output_dir=/tmp/child_eval --policy.device=cuda

echo ">>> upload eval results to '"$RESULTS_REPO"'"
hf upload '"$RESULTS_REPO"' /tmp/parent_eval/eval_info.json parent_eval/eval_info.json --repo-type dataset
hf upload '"$RESULTS_REPO"' /tmp/child_eval/eval_info.json  child_eval/eval_info.json  --repo-type dataset
echo "M0_JOB_DONE"
'
```
The job streams its logs to your terminal. `lerobot-eval` prints each policy's `pc_success`, so you
get a preview before it finishes. Wait for `M0_JOB_DONE`.

## Step C — score locally with the tested gate (no GPU)
```bash
.venv/bin/hf download "$RESULTS_REPO" --repo-type dataset --local-dir data/m0/$RESULTS_REPO
.venv/bin/python scripts/spike_child_vs_parent.py \
  --score-from data/m0/$RESULTS_REPO \
  --parent-demos "$PARENT" --child-demos "$CHILD" --seed "$SEED"
```
Prints: parent vs child success, win-rate + Wilson 95% CI, and **PASS/FAIL**.

## Step D — reproduce (real run only)
Re-run Steps A–C with `SEED=1` (and `RESULTS_REPO=anksri/m0-pusht-s1`). The M0 acceptance bar needs
child > parent with **CI-low > 50%** on **≥2 seeds**.

---

## First-run gotchas to watch (I couldn't test these blind — the cheap smoke run flushes them out)
- **Checkpoint path**: the `ls .../checkpoints/*/pretrained_model` glob picks the saved checkpoint;
  if training saved it elsewhere, the job log will show the real path — adjust `PCK`/`CCK`.
- **`hf upload` auto-creates** the dataset repo if missing; if it complains, run
  `.venv/bin/hf repo create "$RESULTS_REPO" --repo-type dataset -y` locally first.
- **`--secrets HF_TOKEN`** reads `HF_TOKEN` from your shell — make sure you `export`ed it in Step A.
- **Cost control**: `--timeout 8h` caps the job; a hung job still bills while running, so watch the
  first smoke run. List/cancel jobs with `.venv/bin/hf jobs ps` and `.venv/bin/hf jobs cancel <id>`.

## Cheaper/faster variant
Swap `--policy.type=diffusion` → `--policy.type=act` in BOTH train lines (ACT is lighter, ~half the
time). Keep everything else identical. The M0 premise (child beats parent) is policy-agnostic.
