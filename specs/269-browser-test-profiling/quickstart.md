# Offline increment verification

This is a proposed validation guide after approval and after #235 lands.
Use the repository's [locked development setup](../../docs/development-setup.md).
No live profiles, downloaded artifacts, scheduled runs or external reporting
are prerequisites. Do not dispatch a workflow or collect evidence for #223.

## Focused checks

Run from the repository root using the existing project commands and
selectors (`code/tools/scripts/ci.py`, `code/.pre-commit-config.yaml`):

```text
uv run --project code/tools --locked pytest code/tools/tests/test_management_profile.py code/tools/tests/test_smoke.py
uv run --directory code/management --locked python -m pytest tests/contract/test_profile_recorder.py
uv run --project code/tools --locked pytest code/tools/tests/test_static_checks.py -k "workflow_has_unprivileged_native_jobs or windows_validation_is_independent or native_ci_collects_complete_apps_docs"
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

The first two commands cover the v1 schema, offline readers and recorder.
Use their controlled doubles to check ordinary and upgraded checkouts with
missing, invalid or stale identity and cache values. Expect the original
commands, deadlines, exit status and cleanup, no recorder, no extra output,
no CI summary write and no changed Playwright path. T024 must still recognize
the designated identities and reject unrelated jobs. The scheduling checks
must preserve all existing Ubuntu events and independent nightly/manual
Windows validation. The last command must pass on the reconciled branch.
The existing documentation check (`code/tools/scripts/verify_docs.py`)
must resolve links and render diagrams. Log actual results in ledger history
or the PR, never in task text.

## Offline cases

Use existing synthetic fixtures in `code/tools/tests/test_management_profile.py`
and `code/management/tests/contract/test_profile_recorder.py`. These are
test cases, not real artifacts or benchmark results.

1. Simulate the explicit local `ci.py profile` path. Expect one product
   export and one existing serial full run. Inspect safe v1 JSON and Markdown
   for all modules and phase outcomes. Fail setup, call, teardown and cleanup
   in isolation. Keep the original error and incomplete checkpoint when
   appropriate. No fixture routes in the product export.
2. Exercise `management_profile.py compare` on a synthetic pair. Different
   run numbers may match the same actual checkout. Reject missing, duplicate,
   skipped, renamed and mismatched cases, including unknown cache runs.
3. Exercise `management_profile.py benchmark` offline. Nine nightlies plus a
   manual run must remain insufficient. Six dependency-only and four frontend-only
   hits do not combine. Verify the [contract](contracts/profile.md#offline-tools)
   statistics at the exact thresholds and retain unsplit. No fixture proves
   real improvement.

The normal required tests and independent reviews still apply. Parent
qualification, real data, publication and activation are separate decisions
in the [parent register](plan.md#parent-register), not steps in this guide.
