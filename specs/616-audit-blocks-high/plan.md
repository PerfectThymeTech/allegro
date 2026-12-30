# Implementation Plan: The dependency check blocks only from HIGH

**Branch**: `copilot/renew-minimatch-dependency-dates` | **Date**: 2026-12-30 | **Spec**: [#616](spec.md)

## Summary

`audit_dependencies.py` looks up the rating of every finding and fails only for HIGH,
CRITICAL and unknown. The exceptions, their file and everything that reads them go. In the
trial, the script shrank from 456 to 232 lines.

Rationale: The script already looks up the rating of each excepted finding at OSV. Doing this for every finding needs no new service, and without exceptions no date can stop CI.

Checks: The LOW and MODERATE cases in quickstart.md fail before the change and pass after it, the HIGH, CRITICAL and unknown cases fail the dependency check before and after, and the repository check and Project checks pass.

Impact: LOW and MODERATE findings no longer stop a pull request or the merge queue. Maintainers see them only in the output of the check. Each finding causes one or more look-ups at OSV, and a failed one blocks.

Rollout: The change takes effect for every pull request and the merge queue once it is merged, which has to happen by 31 December 2026, 18:00 UTC. Nothing is deployed.

Success and failure checks: Runtime tests and audit and Linux image health pass in CI and list both minimatch findings as MODERATE. A HIGH finding or a failed look-up fails them; the tests prove both.

Recovery: Revert the merge commit and set new dates in the restored file, because the old ones expire on 1 January 2027, 16:24 UTC.

Evidence: {"track":"high-risk","reason":"intentChanged, security","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Python 3.14 in `code/tools`, `httpx` and `pip-audit` as today; pytest. No new dependency,
setting, workflow change or service.

## Design

**`code/tools/scripts/audit_dependencies.py` (FR-001 to FR-006).**

- One function reads an OSV record as today: fixed address, valid ID, at most 256 KiB, no
  redirect, and the record must have the requested ID.
- One function returns the rating. `pip-audit` reports most findings by their
  `PYSEC` or `CVE` ID, and these records have none. Then the highest rating of the GitHub
  records among their aliases counts. OSV has these records too. An error, a missing or an
  unexpected rating gives `UNKNOWN`.
- Both audits rate their findings, print them with the rating and fail unless every rating
  is LOW or MODERATE. The error codes stay.
- OSV can split a long answer into pages. The frontend audit then fails as incomplete,
  because a HIGH finding could be on the next page (FR-005). Until now, every finding
  without an exception failed the check anyway.
- The policy reader, the option `--revalidate-mirror-gaps`, the count
  `approved_mirror_gaps` and the result `dependency_audits_passed_with_exceptions` go. The
  result is always `dependency_audits_passed`.
- `--images` and Trivy stay as they are (FR-009).

**`code/tools/tests/test_static_checks.py` (SC-002, SC-003).** The tests of the exceptions
go. One table has the findings that pass and one those that block, for Python and frontend.

**Documents (FR-007, FR-008).** `docs/security.md` and `docs/library-decisions.md` as the
spec says. A third page needs one edit: `docs/acceptance/multimodal-agent-management.md`
links to the removed file, and the documentation check fails for such a link. The link
becomes plain text.

The [research](research.md) has the trial and the rejected alternatives, the
[data model](data-model.md) the ratings.

## Constitution Check

Checked before and after the design; no violations.

- **II**: critical and high findings still block. Unknown counts as such.
- **III**: the documents change together with the behavior.
- **VII**: the output keeps only public package names, versions, advisory IDs and ratings.
- **IX**: the tests are written first and seen to fail.
- **X, XI, XIV**: approval comes before any test or code. No Enhanced design review is due:
  no trust boundary, permission, sensitive data, cost or infrastructure changes. Separate
  agents review the change, and a person merges it.
- **XIII**: no shared asset and no other feature's directory changes.
- **XVI**: code is removed, and existing look-ups are used again.
- Not affected: I, IV, V, VI, VIII, XII, XV, XVII, XVIII.

## Project Structure

```text
code/tools/scripts/audit_dependencies.py               # ratings decide
code/tools/tests/test_static_checks.py                 # tests
code/dependency-mirror-gaps.yaml                       # removed
docs/security.md, docs/library-decisions.md            # what blocks, why 10.x
docs/acceptance/multimodal-agent-management.md         # link becomes plain text
```
