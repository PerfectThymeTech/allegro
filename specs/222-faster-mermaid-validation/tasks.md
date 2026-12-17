# Tasks: Full Mermaid validation timing and diagnostics

**Start only after renewed approval and #235 landing.** Follow the [plan](plan.md)
against integrated `main`. The [previous task list at d4a2806c](https://github.com/PerfectThymeTech/allegro/blob/d4a2806c1c0b09b7a5bf5ed3800cabf2a26f9b95/specs/222-faster-mermaid-validation/tasks.md)
preserves T001–T017 and the incomplete T018–T024. Those IDs are retired here, not
reassigned or credited toward this proposal. The pilot did not complete T018. No
dispatch, retry, qualification, switch or activation is part of these tasks.

## Phase 1: Setup and removal of draft-only paths

- [X] T025 Restore one full validation path (FR-009, FR-013, FR-022, SC-010).
  First test both native no-argument commands, no benchmark input/job, base trigger
  and aggregate parity in `code/tools/tests/test_static_checks.py`, and no alternate
  execution from old options or files in `code/tools/tests/test_verify_docs.py`.
  Drop this draft's edits to `.github/workflows/ci.yml`, `.github/workflows/windows-validation.yml`
  and `code/tools/scripts/audit_dependencies.py`, preserving #235 and #253. Remove the
  draft `code/tools/mermaid/package.json` and `code/tools/mermaid/package-lock.json`.
  In `code/tools/scripts/verify_docs.py` remove candidate, cache, comparison, reporting
  artifacts, split handoff and selection machinery together with only their exclusive
  tests. Keep applicable regression fixtures, base audit coverage and the ordinary
  renderer, defaults and output. Gate retained instrumentation off by default.
  Check: `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_verify_docs.py code/tools/tests/test_static_checks.py`
  ([quickstart](quickstart.md)) passes; verify zero workflow, audit and dependency diff
  against the integrated base and no remaining live pilot entry point.

## Phase 2: US1 — Explain elapsed time without changing results

- [X] T026 [US1] Test identical inputs with duplicate fences, absent/invalid settings,
  upgrade leftovers, exact opt-in, missing readiness, interrupted work, isolation and
  unchanged counts, output and order in `code/tools/tests/test_verify_docs.py` first.
  In `code/tools/scripts/verify_docs.py` implement [data-model.md](data-model.md)
  `Run.result`, `Diagram.location` and `Observation.timing` per the [contract](contracts/validation.md).
  Check: `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_verify_docs.py code/tools/tests/test_static_checks.py`
  ([quickstart](quickstart.md)) passes with four run and four per-diagram observations
  only on request, one preparation and no additional launches (FR-001, FR-009,
  FR-013, FR-022, SC-008).

## Phase 3: US2 — Diagnose failures safely

- [X] T027 [US2] In `code/tools/tests/test_verify_docs.py` and `code/tools/tests/test_static_checks.py`
  first exercise missing corpus, no diagrams, empty fences, title/link/image/fragment
  errors, preparation failure, malformed syntax, offline isolation, renderer failure,
  stale/missing/invalid SVG, timeout, cancellation and hostile names or child logs.
  In `code/tools/scripts/verify_docs.py` retain applicable real fixtures' protections
  and implement [data-model.md](data-model.md) `Failure.context` with safe locations,
  fixed categories and bounded owned-process cleanup (FR-009, FR-010, FR-011, FR-013, SC-009).
  Check: `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_verify_docs.py code/tools/tests/test_static_checks.py`
  ([quickstart](quickstart.md)) passes; all injected failures exit nonzero without
  a pass, sensitive output, extended deadline or surviving owned processes.

## Phase 4: Documentation and final verification

- [X] T028 Update `docs/development-setup.md` with the single flowchart, opt-in,
  unavailable timings, safe diagnostics and recovery (FR-021, SC-008, SC-009, SC-010).
  Follow [quickstart.md](quickstart.md): `uv run --project code/tools --locked python code/tools/scripts/ci.py check`
  and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`
  must pass, including the guide SVG and full current corpus. Confirm the removal
  boundary and normal required checks, preserving separate Windows scheduling. Record
  actual results and limitations by revision in `specs/222-faster-mermaid-validation/research.md`
  or ledger history; do not start extra jobs.

## Dependencies

T025 → T026 → T027 → T028. Serialize changes to the same validator and fixtures;
there are no independent parallel pushes. Test first within each task and push one
green commit per task. Timing is independently demonstrable on a valid fixture;
diagnosis is independently demonstrable on a failing one. Both are required.

## Phase 5: Convergence

- [ ] T029 Preserve the primary timeout or cancellation and finish bounded cleanup of
  owned renderer processes and temporary profiles per FR-010, FR-011 and SC-009 (partial).
  First reproduce a timeout followed by cleanup failure and a locked profile in
  `code/tools/tests/test_verify_docs.py` and `code/tools/tests/test_static_checks.py`.
  In `code/tools/scripts/verify_docs.py`, keep the original located failure and expose
  cleanup failure safely, without leaking paths, masking either error, changing the
  renderer, extending the render deadline or touching unrelated processes.
  Check: `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_verify_docs.py code/tools/tests/test_static_checks.py`
  ([quickstart](quickstart.md)) passes. On Windows verify a bounded hung-child fixture
  leaves no owned processes or locked profile and emits one safe failure, never success.
  Record the observed results in ledger history or `research.md`.
