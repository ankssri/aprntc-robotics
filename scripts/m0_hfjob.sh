#!/usr/bin/env bash
# M0 smoke/real job body — the commands that run INSIDE one Hugging Face Jobs GPU container
# (image: huggingface/lerobot-gpu:latest). Launched by docs/M0_RUNBOOK.md via `hf jobs run`.
#
# This is the CORRECTED version (all the LeRobot 0.6.2 gotchas resolved — see docs/STATUS.md):
#   * gym-pusht is not in the training image → install it into the image venv and verify first
#   * diffusion policy has no scheduler_decay_steps flag → omitted
#   * train locally (no --job.target); we only need the checkpoint for eval → --policy.push_to_hub=false
#   * eval async workers don't re-import gym_pusht → --eval.use_async_envs=false
#   * eval schema is per_task[].metrics.successes (parsed by scripts/spike_child_vs_parent.py --score-from)
#
# Env vars expected (set by the runbook before `hf jobs run`): PARENT CHILD EVAL SEED STEPS RESULTS_REPO
set -euo pipefail

echo ">>> install PushT sim env, then verify BEFORE training"
uv pip install --python /lerobot/.venv/bin/python -q gym-pusht
python -c "import gym_pusht; print('gym_pusht import OK')"

EP_PARENT=$(python3 -c "print('['+','.join(map(str,range(${PARENT})))+']')")
EP_CHILD=$(python3 -c "print('['+','.join(map(str,range(${CHILD})))+']')")

echo ">>> train PARENT (${PARENT} demos)"
lerobot-train --policy.type=diffusion --dataset.repo_id=lerobot/pusht \
  --dataset.episodes=$EP_PARENT --output_dir=/tmp/parent \
  --seed="${SEED}" --steps="${STEPS}" --save_freq="${STEPS}" \
  --policy.push_to_hub=false --policy.device=cuda

echo ">>> train CHILD (${CHILD} demos)"
lerobot-train --policy.type=diffusion --dataset.repo_id=lerobot/pusht \
  --dataset.episodes=$EP_CHILD --output_dir=/tmp/child \
  --seed="${SEED}" --steps="${STEPS}" --save_freq="${STEPS}" \
  --policy.push_to_hub=false --policy.device=cuda

PCK=$(ls -d /tmp/parent/checkpoints/*/pretrained_model | sort | tail -1)
CCK=$(ls -d /tmp/child/checkpoints/*/pretrained_model | sort | tail -1)

echo ">>> eval PARENT"
lerobot-eval --policy.path=$PCK --env.type=pusht --eval.n_episodes="${EVAL}" \
  --eval.batch_size=10 --eval.use_async_envs=false \
  --seed="${SEED}" --output_dir=/tmp/parent_eval --policy.device=cuda
echo ">>> eval CHILD"
lerobot-eval --policy.path=$CCK --env.type=pusht --eval.n_episodes="${EVAL}" \
  --eval.batch_size=10 --eval.use_async_envs=false \
  --seed="${SEED}" --output_dir=/tmp/child_eval --policy.device=cuda

echo ">>> upload eval results to ${RESULTS_REPO}"
hf upload "${RESULTS_REPO}" /tmp/parent_eval/eval_info.json parent_eval/eval_info.json --repo-type dataset
hf upload "${RESULTS_REPO}" /tmp/child_eval/eval_info.json  child_eval/eval_info.json  --repo-type dataset
echo "M0_JOB_DONE"
