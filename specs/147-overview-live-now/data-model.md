# Display data

Nothing is stored. The service keeps the last good result and the start of the last
attempt in memory; a restart clears both.

The browser receives one `LiveNow`:

| `LiveNow` field | Content |
| --- | --- |
| `total`, `voice`, `text` | Counts of all running conversations |
| `updated_at`, `age` | Time of the last good read and its age in seconds when the request arrived, negative if the read ended later; empty when unavailable |
| `asked` | The browser's own time from its request, returned unchanged |
| `rows` | At most three `LiveRow`, earliest start first |

| `LiveRow` field | Content |
| --- | --- |
| `channel` | `voice` or `text` |
| `agent`, `community` | Published names, never empty |
| `started_at` | Start time |

An ID that isn't published becomes "Unknown agent" or "Unknown community"; no community
becomes "Default". Conversation, agent and community IDs never leave the service.

Elapsed time is `updated_at` minus `started_at` plus the current age, never below
zero, shown as `m:ss` and from one hour as `h:mm:ss`.

## States

The first matching state wins:

| State | When | Card | Badge |
| --- | --- | --- | --- |
| Loading | No answer yet, or the values are too old and a request has waited less than 10 seconds | "Loading" | Hidden |
| Unavailable | The server has no values younger than 30 seconds, or live data isn't set up, or the values got too old in the browser | "Live data unavailable" and **Retry** | Hidden |
| Nothing running | `total` is 0 | 0 and "No conversations right now." | Hidden |
| Running | Everything else | Counts, bar and rows | "3 live" |

Too old means 30 seconds for the card and 40 for the badge
([Q5](spec.md#clarifications)). The refresh note always shows the time of the last
update, so a failed refresh shows as a time that stands still.

A user without a role gets no values. If the role is lost, the next request clears
those the browser had.
