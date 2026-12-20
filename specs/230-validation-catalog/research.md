# Command selection and evidence limits

At `beb09e4a1d9222219f0ca1274cfeab016d9c88e8` on Linux x86_64, the implementing
agent checked these entry points from the repository root in prepared environments:

- Recording faults: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_recording_failures.py`
  passed 15 tests with [synthetic calls and injected faults](../../code/backend/tests/integration/test_recording_failures.py).
  No live recording evidence.
- Image scan policy: `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_image_scans.py`
  passed 37 tests with [stubbed Docker](../../code/tools/tests/test_image_scans.py).
  This does not replace [actual-image scans](../../docs/testing.md#actual-image-smoke-scans).
- Controls: `ci.py --help` and [the runner](../../code/tools/scripts/ci.py) confirm
  `test` runs the disposable browser suite. `quick` omits browsers and direct management
  pytest in the tracked project is unsupported. Follow the [gallery guide](../../docs/testing.md#shared-controls-gallery).
  Reference checked only; no browser run or human sign-off.

Use a clearly marked synthetic block rather than provoking a denial. No hosted log was
created for the local runs. These observations do not certify subsequent commits.
