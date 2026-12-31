# Verification

From the repository root, after `ci.py prepare`:

```text
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_ci_policy.py code/tools/tests/test_static_checks.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check-specs
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

Before the change, the new tests fail and `check-specs` doesn't exist. After it, all pass.

**That the short run finds mistakes**: rename
`specs/004-int-environment-setup/contracts/application-settings.md` for a moment and run
`check-specs`. It fails. Undo the change.

**In a pull request**, after its first green run with this change: push a change of `specs/`
only. `Native checks` runs the step `Check only what reads specs/`, shows the three long steps
as skipped and takes at most 7 minutes (SC-002).

**After the merge**, by a maintainer:

1. Open the run of *Foundation CI* on `main` for the merge commit.
2. `Native checks` is skipped and `Project checks` is green (SC-001).
3. If `Project checks` is red, or `Native checks` was skipped in a pull request or in the
   queue, revert the commit and report it in issue #655.
