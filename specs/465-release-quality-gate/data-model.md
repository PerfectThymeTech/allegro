# Data Model: Quality result before publishing

No new container. Runs, drafts, revisions and approvals are stored as before. One type of notification is
new.

## Quality result (`services/quality_result.py`, not stored)

The answer about one target. The first match wins, in this order, which is the one of the Quality page.

| State | When | Also has |
| --- | --- | --- |
| `none` | No Quality run for this target | |
| `going_on` | The newest one hasn't ended | |
| `damaged` | It ended, but something of it is missing | |
| `none` | It was cancelled or stopped | the reason of a stop |
| `scoring` | It ended, and scores are missing | |
| `outdated` | It tested another content of this draft | |
| `passed`, `failed`, `no_verdict` | The verdict of `run_summary` | passed and ended conversations |

A read that fails or takes too long has no state. Whoever asks the reader treats it as `unavailable`.

- **Target**: a person's own draft (account, creation time and fingerprint of the draft) or a version (its
  ID).
- **Which run counts** is the rule of #169: for a draft the person's newest Quality run on a draft that
  started after this draft was created, for a version the newest one on it.
- **Result of a dataset**: the newest Quality run in the state `finished` that contained it and that the
  person may read, with its version of the dataset, how many of its conversations passed and ended there,
  and the version or draft that was tested.

## Setting

| Name | Values | Rule |
| --- | --- | --- |
| `CALLER_QUALITY_GATE` | absent or `required` | `required` needs drafts and the evaluation setting, or the console doesn't start |

## Notification (`quality-run`, new type of event)

| Field | Rule |
| --- | --- |
| `id` | `quality-run:` and the number of the run |
| `audience`, `onlyFor` | Editors, and only the one who started the run |
| `person` | Empty: nobody else did something |
| `revision` | Number of the version, or the number that the draft would get |
| `tested` | New: `draft` or `live` |
| `outcome` | New: `passed`, `failed`, `no_verdict` or `damaged`, or the reason of the stop: `revision_changed`, `no_item_started` or `copy_expired` |

The two new fields exist only for this type. All other types refuse them.

Integrity: the ID has the number of the run, so a run is one event however often it is sent, also after a restart. The account of the starter never leaves the server. The gate stores nothing: it reads the newest run for the content of the loaded draft, and the publish writes only if the draft and the live version still have the ETags that were read.

Transition: nothing stored has to change. Events of today keep their exact form. An older console skips the new type. The hash of the reviewed settings stays the same while the setting is absent.

## States of the notification

```mermaid
stateDiagram-v2
    [*] --> open: run started
    open --> cancelled: someone cancels
    open --> stopped: stops on its own
    open --> scoring: all conversations done
    open --> finished: done, and no judge to wait for
    scoring --> finished: all scores stored
    finished --> [*]: Quality run finished
    stopped --> [*]: Quality run stopped
    cancelled --> [*]: nothing is sent
```
