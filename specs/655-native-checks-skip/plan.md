# Implementation Plan: Native checks don't repeat what is already tested

**Branch**: `copilot/fix-native-checks-issue` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

The job `native` in `ci.yml` waits for `Changed files`, like the other jobs. It is skipped only
on `main` after the merge queue. In a pull request that changed only `specs/`, it still runs,
but one short step replaces the three long steps that don't read `specs/`.

Rationale: The job `Changed files` already knows both cases, and the other jobs already trust it. So conditions on the existing job and steps are enough, and `Native checks` keeps its name and must still succeed in every pull request.

Checks: The new and changed tests in `code/tools/tests/test_ci_policy.py` and `test_static_checks.py` fail before the change and pass after it. `ci.py check`, `ci.py check-specs`, `verify_docs.py` and Project checks pass.

Impact: On `main` after the queue, about 11 runner minutes less per merge. In a pull request that changed only `specs/`, about 6 less per run. If a condition or the check of the results were wrong, untested code could pass a required check.

Rollout: It works from the merge on. An open pull request gets it when its CI next runs on a merge with the new `main`. No setting changes.

Success and failure checks: Success is a skipped Native checks and a green Project checks on the first push to `main` after a queue run (SC-001), and at most 7 minutes for a change of specs only (SC-002). Failure is a skipped Native checks anywhere else, or a red Project checks on `main` although the queue passed.

Recovery: Revert the commit. All runs are complete again at once, and nothing has to be cleaned up.

Evidence: {"track":"high-risk","reason":"intentChanged, security","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

GitHub Actions with Bash and `jq`, Python in `code/tools`, and pytest, ruff and mypy from its
locked environment. No new action, dependency, permission, secret or setting. No application
code changes.

## Design

The [data model](data-model.md) has the complete table of cases.

### The job `native` in `.github/workflows/ci.yml` (FR-001 to FR-005)

- **The job** gets `needs: changes` and the condition that `docs/setup.md` already gives for a
  job that reads `specs/`:
  `${{ !cancelled() && (github.event_name != 'push' || needs.changes.outputs.code != 'false') }}`
- **The three long steps** (`ci.py check`, the console tests, the test of the failure handling)
  run unless a pull request changed only `specs/`:
  `github.event_name != 'pull_request' || needs.changes.outputs.code != 'false'`
- **One new step**, `Check only what reads specs/`, runs `ci.py check-specs` with exactly the
  opposite condition:
  `github.event_name == 'pull_request' && needs.changes.outputs.code == 'false'`
- **Without a condition** stay the set-up, the preparation, `ci.py frontend` (the document check
  needs its Chromium), the document check and the comparison of the contract.

The steps look at the event too, because in the merge queue the same `false` means "the pull
request's CI has tested this code". There, `native` must still run completely.

### The command `check-specs` in `code/tools/scripts/ci.py` (FR-003)

It runs `pre-commit` as `ci.py check` does, but only with the files below `specs/`, and then the
two test files that read them. `check` and `check-specs` share the code that lists the files and
calls `pre-commit`. The hooks choose by themselves: for these files, only the whitespace check,
the secret scan and the publication guard have something to do. So a new hook that reads
`specs/` is included without another change.

The two test files are a fixed list in `ci.py`. A test compares it with all test files in
`code/tools/tests` that name an existing path below `specs/`.

### The check of the results in `Project checks` (FR-006, FR-007)

`candidate-history` must always succeed. `native` must succeed too, or be skipped if the event
is `push` and `Changed files` succeeded with `code=false`. The two steps that store the proof for
the merge queue stay as they are: they need `code=true`, so a short run never stores one.

### Tests (FR-008)

| Test | Covers |
| --- | --- |
| `test_ci_policy.py`, new | the real conditions of the job and its steps, for each event with `true`, `false` and no value |
| `test_ci_policy.py`, `test_project_checks_accepts_only_allowed_skips` | the real check of the results, with `native` skipped, failed, cancelled and missing for each event |
| `test_ci_policy.py`, new | the list of test files is complete |
| `test_static_checks.py`, new | `check-specs` passes only files below `specs/` to `pre-commit`, runs the two test files, and fails if one fails or if there is no file |
| Both files, changed | the rules that forbid any condition on `native` or its steps now allow exactly the planned ones; Windows still runs the same commands as `native` |

### Guides (FR-009)

| Guide | Change |
| --- | --- |
| `docs/testing.md`, *Windows validation* | when `native` is skipped or shorter, and where a new check that reads `specs/` belongs |
| `docs/testing.md`, first table | the command `ci.py check-specs` |
| `docs/setup.md`, Allegro note | the native checks are no longer "never skipped" |
| `CHANGELOG.md`, Allegro differences | the same correction |

## Threats, failures and cost

| What could happen | What prevents or limits it |
| --- | --- |
| A wrong skip counts as green | `Project checks` accepts it only for `push` with `code=false`; the tests run the real check for each event |
| Neither the long nor the short steps run, and the job is green | A test requires exactly one of the two in each case where the job runs |
| `Changed files` fails or gives no value | Without a value, `native` runs completely. If the job fails after it gave its value, for example while cleaning up, `native` follows the value. `Project checks` fails either way, as today |
| A secret in `specs/` isn't found | The secret scan runs with the same settings as today, and again in the queue |
| A new test reads `specs/` and is forgotten | The test of the list fails in the pull request that adds it. If the new test finds its files without naming a path, only the queue runs it |
| A pull request deletes or renames a file that a test reads | The list is fixed, so the test still runs and fails |
| A pull request changes its own `ci.yml` | Then not only `specs/` changed. As today, reviewers have to see such a change |
| Somebody pushes a branch with a queue name and gets a green run for a commit | It needs write access, and the rules of `main` still require the queue. The other jobs already have this limit |
| The queue passed, but the push can't be matched with it | Everything runs, as today |

**Cost**: `native` starts after `Changed files`, which takes about 7 seconds plus the wait for its
runner. After a change of a `uv.lock`, a pull request downloads the packages once itself (Q2).

## Constitution Check

Checked before and after the design; no violations.

- **II**: no new permission or secret. The secret scan runs for every change. Threats are above.
- **III**: the guides change in the same pull request.
- **IX**: the tests are written first and seen to fail. The queue runs every test before a merge.
- **X**: Enhanced, because a required check changes. Threats, failures, cost and recovery are
  above. The owner of the pipeline and its security has to review the design before the
  approval, so the approval question asks for both.
- **XI, XIV**: a person approves before any change outside this directory. Separate agents
  review, and a person merges.
- **XIII**: `.github/` is shared. It may change here because it is what this feature is about.
- **XV**: no new action, dependency or secret.
- **XVI**: conditions and one command that shares the existing code; no new job or script file.
- Not affected: I, IV to VIII, XVII, XVIII. XII is retired.

## Project Structure

```text
.github/workflows/ci.yml                # conditions, one step, check of the results
code/tools/scripts/ci.py                # check-specs
code/tools/tests/test_ci_policy.py      # tests
code/tools/tests/test_static_checks.py  # tests
docs/testing.md, docs/setup.md, CHANGELOG.md
```
