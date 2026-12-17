# Tasks: Preserve timeouts during Windows process cleanup

## Phase 1: User Story 1 - Diagnose the timed-out command (P1)

**Goal**: Preserve the timeout only when cleanup otherwise succeeds.
Use the [prepared tools environment and checks](quickstart.md). Record
observed results in the ledger, not here.

- [X] T001 [US1] Add deterministic `fallback_kill` regressions in `code/tools/tests/test_smoke.py` (FR-001, FR-002; SC-001, SC-002). Exercise `owned_process` with a controlled Windows job, live final poll, then missing child at kill for both exception types. Assert original timeout identity, bounded wait and reader join, privacy check and handle closure. Include denied kill, incomplete output and privacy failure controls.
  Check on Windows: `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_smoke.py -k fallback_kill` must reproduce the missing-process exception masking the timeout before T002. No unrelated failures.
- [X] T002 [US1] In `code/tools/scripts/ci.py`, handle only `psutil.NoSuchProcess` and `ProcessLookupError` at the fallback kill, preserving the remaining cleanup and genuine failures (FR-001, FR-002; SC-001, SC-002).
  Check on Windows: `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_smoke.py` must turn T001 green and pass the unchanged nested timeout, ordinary exit and isolation cases. Run the quickstart Ruff check. Retain the Linux tools suite in Project checks; require green CI before merge.

## Dependencies and execution order

T001 must fail for the reported reason before T002. No parallel work,
setup changes, retry or separate polish phase is needed.
