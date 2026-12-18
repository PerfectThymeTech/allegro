# Offline verification

Use a [prepared tools environment](../../docs/development-setup.md) at the
repository root. On Windows, before changing the supervisor, run:

```text
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_smoke.py -k fallback_kill
```

Require the missing-process case to mask the timeout on the old code,
not a setup failure. After correction run the full smoke module once on
Windows and use the Linux tools job for platform coverage:

```text
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_smoke.py
uv run --project code/tools --no-sync ruff check code/tools/scripts/ci.py code/tools/tests/test_smoke.py
```

Require the same timeout object, bounded finalization, real failure
propagation and the unchanged nested-worker and unrelated-listener checks.
Record results by platform without raw output. Do not retry or relax limits.
