# Data Model: Quality page

No new container and no new record. All new fields are optional and are left out when they are empty, so
documents of today keep their exact form.

## Run (`evaluation-run-v1`)

| Field | New | Rule |
| --- | --- | --- |
| `quality` | yes | `true` or missing. Only the Quality service sets it |
| `draft` | yes | Only in a Quality run on a draft |
| `draft.fingerprint` | yes | `policyHash` of the copy, 64 hex digits |
| `draft.expiresAt` | yes | When the copy expires: 24 hours after it was made |
| `draft.agents` | yes | For each agent: ID, name, role, and the name and label of its read-only tools. No instructions |
| `revisionId`, `revisionNumber` | no | For a draft the ID of the copy, and the number of the live version plus one |
| `reason` | value | `copy_expired`: the copy had less than 10 minutes left. The run is `stopped` |
| `startedBy` | no | Decides who reads a run with `draft` |

A run with `draft` needs `quality`, and its `revisionId` is the ID of a copy. A run without `draft` never
names a copy. A Quality run has cases, callers or both, 200 together at most.

## Frozen copy (`test-copy-v1`)

| Field | Change |
| --- | --- |
| `ttl` | `900` for a test in Test Lab, as today, or `86400` for a run. No other value is read |
| `expiresAt` | 15 minutes or 24 hours after it was made. Every read checks it |

Integrity: a run and its number are created in one step, which also refuses a second open run with callers or Quality run. The copy is written before the run; if the run is refused, the copy is discarded, and after a crash or a lost answer in between it is deleted with the run or expires. ID and fingerprint of the copy are in the run and in each permit, and the runtime compares both. The copy never changes. Changes of a run check its ETag, as today.

Transition: stored runs and copies need no change and are read as before. A run without the mark isn't a Quality run. An older app can't read a run with the new fields: its engine skips and logs it, and its list of runs fails. The setting is off everywhere, so no such run exists before this version.

## States of a run on a draft

```mermaid
stateDiagram-v2
    [*] --> waiting: draft checked, audited, copied
    waiting --> active
    waiting --> cancelled: owner cancels
    active --> finished
    active --> cancelled: owner cancels
    waiting --> stopped: copy_expired
    active --> stopped: copy_expired or no_item_started
    finished --> settled: copy deleted
    cancelled --> settled: copy deleted
    stopped --> settled: copy deleted
    settled --> [*]
```

A new live version isn't in it: it doesn't end a run on a draft.

## Answer of the counting (`services/run_summary.py`)

New: for cases and for callers, how many passed and how many ended. A cancelled conversation didn't end.
Both together are the numbers of the whole run.
