# Quickstart: verify that the pages match the console

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md) with Docker. The
containers have no network and use synthetic data.

1. The regression on the real image. Before the fix it fails for the legacy look
   and v2, because the server reports `state_mismatch`. After it, it passes for
   every selection:

   ```bash
   CALLER_IMAGE_TESTS=1 uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_management_image.py -k connect_as_the_same_version
   ```

2. All tests of the image:

   ```bash
   CALLER_IMAGE_TESTS=1 uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_management_image.py
   ```

3. The tests of the start, the guard and the factory, from `code/management`:

   ```bash
   uv run --locked python -m pytest -q tests/unit/test_start.py tests/unit/test_security.py tests/contract/test_entrypoint.py tests/integration/test_management_composition.py tests/integration/test_console_protections.py
   ```

4. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

After the next deployment, open any page in `int`: it loads once and shows no bar.
