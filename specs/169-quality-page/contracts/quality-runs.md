# Contract: Quality runs

There is no new endpoint. These are the interfaces that change; the stored form is in
[data-model.md](../data-model.md).

## Start permit

| Permit has | Today | Now |
| --- | --- | --- |
| neither `origin` nor `revision` | Test Lab, live version | same |
| `revision` only | Test Lab, chosen version or draft | same |
| `origin` only | evaluation, live version | same |
| `origin` and `revision` | refused with `invalid_permit_revision` | text conversation of a run with exactly this content |
| `origin` and `revision` in a voice permit | refused | refused |

The runtime reads the named content for this conversation only and compares ID and fingerprint. If the
content is missing, expired or different, the turn is refused. It never uses the live version instead. No
request of a client can name a revision or a copy; only the signed permit can.

Compatibility: permits of today keep their exact bytes and meaning, so runtime and console can be deployed separately.

| Runtime | Console | Result |
| --- | --- | --- |
| new | old | as today |
| old | new | runs on the live version work; conversations of a run on a draft are errors and never passed |
| new | new | runs on drafts work |

## For the page

| Call | Role | Answer or refusal |
| --- | --- | --- |
| overview | editor, tester | target, what would run with its total and time, what is left out, the open run, and the newest run for the target with its summary |
| start, with the target and the total that the dialog shows | editor | the run. `invalid`: nothing to run, or a draft with problems, which are named. `limit_reached`: more than 200 conversations, or a full queue. `conflict`: another total or target, or an open run with callers or Quality run. `unavailable`: no live version, no storage, or no audit record |
| cancel, with the number of the run | editor | the run. An ended run stays as it is |
| conversation, with the number of the run and the position | editor, tester | case or caller, ending, messages and all results |

Without the role the answer is `forbidden`, before anything is read. The total is compared before the limit,
and `conflict` makes the page read the overview again.

## Who reads a run

| Run | Owner, editor | Other editor | Tester | Owner without the editor role |
| --- | --- | --- | --- | --- |
| on the live version | read, cancel | read, cancel | read | read as a tester, else `forbidden` |
| on a draft | read, cancel | `not_found` | `not_found` | `not_found`, or `forbidden` without any role |

`not_found` is the same answer as for a run that doesn't exist. It holds for the run, its answers, results
and conversations, the cancel, the list of runs and trying a judge, on every page. The Conversations page
leaves out the conversations of runs on drafts for everyone. An open run on a draft of someone else
is in the overview of both pages only as "another Quality run is going on".
