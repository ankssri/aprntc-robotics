# ADR 0009 — Robot Episode schema: obs by reference; interventions + safety events first-class

**Status:** Accepted (2026-09-24)

## Context
The atomic unit of learning is an episode. Robot episodes differ from text-agent trajectories:
observations are large multimodal streams (camera/depth/lidar/proprioception), actions are continuous,
and the two signals we care most about — **interventions** and **safety events** — must be trivially
queryable, not buried. Storing raw sensor blobs inline would bloat the system of record and break
analytics/deletion.

## Decision
Episode = a relational/queryable record with **media/observations stored by reference** (MCAP /
`LeRobotDataset` blobs; the store holds pointers + metadata). **Interventions and safety events are
first-class, indexed fields**, not derived. Shape:
```
Episode { episode_id, agent_id, embodiment, generation_id, policy_artifact_hash, ts,
          task, obs_ref (MCAP/LeRobotDataset), steps[], outcome, telemetry (latency/energy),
          pii_status, retention_until }
Step    { idx, type(observe|skill_call|action|handoff), action_ref?, skill?, dur_ms, safety_event? }
Intervention { episode_id, kind(teleop|takeover|estop|scripted_oracle), at_step, correction_ref?, ts }
SafetyEvent  { episode_id, kind(collision|near_miss|out_of_bounds|limit_violation), severity, at_step }
Outcome      { episode_id, success?, task_metric?, arrived_at }
```
Append-only body; interventions/outcomes attach over time. PII scrubbed at ingest (faces in home-robot
video); retention TTL; `delete_by_subject` for privacy. `obs_ref` keeps the store lean and analytics-able.

## Consequences
- Interventions (the anchor, ADR 0004) and safety events (the gate, ADR 0006) are cheap to query/aggregate.
- The relational store stays small; heavy sensor data lives in MCAP/LeRobotDataset behind the `EpisodeStore` seam.
- Works uniformly for sim and real episodes (same schema; `kind=scripted_oracle` marks sim interventions).

## Rejected alternatives
- **Store raw sensor blobs inline:** bloats the SoR, breaks analytics and GDPR deletion.
- **Interventions/safety as generic labels:** loses first-class queryability for the two most important signals.
- **Adopt rosbag/MCAP as the only store:** great for blobs, poor for the relational queries the gate/fusion/lineage need — so we index metadata separately and reference the blobs.
