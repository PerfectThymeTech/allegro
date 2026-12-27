# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root.

1. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
   passes, including every case in [data-model.md](data-model.md).
2. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
   passes in CI, including the extended `tests/browser/test_overview_kpis.py` and
   `tests/browser/test_conversations.py`.
3. Open `/` and `/conversations` in the v2 fixture in dark and light at 1440 px and 320 px,
   compare them with the issue's images, and save one screenshot per page and theme.
4. Proof that it is off: these existing tests pass unchanged:
   - `code/management/tests/integration/test_live_composition.py`
   - `code/management/tests/unit/test_live_settings.py`
   - `code/management/tests/contract/test_entrypoint.py`
   - `code/infra/terraform/app_environment/tests/composition.tftest.hcl`
   - `code/tools/tests/test_validate_environment.py` and `test_check_environment.py`
