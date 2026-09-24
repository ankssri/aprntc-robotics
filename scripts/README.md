# scripts

Runnable demos / operational entrypoints (filled in as milestones land):
- `spike_child_vs_parent.py`  — M0: LeRobot base policy → rollouts → child fine-tune → eval vs parent (sim).
- `demo_sim_loop.py`          — M1: observe → label → distill → gate → promote/rollback, in sim.
- `run_scheduler.py`          — the nightly distill/eval cadence (ops).
