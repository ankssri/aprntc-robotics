# tests

Layered per `docs/TEST_PLAN.md`:
- **L1 synthetic** (no sim, no robot): gate logic, fusion, lineage, rollback, shadow-never-actuates, schema.
- **L2 sim** (marker `sim`): the learning loop on LeRobot benchmarks (LIBERO/Meta-World/MuJoCo).
- **L4 sim** (marker `sim`): fleet (N workers), shadow, domain-shift proxy.
- **hw** (marker `hw`): real-robot tests — SKIPPED in CI by default (M3+).

Every stage's "verify" step becomes a permanent test here. Default CI: `pytest -m "not hw and not live"`.
