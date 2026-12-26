# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root.

1. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
   passes, including every period and case in [data-model.md](data-model.md).
2. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
   passes in CI, including `tests/browser/test_overview_kpis.py`.
3. Open `/` in the v2 fixture in dark and light at 1440 px and 320 px, compare it with
   the issue's images, and save one screenshot per theme.
4. Proof that it is off: `tests/integration/test_live_composition.py` shows that the
   legacy shell composes no reader, and these existing tests pass unchanged. They
   cover absent and invalid settings, every environment, and a switch in either direction:
   - `code/management/tests/unit/test_live_settings.py`
   - `code/management/tests/contract/test_entrypoint.py`
   - `code/infra/terraform/app_environment/tests/composition.tftest.hcl`
   - `code/tools/tests/test_validate_environment.py` and `test_check_environment.py`
