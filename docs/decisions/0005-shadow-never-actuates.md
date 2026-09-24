# ADR 0005 — Shadow mode computes ghost outputs only; structurally cannot actuate

**Status:** Accepted (2026-09-24)

## Context
Shadow mode runs a candidate policy on the same live inputs as the champion to compare them on real
traffic before the candidate ever controls a robot. If a shadow candidate could send a command to a
real actuator — through a bug, a shared handle, or a config mistake — it could injure someone or break
hardware. This is the single highest-consequence failure mode in the system.

## Decision
The shadow runner is **structurally incapable of actuating.** It receives observations + the parent's
chosen action, computes the child's *ghost* action, and writes it only to the shadow report. It is
constructed with **no actuator handle / command publisher at all** — not merely "told not to send."
Divergence and would-be-intervention metrics are computed from ghost vs. parent actions.

## Consequences
- Shadow can run safely on live robots (M3+) and on N sim workers (M2) with zero actuation risk.
- The `ShadowRunner` interface takes observations and returns/records a report — it never takes a
  command sink. A test asserts no actuation path exists (TEST_PLAN `test_shadow.py`).

## Rejected alternatives
- **Flag/guard "do not actuate in shadow":** a flag can be flipped or bypassed; safety must be
  structural, not conditional.
- **Shadow only in sim, never on real robots:** loses the real-traffic signal that shadow exists for.
