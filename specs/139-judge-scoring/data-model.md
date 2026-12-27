# Data Model: Console v2 · Judges score test conversations

Documents use camel case. Container `evaluation-records`, partition `/bucket`, as in #126.

## Run, two new optional fields

| Field | Meaning |
| --- | --- |
| `judges` | ID and version of each judge at the start, at most 50. Missing: the run is older and isn't scored |
| `judgedAt` | All results exist |

## Judge result, new

Bucket `run-<n>`, ID `run-<n>-item-<i>-<judge ID>`.

| Field | Value |
| --- | --- |
| `recordType` | `evaluation-result-v1` |
| `run`, `item` | Number of the run and position of the conversation |
| `judge` | ID and version |
| `case` | Dataset ID, dataset version and position of the case |
| `revisionId`, `revisionNumber` | What was tested |
| `outcome` | `pass`, `fail`, `unsure`, `score`, `not_applicable` or `error` |
| `score` | 1 to 5, only with `score` |
| `turn`, `reason` | For a verdict: the turn it is about, 0 is the greeting, and 1 to 300 characters in one line |
| `cause` | Only with `not_applicable`: `channel`, `no_expected_agent`. Only with `error`: `no_usable_answer`, `unavailable`, `trace_gone`, `trace_shortened`, `too_long`, `refused` |
| `model` | Name of the deployment that answered; missing when no model was asked |
| `at` | When it was stored |

A score of 4 or more counts as passed; readers derive that. `not_applicable` and `error` never count
as passed or failed.

```mermaid
stateDiagram-v2
    [*] --> missing: conversation finished
    missing --> stored: verdict, not applicable or error
    stored --> [*]: never changes
```

## Tool use judge, one new field

`failedCallsFail`, true or false. Missing means true, so stored judges keep their rule (Q3). True is
never written: a stored judge must equal its own parsed form, and so older ones stay readable.

Rules may be stored with the 1 to 5 scale, but always answer `pass` or `fail`.

## Personal data

A result has no name and no user ID. The reason can repeat made-up text. Editors and testers can read
it. There is no expiry until #273 sets one. Tries and their limit are only in memory.

Integrity: a result is only created, never replaced, and its fixed ID makes a second one impossible. Its fields are checked against each other when written and when read; an invalid document gives `unavailable`. `judgedAt` is set on condition of the run's ETag, and only after the run has ended and every expected result exists.

Transition: no migration. Stored runs and judges without the new fields stay valid. An older app can't read documents with them, so the setting goes off before a rollback. No environment has such documents, because the setting isn't set anywhere.

Compatibility: today's documents, API answers and permits don't change.
