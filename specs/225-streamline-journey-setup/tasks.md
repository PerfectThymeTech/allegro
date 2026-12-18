# Tasks: Streamline the in-process journey

## Phase 1: User Story 1 — Same journey from a clean checkout (P1)

One reversible change after intent approval. No new infrastructure or
parallel tasks: the workflow, regression test and instructions must agree.

- [ ] T001 [US1] First extend `code/tools/tests/test_static_checks.py` to
  enforce the [journey contract](contracts/journey.md) (FR-001–003). Require
  only checkout, pinned uv and unchanged locked dispatch; retain all common
  checks and Node assertions for the other jobs. Cover missing/invalid inputs
  and subprocess failure propagation. Confirm the minimal-step assertion
  fails on the old workflow. Remove only Node setup and `ci.py prepare` from
  `e2e` in `.github/workflows/ci.yml`. Update `docs/testing.md` with rationale,
  reproduction and rollback in the same commit.
  Check: run the [quickstart](quickstart.md) static tests and
  `uv run --project code/tools --locked python code/tools/scripts/ci.py e2e`.
  Require green workflow, aggregation, Windows and batching tests, the full
  journey from clean environments, nonzero exits for the negative probes and
  success after restoration. Compare the workflow diff against the contract;
  record results in ledger history, not this file.
