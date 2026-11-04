#!/usr/bin/env bash
# M0 experiment, split into separate Hugging Face Jobs ("stages") so that a long run can't lose
# everything if it is stopped. Runs INSIDE the huggingface/lerobot-gpu:latest container.
#
#   STAGE=train  Train ONE model and upload a copy to your Hugging Face account every SAVE_FREQ
#                steps (LeRobot's --save_checkpoint_to_hub). If the job stops, re-run it with
#                RESUME=1 to continue from the last uploaded copy instead of starting over.
#                Needs: DEMOS STEPS SAVE_FREQ MODEL_REPO   (optional: SEED, default 0)
#                Resume: RESUME=1 MODEL_REPO               (optional: STEPS to train further)
#
#   STAGE=eval   Download the current model and every saved copy of the candidate, test each one
#                on the same EVAL scenarios, and upload the results. The top-level folders hold the
#                final comparison; curve/<step>/ holds one comparison per saved candidate copy.
#                Needs: PARENT_REPO CHILD_REPO EVAL RESULTS_REPO   (optional: SEED, default 0)
#
# Launch with `hf jobs run ... -e STAGE=train -e ... huggingface/lerobot-gpu:latest bash -c "$(cat scripts/m0_stage.sh)"`
# (see docs/M0_RUNBOOK.md). Score results on your own computer with
# `scripts/spike_child_vs_parent.py --score-from <downloaded folder>`.
set -euo pipefail
: "${STAGE:?set STAGE=train or STAGE=eval}"
SEED="${SEED:-0}"

if [ "$STAGE" = "train" ]; then
  : "${MODEL_REPO:?set MODEL_REPO=<your-hf-username>/<repo-name>}"
  if [ "${RESUME:-0}" = "1" ]; then
    echo ">>> resume: continue from the latest copy saved in ${MODEL_REPO}"
    EXTRA=()
    if [ -n "${STEPS:-}" ]; then EXTRA+=("--steps=${STEPS}"); fi
    lerobot-train --resume=true --config_path="${MODEL_REPO}" --output_dir=/tmp/train ${EXTRA[@]+"${EXTRA[@]}"}
  else
    : "${DEMOS:?}" "${STEPS:?}" "${SAVE_FREQ:?}"
    EPISODES=$(python3 -c "print('['+','.join(map(str,range(${DEMOS})))+']')")
    echo ">>> train on ${DEMOS} demos for ${STEPS} steps; upload a copy to ${MODEL_REPO} every ${SAVE_FREQ} steps"
    lerobot-train --policy.type=diffusion --dataset.repo_id=lerobot/pusht \
      --dataset.episodes="${EPISODES}" --output_dir=/tmp/train \
      --seed="${SEED}" --steps="${STEPS}" --save_freq="${SAVE_FREQ}" \
      --policy.repo_id="${MODEL_REPO}" --policy.private=true \
      --save_checkpoint_to_hub=true --policy.device=cuda
  fi
  echo "M0_TRAIN_DONE"

elif [ "$STAGE" = "eval" ]; then
  : "${PARENT_REPO:?}" "${CHILD_REPO:?}" "${EVAL:?}" "${RESULTS_REPO:?}"

  echo ">>> install the PushT simulator, then check it loads"
  uv pip install --python /lerobot/.venv/bin/python -q gym-pusht
  python -c "import gym_pusht; print('gym_pusht import OK')"

  echo ">>> download the saved models (weights only, not training state)"
  hf download "${PARENT_REPO}" --include "checkpoints/*/pretrained_model/*" --local-dir /tmp/parent_repo
  hf download "${CHILD_REPO}"  --include "checkpoints/*/pretrained_model/*" --local-dir /tmp/child_repo

  run_eval() {
    lerobot-eval --policy.path="$1" --env.type=pusht --eval.n_episodes="${EVAL}" \
      --eval.batch_size=10 --eval.use_async_envs=false \
      --seed="${SEED}" --output_dir="$2" --policy.device=cuda
  }

  PARENT_CKPT=$(ls -d /tmp/parent_repo/checkpoints/*/pretrained_model | sort | tail -1)
  echo ">>> test the current model: ${PARENT_CKPT}"
  run_eval "${PARENT_CKPT}" /tmp/parent_eval

  LAST=""
  for CKPT in $(ls -d /tmp/child_repo/checkpoints/*/pretrained_model | sort); do
    STEP=$(basename "$(dirname "${CKPT}")")
    echo ">>> test the candidate saved at step ${STEP}"
    run_eval "${CKPT}" "/tmp/child_eval_${STEP}"
    mkdir -p "/tmp/results/curve/${STEP}/parent_eval" "/tmp/results/curve/${STEP}/child_eval"
    cp /tmp/parent_eval/eval_info.json "/tmp/results/curve/${STEP}/parent_eval/"
    cp "/tmp/child_eval_${STEP}/eval_info.json" "/tmp/results/curve/${STEP}/child_eval/"
    LAST="${STEP}"
  done
  : "${LAST:?no candidate checkpoints found in ${CHILD_REPO}}"

  mkdir -p /tmp/results/parent_eval /tmp/results/child_eval
  cp /tmp/parent_eval/eval_info.json /tmp/results/parent_eval/
  cp "/tmp/results/curve/${LAST}/child_eval/eval_info.json" /tmp/results/child_eval/

  echo ">>> upload results to ${RESULTS_REPO}"
  hf upload "${RESULTS_REPO}" /tmp/results . --repo-type dataset
  echo "M0_EVAL_DONE"

else
  echo "Unknown STAGE='${STAGE}' (expected train or eval)" >&2
  exit 2
fi
