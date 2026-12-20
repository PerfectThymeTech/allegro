# Validation after approval

From the repository root, use the [prepared environments and Chromium](../../docs/development-setup.md#frontend-and-browser-preparation)
and the [disposable management runner](../../docs/testing.md#running-management-tests).

1. With the new regression tests but before the fix, run
   `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`.
   Verify failure because identical and whitespace-padded duplicates are
   accepted, not because setup failed. After the fix, rerun and expect
   rejection without input disclosure and passing valid-name and peak tests.
2. Run `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`.
   Use the existing `test_traffic_gallery` for [SC-002 and SC-003](spec.md#success-criteria):
   check the legend, Enter to open **Show data**, accessible headers, all
   hourly counts and totals, peak and line cues, and Space to close.
   This verifies browser semantics, not spoken screen-reader output.
