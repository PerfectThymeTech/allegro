# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root.

1. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and
   `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick` pass,
   including `tests/unit/test_live_now.py`.
2. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
   passes in CI, including `tests/browser/test_live_now.py`.
3. Open `/` in the v2 fixture with five conversations, in dark and light at 1440 px
   and 320 px. Compare it with the issue's images and save one screenshot per theme.
4. Make the fixture's live read fail: the time stands still, after 30 seconds the
   card says "Live data unavailable" and the badge is gone. Let it recover and press
   **Retry**.
