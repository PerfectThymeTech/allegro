# Validation guide (after implementation approval)

These commands describe the proposed interface, not functionality in this
planning change. Follow [development setup](../../docs/development-setup.md)
for pinned runtimes, feeds and locked environments. From the repository root,
on a quiet workstation with no concurrent editor host:

```text
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py profile
```

1. Inspect `code/management/test-results/management-profile-v1.json` and
   `management-profile-v1.md` against the [contract](contracts/profile.md).
   Expect one production export, one full management invocation, every collected
   module, nested spans, outcome counts and the same rankings in both outputs.
   Check the source tree for lock drift. No raw browser diagnostics belong in
   either file.
2. Exercise the focused test suites below. Use deterministic fixture failures,
   not retries or shortened real browser checks. Expect partial results on
   interruption, distinct error phases, original exit status, removed processes
   and directories, and no excluded values even in parameterized failures.

   ```text
   uv run --project code/tools --locked pytest code/tools/tests/test_management_profile.py code/tools/tests/test_smoke.py
   uv run --directory code/management --locked python -m pytest tests/contract/test_profile_recorder.py
   ```

3. After reapproval and implementation, use only downloaded evidence under
   ignored `test-results/`. `pair.json` contains two [observations](contracts/profile.md#offline-tools)
   with distinct source identities and the same actual checkout SHA, workload
   and variant. `observations.json` contains the full population.

   ```text
   uv run --project code/tools --locked python code/tools/scripts/management_profile.py compare test-results/pair.json
   uv run --project code/tools --locked python code/tools/scripts/management_profile.py benchmark test-results/observations.json
   ```

   Expect an exact match or a nonzero result naming safe differences. Try a
   fixture with a duplicate ID or missing sample. Both must fail closed.
   With six dependency-only and four frontend-only hits, expect two insufficient
   samples, not ten eligible runs. With ten matching hits per variant and
   platform, expect that pattern to qualify. Add an unknown run: timing
   eligibility must not change, but a different test ID in that run must
   fail parity. Check that mismatched tested SHAs fail even for identical PR
   heads, while different run IDs can witness parity for the same checkout.
   Nine nightlies plus a manual run stay at nine. Keep Ubuntu PR and Windows
   nightly samples and completion clocks separate. Missing data means no
   claim of improvement or authorization to optimize.
4. Check the normal `ci.py check` and existing full validation paths,
   existing WCAG journeys and unchanged assertion deadlines. Review artifact
   retention, failure publication and offline parity after the dedicated
   wiring lands. Confirm PR checks never wait for Windows. If wiring, cache evidence or sample counts are insufficient,
   report exactly what is missing. Never dispatch runs to fill the gap.
