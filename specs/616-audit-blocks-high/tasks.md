# Tasks: The dependency check blocks only from HIGH

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here.

## Phase 1: User Story 1 and User Story 2 - Ratings decide (P1)

**Goal**: LOW and MODERATE findings are reported and pass; HIGH, CRITICAL and unknown block.

**Independent test**: The two test tables of T001.

- [ ] T001 [US1] [US2] Let the rating decide in `code/tools/scripts/audit_dependencies.py` and remove the exceptions from it (FR-001 to FR-006, FR-009), with the tests first in `code/tools/tests/test_static_checks.py`
  Tests: replace the tests of the exceptions with two tables for Python and frontend. `test_low_and_moderate_findings_are_reported_without_blocking` has LOW, MODERATE, and an unrated `PYSEC` and an unrated `CVE` record with a MODERATE GitHub record (SC-002). `test_high_critical_and_unrated_findings_block` has HIGH (SC-003), CRITICAL, MODERATE with HIGH, no rating, a failed look-up, a record with another ID, and `PYSEC` records whose GitHub records are LOW and HIGH, LOW and a failed look-up, or missing. Both expect the count or the failure and every ID in the output. Add an OSV answer with a further page to `test_advisory_failures_and_findings_are_not_clean`, and a rating to `test_python_audit_failure_reports_safe_identifiers`.
  Script: set `Finding.severity` as [data-model.md](data-model.md) defines it, and remove the policy reader, the option, the count and the result as the plan describes.
  Check: before the change of the script, `uv run --directory code/tools --no-sync python -m pytest -q tests/test_static_checks.py -k without_blocking` fails with `frontend_vulnerabilities_detected` and `python_audit_incomplete_or_vulnerable`. Afterwards the command of step 1 in [quickstart.md](quickstart.md) passes, step 2 ends with `dependency_audits_passed` and lists both `minimatch` findings, step 4 finds nothing, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes.

## Phase 2: User Story 1 - The file and the documents (P1)

**Goal**: Nothing contains exceptions anymore, and the documents say what blocks.

- [ ] T002 [US1] Remove `code/dependency-mirror-gaps.yaml` and update `docs/security.md`, `docs/library-decisions.md` and `docs/acceptance/multimodal-agent-management.md` in the same commit (FR-006, FR-007, FR-008)
  In `docs/security.md`, keep the heading *Approved Mirror-Gap Exceptions* with only the sentence on what blocks and what doesn't and that there are no exceptions anymore. Change the paragraph that points to it for the review deadline. In `docs/library-decisions.md`, keep the reason for `minimatch` 10.x in both rows, without the expiry date and the pointer to the exceptions. In the acceptance report, turn the link to the removed file into plain text and change nothing else.
  Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes, including the links (SC-004), and `git grep -n "2027-01-01" -- docs/security.md docs/library-decisions.md` finds nothing.

## Dependencies and execution order

T002 follows T001; push both together. `Project checks` must be green before the merge, by
31 December 2026, 18:00 UTC. SC-001 is confirmed by the first CI run after 1 January 2027,
16:24 UTC.
