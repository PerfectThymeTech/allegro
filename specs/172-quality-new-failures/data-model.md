# Data model: what got worse in your draft

Nothing stored changes. These are values in memory.

## Conversation in two runs

| Kind | The same if these are equal |
| --- | --- |
| Case of a dataset | Dataset ID, dataset version, place of the case |
| Simulated caller | Caller ID, caller version |

A run holds each of them once, as `services/quality_runs.py` starts it.

## Label of a failed conversation

Only conversations of the draft that count as failed get a label. The first matching line decides.

| In the live run | Label | Text |
| --- | --- | --- |
| The conversation isn't there, or in another version | `not_compared` | Not compared |
| It didn't finish: error or cancelled | `not_compared` | Not compared |
| No result of the same judge in the same version | `not_compared` | Not compared |
| That result is an error or "not applicable" | `not_compared` | Not compared |
| That result passes | `new` | New in your draft |
| That result doesn't pass | `also_live` | Also fails live |

Order in the list: `new`, `not_compared`, `also_live`.

## New fields

| Value | Field | Meaning |
| --- | --- | --- |
| `ConversationSummary` | `judged_by` | ID and version of the judge that the row names; none without one |
| `QualityOverview` | `draft`, `live` | What can be chosen; `draft` is empty without one |
| `QualityOverview` | `comparison` | Empty for the live version and for a draft without a result to list: none, going on, damaged, cancelled or stopped |
| `CallerConversation` | `expected`, `expected_agent`, `dataset_id`, `caller_id` | For the dialog and its link; empty if they don't apply |

## Comparison

| State | When | Labels |
| --- | --- | --- |
| `missing` | No finished live run, or it can't be read | None |
| `scoring` | The live run isn't fully scored | None |
| `ready` | The live run is fully scored | One for each failed conversation |

It also holds the live run with its summary and its results without the judges' reasons. The live side is read again if the draft's run or the live version is another one, or if the
state isn't `ready`.
