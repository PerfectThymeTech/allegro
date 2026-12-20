# Verify and revert the journey change

From a clean disposable checkout with pinned uv, the project Python versions
and access to locked packages, run this first, without general preparation:

```sh
uv run --project code/tools --locked python code/tools/scripts/ci.py e2e
```

Expect the entire suite (currently six cases) to pass with only tools and
e2e environments. Check that no lock changed. In that disposable checkout
only, repeat separately with a missing journey lock, a malformed lock and
a stale manifest. Restore each input before the next case. Each run must
fail visibly without rewriting the lock. Change the expected model reply
in one assertion to a mismatch, require a failing exit, restore it and
confirm the full suite passes again.

```sh
uv run --project code/tools --locked pytest code/tools/tests/test_static_checks.py -q -k 'journey or workflow_has_unprivileged_native_jobs or candidate_history_is_required or windows_validation_is_independent or ci_file_scan or pre_commit_preserves_large_file_list'
git diff origin/main...HEAD -- .github/workflows
```

Check that only the two `e2e` steps disappear. Verify the [job contract](contracts/journey.md)
and required CI on the PR. For rollback, revert the workflow, matching test
and documentation together: restore the pinned Node step and `ci.py prepare`
before `ci.py e2e`, then rerun the checks. Do not relax locks or skip a case.
