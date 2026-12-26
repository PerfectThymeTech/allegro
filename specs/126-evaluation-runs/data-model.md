# Data Model: Run many test conversations by themselves

Documents use camel case.

## Container `evaluation-records`, partition `/bucket`

| Document | Bucket | ID | Fields |
| --- | --- | --- | --- |
| Counter | `runs` | `counter` | `recordType` = `evaluation-run-counter-v1`, `lastNumber` |
| Run | `runs` | `run-<n>` | `recordType` = `evaluation-run-v1`, `number`, `state`, `reason`, `revisionId`, `revisionNumber`, `datasets` (ID and version), `startedAt`, `startedBy`, `startedByName`, `cancelledAt`, `cancelledBy`, `activeAt`, `lastItemStartedAt`, `endedAt`, `settled`, `counts`, `items` |
| Answer | `run-<n>` | `run-<n>-item-<i>-turn-<t>` | `recordType` = `evaluation-answer-v1`, `run`, `item`, `turn` (0 is the greeting), `at`, `texts` |

An item in `items` has its position, the dataset ID and version, the position of the case, `state`,
`reason`, `startedAt`, `endedAt`, `caller` and `conversationId`. It holds no text of the case; that
is in the dataset version, which never changes.

| | States | Reasons |
| --- | --- | --- |
| Run | `waiting`, `active`, `finished`, `cancelled`, `stopped` | stopped: `revision_changed`, `no_item_started` |
| Item | `waiting`, `running`, `finished`, `failed`, `cancelled` | failed: `refused`, `conversation_broke`, `time_limit`, `interrupted`, `not_stored` |

```mermaid
stateDiagram-v2
    [*] --> waiting: start
    waiting --> running: a worker takes it
    running --> waiting: runtime full, nothing started
    running --> finished: every turn answered
    running --> failed: broke, too long or restart
    waiting --> cancelled: run cancelled or stopped
    running --> cancelled: after its current turn
```

A run that is cancelled or stopped changes its state at once. It has ended (`endedAt`) when none of
its items runs. Only then does the next run become active.

**Limits**: 1 active and 5 waiting runs, 200 items per run, 3 running items, 10 minutes per item, 60
minutes without an item starting, 50 runs in a list.

## Container `evaluation-audit`, partition `/dayBucket`

| ID | When | Fields besides the common ones |
| --- | --- | --- |
| `run-<n>-started` | Start | `actorId` |
| `run-<n>-cancelled` | Cancel | `actorId` |
| `run-<n>-finished` | End of a run that wasn't cancelled | `state`, `reason`, `counts` |

Common fields: `recordType` = `evaluation-run-audit-v1`, `dayBucket`, `action`, `run`, `revisionId`,
`datasets` and `timestamp`. `settled` in the run stays false until all due records are stored, so the
background task writes a missing one later.

## Personal data

| Where | What | Who can read it | How long |
| --- | --- | --- | --- |
| Run | Name and ID of the starter, ID of the person who cancelled | Editors and testers: the name only | No expiry; #273 sets one before switching on |
| Audit records | ID of the starter and of the person who cancelled | Nobody through the app | As above |
| Answers | Answers to made-up text | Editors and testers | As above |

Integrity: every change replaces the run on condition of its ETag, and after a conflict it is read again. A new run and the counter are one batch, so a failed start leaves nothing. Answers are only ever created. Stored documents are validated when read, and an invalid one gives `unavailable`.

Transition: the container is empty, so nothing is migrated. When #273 sets an expiry, the counter must be left out of it (`ttl` = -1), so that numbers never start again. Reverting the code leaves the container unused; the `-v1` types allow a later format next to this one.
