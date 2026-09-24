# Architecture Decision Records — aprntc-robotics

Each ADR captures one load-bearing decision: context, the decision, and the alternatives we rejected.
ADRs are append-only; supersede rather than edit. Mirrors the text `aprntc` repo's ADR practice.

| # | Decision | Status |
|---|---|---|
| [0001](0001-standalone-repo.md) | New standalone repo (not a monorepo track) | Accepted |
| [0002](0002-port-proven-abstractions.md) | Port proven abstractions from the text `aprntc` repo | Accepted |
| [0003](0003-sim-as-default-test-rig.md) | Sim is the default test rig; no test may hard-require hardware | Accepted |
| [0004](0004-interventions-as-anchor.md) | Human interventions are the outcome anchor; reward-model/judge is a weak prior | Accepted |
| [0005](0005-shadow-never-actuates.md) | Shadow mode computes ghost outputs only; structurally cannot actuate | Accepted |
| [0006](0006-staged-safety-funnel.md) | Staged safety funnel + zero-tolerance safety gate is the acceptance bar | Accepted |
| [0007](0007-improve-planner-skill-only.md) | Improve planner/skill layer only; never auto-modify low-level control | Accepted |
| [0008](0008-oss-reuse-behind-seams.md) | Reuse LeRobot/ROS2/Isaac/MuJoCo behind swappable seams (anti-lock-in) | Accepted |
| [0009](0009-robot-episode-schema.md) | Robot Episode schema: obs by reference; interventions + safety events first-class | Accepted |
