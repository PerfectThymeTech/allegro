# Verification

From the repository root, after `ci.py prepare`:

```text
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_static_checks.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

Before the fix, the changed tests fail because of the extra steps and the extra
trigger. After it, both commands pass.

**On Windows, started by a person**: open **Actions → Windows validation → Run
workflow** and choose `copilot/fix-windows-nightly-check-timeout`. Expect a green run
for the newest commit in less than 45 minutes.

**When this pull request is marked ready**: expect a new run of `SDD gates` and the
reviews, but none of `Foundation CI`. The required checks stay green.
