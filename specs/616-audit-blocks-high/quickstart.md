# Quickstart: verify that the dependency check blocks only from HIGH

Run the steps from the repository root in the prepared
[development environment](../../docs/development-setup.md).

1. The tests. Before the change, the LOW and MODERATE cases fail, because the current
   script blocks on every finding without an exception:

   ```bash
   uv run --directory code/tools --no-sync python -m pytest -q tests/test_static_checks.py -k "without_blocking or findings_block or audit or advisory"
   ```

2. The real check. It needs access to PyPI and OSV. It ends with
   `dependency_audits_passed` and lists both `minimatch` findings as `MODERATE`:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/audit_dependencies.py
   ```

3. The repository check, which includes the links in the documents:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

4. The script reads neither exceptions nor the date. No output is expected:

   ```bash
   git grep -nE "mirror.gap|datetime" -- code/tools/scripts/audit_dependencies.py
   ```

5. In CI, `Runtime tests and audit` and `Linux image health` pass on the pull request. The
   first run after 1 January 2027, 16:24 UTC, passes too (SC-001).
