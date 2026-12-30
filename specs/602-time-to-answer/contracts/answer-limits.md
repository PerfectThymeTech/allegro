# Contract: limits for the time to the answer

Two operations of `EvaluationService`, called by the state of the Quality page on the server. There is
no new HTTP route. The browser never decides who may do what.

| Operation | Who | Result |
| --- | --- | --- |
| `limits(actor)` | testers and editors | the current [`AnswerLimits`](../data-model.md#answerlimits); the suggested ones with version 0 if none are saved |
| `save_limits(actor, content, expected_version)` | editors | the saved limits with the next version, and whether the audit record is still pending, as for other content |

`content` has the four times in milliseconds and `blocks`. `expected_version` is the version that the
form showed, 0 for the suggested limits.

| Refusal | When | What the page says |
| --- | --- | --- |
| `forbidden` | not an editor (saving) or neither tester nor editor (reading) | the present words for a missing right |
| `invalid` | a value outside the rules, an unknown or a missing field | the rule, at the field |
| `conflict` | the version has moved on | somebody else has changed the limits; the form keeps the entered values and shows the current ones |
| `unavailable` | the store can't be read or written, or its record is damaged | that the limits can't be read now; the times stay visible |

Starting a Quality run with voice calls reads the limits first. If this fails, the start is refused as
`unavailable`, and no run is created. Runs without voice calls don't read them.

One log event, `evaluation.limits.saved`, has only the version and whether the block is on.

Compatibility: Existing operations don't change. The verdict of a run keeps its words (`passed`, `failed`, `no_verdict` and the others), so the publish gate and its codes stay as they are; `failed` can now also come from a limit. An older console doesn't know the record and leaves it alone.
