# Validation guide for issue 222

These are checks to run **after implementation**, not observed benchmark results.
From the repository root follow [development setup](../../docs/development-setup.md) to
prepare the locked tools and management environments, pinned Node, approved package feed
and sandboxed Chromium. On a prepared mirror workstation use `--no-sync` instead of
`--locked` for the outer tools commands. Do not run alongside editor-host suites.

## Focused checks

```text
uv run --project code/tools --locked pytest code/tools/tests/test_static_checks.py code/tools/tests/test_verify_docs.py -q
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py --affected HEAD
```

1. Confirm the first validation reports full counts and checked SVGs. Edit an independent
   diagram locally and repeat the last command. Expect limited output for that document,
   with all titles and references checked. Rename a linked heading in a temporary fixture:
   even a referring document outside the selection must fail. Change the lock or a shared
   input and confirm all diagrams render. Repeat with CI set: only full verification is valid.
2. In disposable test directories exercise cold, warm, unavailable, corrupt and changed-key
   cases. Verify no registry requests on a complete warm hit and no outbound traffic while
   rendering. A cold run with the registry unavailable fails before rendering. Inspect the
   saved file list: no executables from installed trees, logs, profiles, outputs or verdicts.
3. Use the fixture tests for invalid syntax, invalid SVG, wrong CLI version, broken links,
   timeouts and cancellation. Check nonzero outcomes, locations, fixed categories and no
   remaining child processes. Run real valid and invalid renders on both native runners.
4. Inspect the two named native steps: `--prepare` followed by `--verify-prepared`. Check
   the [event contract](contracts/validation.md#results-and-timing). Missing preparation must
   fail rather than fetch. Verify all PR, merge-group, push and dispatch runs remain full.

## Comparison before switching

On the comparison revision run the existing and proposed paths using the same full inputs
and isolated download sets. Follow the [pairing procedure](contracts/validation.md#platform-decision)
outside the required job. Record revisions, run links, sample sizes, failure details, per-phase
and total statistics, counts, parity and costs in [research](research.md). Check a deliberately
tied cold p95 and a warm result mismatch separately: either must block that platform.
Do not retire an existing path on extrapolated timings or incomplete native evidence.
