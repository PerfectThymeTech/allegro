# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root.

1. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
   passes, including the cases of [data-model.md](data-model.md).
2. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
   passes in CI, including the extended `tests/browser/test_overview.py`.
3. Open `/` in the v2 fixture in dark and light at 1440 px and 320 px, as an editor with a draft and
   as a tester. Compare with the issue's images and save one screenshot per theme.
4. Slow status: delay `/v1/status` in the fixture. The Release card and the reachability item still
   appear, with "Some checks are unavailable."; the note goes away when the status answers.
5. Proof that it stays off: `tests/integration/test_live_composition.py` and
   `tests/unit/test_live_settings.py` in `code/management/` still show no reader in the legacy shell
   and v2 off by default.
