# ADR 0004 — Human interventions are the outcome anchor

**Status:** Accepted (2026-09-24)

## Context
We need a trustworthy quality/correctness signal for robot episodes. Reward models and LLM/VLM judges
are cheap and high-coverage but biased and gameable. In robotics there is a cleaner, near-free signal:
**a human takeover / teleop correction / e-stop** is an unambiguous "the policy failed here," with the
full trajectory attached. The whole industry's flywheel (LWD, 1X, HyVLA, ARMADA) is built on it.

## Decision
**Interventions are the anchor** in signal fusion — the dominant, override-capable label. Success/
collision scorers are strong secondary signals. The reward-model / LLM-judge is a **weak prior**, never
the promotion authority. Fusion weights are learned from each source's agreement with the anchor
(ported from the text repo's learned-fusion). North-star metric = **intervention rate**.
(Robotics analog of the text repo's `judge ≠ policy` invariant.)

## Consequences
- Reward hacking is bounded: a candidate that pleases the judge but raises interventions is caught.
- In sim we synthesize the anchor via scripted-oracle / auto-failure-detector (ADR 0003 / TEST_PLAN L3).
- Requires capturing interventions as first-class episode data (ADR 0009).

## Rejected alternatives
- **Reward-model / judge as the authority:** gameable; would let a policy "win" while getting more dangerous.
- **Task success only:** misses near-misses and the rich "where did a human have to step in" signal.
