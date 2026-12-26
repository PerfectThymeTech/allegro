# Data model: turn timing

Nothing here is stored. The collector drops a turn as soon as it is reported.

## Turn

| Field | Meaning |
| --- | --- |
| `mode` | `text` or `speech` |
| `delegated` | The agents worked on the turn. Always true for text. |
| `interrupted` | The caller spoke again before the answer started |
| `estimated` | A start or end wasn't known exactly |
| `started` | Text: request arrived. Voice: caller stops. |
| `accepted` | The runtime accepted the work |
| `handed_over` | Voice: the answer went to the voice service |
| `ended` | Text: just before `text.completed`. Voice: first audio sent. |
| `runs` | Agents in order. Steps in a row by the same agent form one run. |
| `tools` | In each run: tool id, start, end, completed or failed |
| `handovers` | From, to and result, in order |
| `steps`, `allowed` | Steps used, and the time allowed for this work item |

## Phases

Each main phase starts where the previous one ends. All moments are rounded
to whole milliseconds **before** durations are computed, so the sums are exact.

| Turn | Main phases in order |
| --- | --- |
| Text | `received` (request → accepted), `delegated` (→ first agent step), one `agent` per run, `reply` (first text of the final step → `ended`) |
| Voice, delegated | `end_of_turn` (caller stops → accepted), `agents` (→ handed over), `speech_starts` (→ first audio sent) |
| Voice, undelegated | `end_of_turn` (caller stops → first audible answer audio received), `speech_starts` (→ sent) |

- In a text turn, an agent run ends where the next run or the reply begins. A
  step that writes text and then calls a tool or hands over isn't the final step.
- In a voice turn, `agent` entries lie inside `agents`.
- `tool` entries lie inside the `agent` entry before them.
- For an expired text conversation, `received` includes the new greeting.

## Voice turn

```text
listening ──caller words──▶ waiting ──delegation──▶ working ──answer handed over──▶ speaking ──first audio──▶ done
                              │                        │                               │
                              │ audible audio          └──────── caller words ─────────┴──▶ done, interrupted
                              ▼
                      possible answer ──caller words, goodbye or stop──▶ done, undelegated
                              └──delegation──▶ remark, dropped
```

Rules that the diagram doesn't show:

- Only words that the runtime accepts as caller speech count, for the turn and
  for the timeline (`observed_speech`). A stray transcript changes nothing.
- Words that start at or before a delegation's position belong to that turn.
  Later words interrupt it. This is how the runtime already assigns words to
  a delegation (`SpeechFragments.consume`).
- Words that arrive after a possible answer but began before it belong to its
  turn. Only words that began after it are the caller speaking again.
- Words that arrive late but were spoken between a possible answer and the
  delegation make that answer a turn of its own. It is reported first.
- A new delegation before the first audio also interrupts the turn.
- After an interruption, audio of the old answer never counts as an answer to
  the new words.
- If "caller stops" would be after the delegation, or no words arrived in
  time, the turn counts from the delegation and is `estimated`.
- If "caller stops" would be after the first audible answer audio of an
  undelegated turn, the turn counts from that audio, so `end_of_turn` is 0, and
  is `estimated`. No phase is ever negative.
- An undelegated turn without a usable end counts from the arrival of the last
  caller words and is `estimated`.
- Words that arrive only after the event was sent don't change it.
- A new voice connection within a test starts a new timeline.

## End of a turn

| End | Event, if asked | `test.turn` |
| --- | --- | --- |
| Answer started (voice) or `text.completed` is next (text) | Yes | `success`, `completed` |
| Caller spoke again first | Yes, `interrupted`, `totalMs` is null | `success`, `interrupted` |
| Failure, time limit, lost client, or test ended after a delegation but before its answer | No | `failure`, `failed`, with durations so far |
| Caller words with neither an answer nor a delegation | No. The next words continue the same turn. | None |
| Undelegated answer played, then the client is lost | No, there is no connection left | `success`, `completed` |
| Greeting or goodbye | No | None |
| Clarification request in voice | Yes, no agents and no steps | `success`, `completed` |

A text turn counts from the moment the test is admitted. Refused requests are
not turns. A later failure to save the history doesn't change a completed turn;
`history.store` reports it.

## Limits

At most 32 phases and 4096 bytes of compact UTF-8 JSON for the `timing` value.
If it is larger, the collector removes tool entries from the end, then
handovers from the end, until it fits. It then sets `truncated`. Main phases,
agents, totals and limits always stay. They fit, because ids have at most 128
characters and a turn has at most 8 steps.
