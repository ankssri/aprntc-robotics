# scripts

Runnable demos / operational entrypoints (filled in as milestones land):
- `spike_child_vs_parent.py`  — M0: weak parent vs child (LeRobot/PushT, trained+eval'd on HF Jobs GPUs)
  → paired Wilson-CI win-rate. `--print-commands` rehearses (no spend); `--dry-run` self-checks wiring (no account).
- `demo_sim_loop.py`          — M1: observe → label → distill → gate → promote/rollback, in sim.
- `run_scheduler.py`          — the nightly distill/eval cadence (ops).
