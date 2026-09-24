# ADR 0001 — New standalone repo (not a monorepo track)

**Status:** Accepted (2026-09-24)

## Context
aprntc-robotics shares a conceptual spine with the existing text-agent `aprntc` (observe → label →
distill → evaluate → promote; gate; lineage) but runs on a completely different substrate: policies
improve by **weights** (RL/imitation) not prompts, "replay" is **simulation** not prompt re-run, and it
pulls in heavy dependencies (ROS 2, MuJoCo/Isaac, LeRobot). The text repo has a load-bearing invariant
that its **core stays dependency-light**.

## Decision
Build aprntc-robotics as its **own standalone repository**. Reuse the text repo's proven patterns by
**copying/adapting** (see ADR 0002), not by importing across a monorepo boundary.

## Consequences
- Heavy robotics deps never pollute the text product's dependency-light core.
- Clean, independent open-source story and release cadence for the robotics product.
- Code shared between products is duplicated, not linked → fixes must be ported deliberately (accepted cost; keep interfaces recognizable to ease this).

## Rejected alternatives
- **Monorepo track (`src/aprntc_robotics/` in the text repo):** would directly share gate/lineage code
  but violates the dependency-light-core invariant and mixes two very different stacks/test rigs.
- **Shared-core library + two thin product repos:** cleanest long-term, but too much upfront refactoring
  before either product benefits; revisit if/when duplication becomes painful.
