# ADR 0007 — Improve the planner/skill layer only; never auto-modify low-level control

**Status:** Accepted (2026-09-24)

## Context
A robot stack has layers: high-level task planning (VLM/LLM), mid-level learned skills/policies (VLA,
manipulation, navigation), and low-level control (MPC/PID/motor loops at ~1 kHz). The apprentice
concept applies well to the top two layers, poorly to the bottom: low-level control is safety-critical,
hand-tuned, real-time, and a wrong change is immediately dangerous.

## Decision
The promotion loop **only produces candidates for the planner and skill layers.** The safety-critical
**low-level controller is never auto-modified** by aprntc-robotics. Learning happens off the real-time
hot path (invariant 6): no LLM/heavy compute inside a control loop.
- Skill/policy layer → improved via imitation / offline-RL fine-tune (weights) through LeRobot.
- Planner layer → optionally improved via playbook/prompt distillation (reuse the text-repo approach).

## Consequences
- Bounds the blast radius of a bad promotion to the learned layers, behind the low-level safety controller.
- "Self-improving robot" is deliberately NOT the pitch; "continual improvement of the learned layers,
  control untouched" is (credible to robotics buyers).

## Rejected alternatives
- **Optimize the whole stack including control:** maximal capability, unacceptable safety/real-time risk.
- **Planner-only:** leaves the highest-value skill-policy improvements on the table.
