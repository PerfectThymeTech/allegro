# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root.

1. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
   passes, including every period and case in [data-model.md](data-model.md).
2. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
   passes in CI, including `tests/browser/test_overview_kpis.py`.
3. Open `/` in the v2 fixture in dark and light at 1440 px and 320 px, compare it with
   the issue's images, and save one screenshot per theme.
4. Proof that it is off: the legacy shell composes no reader, and the tests that keep
   the v2 shell off by default pass unchanged.
