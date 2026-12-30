# Data model: time to the answer

All new fields are optional and left out if there is no value, so records stored before keep their form.
Times are whole milliseconds.

## AnswerTime

One answer in a spoken conversation, in the order in which the runtime reported it.

| Field | Rule |
| --- | --- |
| `turn` | 1 to 50, a turn of the caller in this conversation |
| `answer_ms` | 0 to 3,600,000, as in the event |
| `first_sound_ms` | 0 to `answer_ms`; none with an older runtime |
| `handover` | true if at least one handover of the turn was applied |
| `estimated` | as the runtime reports it |

## CallerItem and TryItem

| New field | Rule |
| --- | --- |
| `answers` | at most 100 `AnswerTime`; only for a voice conversation that has ended; none means that it was made before this change |
| `untimed` | number of turns without a time, 0 to 50; present exactly if `answers` is |

An empty `answers` with `untimed` above 0 is a conversation of which nothing could be measured.

## AnswerGroup

| Field | Rule |
| --- | --- |
| `count` | number of answers, 0 or more |
| `half_ms`, `most_ms` | the time that 50 % and 90 % of the answers keep; both present exactly if `count` is at least 10; `half_ms` isn't above `most_ms` |
| `slowest` | position of the conversation with the slowest answer; present exactly if `count` is above 0; the lower position if two are equal |
| `slowest_ms` | its time; present with `slowest` |

## RunFigures

| New field | Rule |
| --- | --- |
| `answers` | none for a run from before this change, without voice calls, or with a damaged conversation; otherwise `handover` and `direct` (each an `AnswerGroup`), `untimed` and `estimated` (each 0 or more, `estimated` not above the number of answers) |

Only conversations in the state finished count, as for the response time.

## AnswerLimits

| Field | Rule |
| --- | --- |
| `handover_half_ms`, `handover_most_ms`, `direct_half_ms`, `direct_most_ms` | 500 to 60,000 in steps of 100; the one for 90 % isn't below the one for half in the same group |
| `blocks` | false until an editor switches it on |
| `version` | 0 for the suggested limits, then counts up by 1 |

The suggested limits are 4,000, 6,000, 2,500 and 4,000 with `blocks` false and `version` 0. They are
in the code and are never stored by themselves.

The stored record adds `id` (`answer-limits`), `record_type` (`evaluation-limits-v1`), `changed_at`,
`changed_by` and `changed_by_name`. Its `version` is at least 1. There is one record for each environment.

## Run

| New field | Rule |
| --- | --- |
| `limits` | the `AnswerLimits` when the run started; only for a Quality run with voice calls |

## LimitResult (calculated, not stored)

One for each limit: group, share (50 or 90), limit, measured value or none, slowest conversation, and
`kept`, `missed` or `open`. A value equal to the limit keeps it. The exact milliseconds are compared.
If the rounded value looks equal to a limit that it misses, the sentence shows two decimals.

## Audit record of a change

Action `limits`, version, the four times, the block, who and when. Its ID comes from the record and
the version, so a repeated write creates no second one.

Integrity: The models are strict and check every rule above when reading and writing. The times are written once with the end of a conversation, the figures once with the last score. A change of the limits needs the version that the editor saw and the ETag of the record, so nobody overwrites unseen values. If the audit record of the last change is missing, it is written before the next one.
Transition: Nothing is migrated or recalculated. Older runs have none of the fields and say "Not measured". An older image refuses the new fields: it can't read conversations and runs made since, and reads older ones as before. It ignores the record of the limits, because it asks only for the kinds caller, dataset and judge. Runs expire after 30 days.
