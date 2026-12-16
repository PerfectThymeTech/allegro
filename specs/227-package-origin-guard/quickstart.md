# Validation after implementation

Run from the repository root on Windows and Linux with the
[prepared environments](../../docs/development-setup.md), browser and
complete Git objects. Keep local package settings ignored. These are
acceptance steps, not results for the design-only change.

## Focused checks

```text
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_publication.py code/tools/tests/test_static_checks.py code/tools/tests/test_smoke.py
uv run --project code/tools --no-sync python code/tools/scripts/check_publication.py check
```

1. In the tests' temporary repositories only, install the guard twice with
   normal and redirected hooks. Verify clean commit and local push, previous
   hook behavior and rejection of a contaminated index behind clean or
   deleted files. Repeat after a successful source check. The rejected
   operation must not change the commit or receiving ref. For a first push
   to an empty destination, verify that a clean history passes but a reverted
   origin fails even if stale tracking refs or another remote contain it.
2. Build synthetic commits **only in fixtures**: introduction, revert, merge
   resolution and missing ancestry. Check the [failure contract](contracts/publication.md)
   on push and simulated draft and ready events, including absence of raw
   values on both output streams. Missing history must fail; complete it
   and retry. A clean candidate with contamination only on an unrelated
   branch passes while a separate all-ref run fails.
3. Hold a generated lock open at a synchronization barrier. Observe and
   stage the tracked lock while generation or management tests run; compare
   bytes before, during and after. Repeat with overlapping runs, contributor
   edits, fallback package manager, failed and interrupted children. Expect
   no shared writable outputs, lost edits or origin text.

## Integrated evidence

```text
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
uv run --project code/tools --no-sync python code/tools/scripts/verify_docs.py
```

Confirm both native jobs, separate hosted checkpoint hook execution and
required `Project checks` behavior on the tested SHA. Do not publish a
contaminated branch for this trial. Verify the diagram and recovery link.
Walk the recovery steps on a disposable fixture: capture the exact head,
preserve published SHA records, compare the clean replacement's final tree,
stop on head drift or mismatch, then repeat the checks from a fresh complete
checkout. No automation rewrites history or force-pushes.
