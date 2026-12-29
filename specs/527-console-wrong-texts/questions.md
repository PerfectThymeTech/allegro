---
feature: 527-console-wrong-texts
gate: clarify
round: 1
status: answered
presentation_id: P527-1
---

# Open questions: clarify round 1

All three are answered. They needed a person; the issue decides the rest. The answers came in a comment on
the [pull request](https://github.com/PerfectThymeTech/allegro/pull/529):
`P527-1 Q1: A, Q2: A, Q3: B`.

Presentation ID: **P527-1**.

### Presentation

```json
{
  "gate": "clarify",
  "revision": "commit:4800704f50a8213e5b37a6cbbc81e2a33b40105f",
  "presentation_id": "P527-1",
  "ready_ids": [
    "Q1",
    "Q2",
    "Q3"
  ],
  "prior_ids": []
}
```

## Questions

## Q1: Runs with some conversations without a verdict

**Question:** When only some conversations of a run have a verdict, should the pass rate and "N of M passed" leave out those without one?

Why it matters: Changes only the numbers shown. The verdict, thresholds and publishing gate stay the same. If no conversation has a verdict, Quality shows no pass rate in every option.

**Recommended:** Option A: A conversation nobody could judge isn't a failure, and one rule keeps the same run from showing different numbers on different pages. This replaces agent decision Q6 of #167.

| Option | Description |
| --- | --- |
| A | Leave them out wherever this result shows: Quality, Simulated callers, the last result of a dataset and Ready to publish |
| B | Leave them out on Quality only; the other pages count as today |
| C | Count them as today; only drop the numbers on Quality when no conversation has a verdict |
| Short | Give a different short answer (up to 5 words) |

Depends on: none. Covers: [FR-006 of 527-console-wrong-texts](../527-console-wrong-texts/spec.md#FR-006), [FR-015 of 167-simulated-caller-runs](../167-simulated-caller-runs/spec.md#FR-015).
Scope: Runs in which some conversations have no judge that can block a release. Premises: Today a conversation without a verdict counts as not passed. Agent decision Q6 of #167 counts all conversations that ended; no person decided it. Conversations with an error keep counting as not passed.
Decision label: `mixed-run-counting`. Presented at `commit:4800704f50a8213e5b37a6cbbc81e2a33b40105f`.

**Answer:** A, on every page that shows this result. One function counts, and all pages use it. The verdict, the thresholds and the release gate stay as they are.
[@marvinbuss, 2026-12-29](https://github.com/PerfectThymeTech/allegro/pull/529#issuecomment-8169521958)

## Q2: Advisory failures in Latest run

**Question:** Should "Latest run" on Simulated callers also list conversations that only an advisory judge failed?

Why it matters: The verdict and the counts of passed and failed conversations stay the same in both options.

**Recommended:** Option A: Both cards show the same kind of run, and otherwise an advisory failure of a caller could be opened from one page and not from the other.

| Option | Description |
| --- | --- |
| A | Yes, below the other failures and marked "advisory", as on Quality |
| B | No, only on Quality |
| Short | Give a different short answer (up to 5 words) |

Depends on: none. Covers: [FR-008 of 527-console-wrong-texts](../527-console-wrong-texts/spec.md#FR-008).
Scope: The card Latest run on Simulated callers. Premises: Issue 527 asks for this list on Quality and doesn't mention Latest run. Latest run shows up to three failures and the number of the others.
Decision label: `advisory-latest-run`. Presented at `commit:4800704f50a8213e5b37a6cbbc81e2a33b40105f`.

**Answer:** A, below the others and marked "advisory".
[@marvinbuss, 2026-12-29](https://github.com/PerfectThymeTech/allegro/pull/529#issuecomment-8169521958)

## Q3: Agent names in an export

**Question:** Should an exported conversation with a draft name its agents as the page will, or keep "Unknown agent"?

Why it matters: With A, two exports of the same conversation can differ after a new version goes live.

**Recommended:** Option B: A file is kept, and names from a later live version could be wrong for the draft that ran. It also keeps this pull request small.

| Option | Description |
| --- | --- |
| A | The same names as on the page |
| B | Keep "Unknown agent" and "Unknown community", as #349 decided |
| Short | Give a different short answer (up to 5 words) |

Depends on: none. Covers: [FR-011 of 527-console-wrong-texts](../527-console-wrong-texts/spec.md#FR-011).
Scope: Exported files of conversations with a draft. Premises: Issue 349 decided that such a conversation is exported with "Unknown agent" and "Unknown community". Issue 527 asks for the names on the page only. The names on the page come from the version that is live when it is read.
Decision label: `draft-export-names`. Presented at `commit:4800704f50a8213e5b37a6cbbc81e2a33b40105f`.

**Answer:** B, the export keeps "Unknown agent".
[@marvinbuss, 2026-12-29](https://github.com/PerfectThymeTech/allegro/pull/529#issuecomment-8169521958)

## Blocked

None.

## Settled

Q1, Q2 and Q3, by the answers above.
