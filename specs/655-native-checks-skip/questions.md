---
feature: 655-native-checks-skip
gate: clarify
round: 1
status: answered
presentation_id: P655-1
---

# Open questions: clarify round 1

Answer both in one comment on the pull request, for example
`@copilot P655-1 Q1: A, Q2: A`. An answer you leave out stays open.

**Answered** in [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/658#issuecomment-8238519714): Q1: A, Q2: A.

## Ready

## Q1: Short run

**Question:** If a pull request changed only `specs/`, should `Native checks` run only the checks that read `specs/`, or all of `ci.py check`? (FR-003)

Why it matters: `ci.py check` is one command that mixes both kinds of checks.

**Recommended:** Option A: it is what the issue asks for and saves the most. The merge queue still runs everything before the merge.

| Option | Description |
| --- | --- |
| A | Only what reads `specs/`: whitespace, secret scan, publication guard, the two test files of the tools that read it, the document check and the comparison of the contract. About 5.6 instead of 11.9 minutes. |
| B | All of `ci.py check`, the document check and the comparison of the contract. About 8.4 minutes. Simpler, because no list of checks has to be kept up to date. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-003 and SC-002](spec.md#functional-requirements).
Scope, premises and consequences: the times are estimates from
[one complete run](https://github.com/PerfectThymeTech/allegro/actions/runs/52863071486/job/163649251530).
In both options the job runs and must be green. So `Project checks` accepts a skipped
`Native checks` only on `main` after the queue, which is stricter than the issue.
With A, a new check that reads `specs/` must be added to the list, or it first runs in the
merge queue.

## Q2: Package cache

**Question:** May `main` stop saving the package cache that new pull requests start with? (FR-001)

Why it matters: after the queue, `Native checks` is the only job on `main` that still saves this cache, and `docs/setup.md` warns against skipping such a job.

**Recommended:** Option A: the cache has only 68 MB, so downloading the packages again should cost little. I haven't measured it.

| Option | Description |
| --- | --- |
| A | Yes. After a change of a `uv.lock`, each pull request downloads the packages itself the first time and then uses its own cache. |
| B | No. A small extra job on `main` saves the cache. It needs a runner after every merge, for much less time than today. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-001 and SC-001](spec.md#functional-requirements).
Scope, premises and consequences: only the speed of the preparation is affected, never the
result of a check. Caches saved in the merge queue can't be used by other pull requests.

## Blocked

None.

## Settled

None.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:18cba982b25af3bd25db1422ed697b8a2408e9fb", "presentation_id": "P655-1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
