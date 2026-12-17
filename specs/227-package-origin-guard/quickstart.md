# Validation after implementation

Run from the repository root on Windows and Linux with the
[prepared environments](../../docs/development-setup.md), browser and
complete Git objects. Keep local package settings ignored. Record the
tested SHA and distinguish fixture, local and hosted results.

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

## Verification at `7233d50` (2026-12-16)

[Foundation CI](https://github.com/PerfectThymeTech/allegro/actions/runs/49927559246)
tested [this head](https://github.com/PerfectThymeTech/allegro/commit/7233d5060420aabfe29fb3f3e620206dfb589d30)
against `5240b77` (test merge `91b53ab`). These results do not certify a later head.

| Scope | Evidence |
| --- | --- |
| Linux workspace | 247 focused tests passed. `ci.py check` passed the four offline lock checks, pre-commit and 722 tooling tests (four opt-in image skips). `ci.py quick` passed. SHA-256 checks before and after matched all four Python locks and both tracked frontend files against the reviewed base. |
| Disposable fixtures | Hidden staged changes, reverted introductions, incomplete ancestry, concurrent lock writes and contributor edits passed their assertions. Recovery rejected tree mismatch and head drift, preserved the original SHA inventory and verified fresh replacement history. No synthetic origin left the fixtures. |
| [Draft candidate](https://github.com/PerfectThymeTech/allegro/actions/runs/49927559246/job/153889632163) | The complete candidate checkout, introduced range and full guard passed. The unrelated-branch fixture separately proved that a clean candidate can pass while the repository report fails. |
| Repository history | `check --require-complete` passed in a clean detached worktree at the tested head. All 22 advertised branch tips and zero tags matched the fetched names and object IDs; the advertisement was unchanged after scanning. This was a local all-ref run, **not** a hosted dispatch. |
| [Ubuntu](https://github.com/PerfectThymeTech/allegro/actions/runs/49927559246/job/153889632016) and [Windows](https://github.com/PerfectThymeTech/allegro/actions/runs/49927559246/job/153889631849) | Both passed locked checks (including concurrent generation fixtures), frontend preparation, application suites, failure gate, Mermaid rendering and dependency audit. The [image job](https://github.com/PerfectThymeTech/allegro/actions/runs/49927559246/job/153889632252) also passed smoke and audit. |

**CI blocker:** the [in-process journey](https://github.com/PerfectThymeTech/allegro/actions/runs/49927559246/job/153889632256)
failed with `WebSocketDisconnect`. `ci.py e2e` passed four local runs with the
prepared environments. The journey, application sources and e2e invocation
match the base; the local result does not override the required hosted result.
Replaying the unchanged `Project checks` shell step locally rejected the
observed outcomes and a missing, skipped, cancelled or failed candidate.
Only five successes passed. This is not a green [hosted aggregate](https://github.com/PerfectThymeTech/allegro/actions/runs/49927559246/job/153909966413).

The [repository job](https://github.com/PerfectThymeTech/allegro/actions/runs/49927559246/job/153889634159)
was skipped on the draft by design. Ready PR, dispatch, merge-group and
main event handling were exercised in fixtures, not by those hosted events.

### Hosted checkpoint

The session verified both wrappers in the active `.git/copilot-hooks`
directory. After calibrating against direct hook invocations, a passive
process check matched the prepared interpreter and fixed `publication_hooks.py`
subcommands in this checkout with Git as parent. During the actual
[documentation checkpoint](https://github.com/PerfectThymeTech/allegro/commit/0e2c92283b078ee7dd83d2d89ed12306a09ae1da),
`pre-commit` ran at `7233d50` and `pre-push` at `0e2c922`. The remote
tracking tip matched the new commit. No hook was replaced for the trial,
no remote argument was logged and no contaminated commit was sent.

## Verification at `717c1cf` (2026-12-17)

On [head `717c1cf`](https://github.com/PerfectThymeTech/allegro/commit/717c1cf0c752af83f41f9711c800e814789eca85),
the [hosted journey](https://github.com/PerfectThymeTech/allegro/actions/runs/49936093562/job/153915647141)
passed without the earlier disconnect. Only feature records changed since
`7233d50`; this run does not establish the cause of the earlier failure.
[Project checks](https://github.com/PerfectThymeTech/allegro/actions/runs/49936093562/job/153938856572)
received five successes: native (Windows and Ubuntu), images, Terraform,
the journey and candidate history. The separate dispatch-only repository
scan did not run. Later heads need their own checks.
