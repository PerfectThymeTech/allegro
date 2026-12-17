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

1. At the pre-switch revision verify the benchmark job skips all non-manual events and
   ordinary dispatches. Required jobs must still run in full. **Only with separate dispatch
   authorization**, select the branch whose head matches exactly one open PR in Foundation
   CI and enable `benchmark_mermaid`. Wait for any prior run on that ref to finish first:
   another dispatch on the same ref cancels it.
2. Check both slots on each OS against the [evidence contract](contracts/validation.md#hosted-benchmark-evidence).
   Confirm an isolated cold miss, timed save and timed warm restore, alternating path order,
   full results and sanitized records. Count only complete matching pairs. Repeat authorized
   batches on the same revision until each of Windows cold, Windows warm, Ubuntu cold and
   Ubuntu warm has at least 20 pairs (ten batches minimum). Never pool groups.
   Download each `mermaid-<run>-<attempt>-<OS>-<slot>` artifact within seven days.
   Extract each `mermaid-evidence.json` into a separate directory. Include **all** files,
   including failures, as arguments to the temporary reporting command, for example:

   ```text
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py --compare evidence/run1-slot1-linux/mermaid-evidence.json evidence/run1-slot2-linux/mermaid-evidence.json
   ```

   Reconcile inputs against the dispatch list: a missing artifact is missing evidence,
   not permission to drop a run. Locations use the SHA-256 of the UTF-8 repository-relative
   path with `/` separators, fence line and index. Durations are milliseconds. Runner minutes
   cover timed legs, not queue or unrelated jobs. Peak bytes are sampled process-tree RSS.
   Transfer bytes count the verified download payload before archive compression, not wire
   traffic; `null` denotes a non-applicable transfer. A save is confirmed only by the
   exact verified warm restore. Neither the report nor the workflow switches defaults.
3. Apply the [decision rule](contracts/validation.md#platform-decision). Record revisions,
   run links, sample sizes, failures, transfer, phase and total statistics, counts, parity
   and costs in [research](research.md). A tied cold p95 or warm mismatch must block that
   platform. After measurement verify the temporary input, job and switches are gone and
   required checks remain full. At final verification inspect the recorded evidence, not
   a new dispatch.
