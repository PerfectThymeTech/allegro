# Display data

Nothing is stored. Both cards are derived from the accepted answer of the current period in
[#148](../148-overview-kpis/data-model.md#accepted-answers), which the server keeps in memory
for 60 seconds.

## Voice and text

One point per interval, in the order of the answer. A missing channel is zero.

| Range | Subtitle | Time of a point | Peak |
| --- | --- | --- | --- |
| `1h` | Conversations per 5 minutes, last hour (UTC) | Start, "15:05" | "peak 9 at 15:05" |
| `24h` | Conversations per hour, today (UTC) | Start, "16:00" | "peak 101 at 16:00" |
| `7d` | Conversations per day, last 7 days (UTC) | Day, "21 Dec" | "peak 540 on 21 Dec" |

| Case | Shown |
| --- | --- |
| No conversation in any interval | "No conversations in this period" |
| One interval | "17 conversations since 00:00: 12 voice, 5 text", no chart |
| Two or more | Chart, summary and table |
| Voice and text of an interval don't add up to its total | "Traffic data unavailable" and "Routing data unavailable" |

An interval without conversations is a point at zero. The peak is the first highest total.
The summary names the total, both channels and the peak: "540 conversations: 400 voice, 140
text. Peak 101 at 16:00." The table has Time, Voice, Text and Total for every point.

## Where calls go

Subtitle "After routing". `named` are the communities of the published revision with at least
one conversation, highest count first, then by name, then by identifier.

| Row | Count | Shown when |
| --- | --- | --- |
| Up to four of `named` | `byFirstCommunity` of each | It received a conversation |
| Other communities | All other entries of `byFirstCommunity`, also removed communities | The count is above zero |
| Ended at routing | `byOutcome.ended_at_routing` | The list has any conversation |

`share = floor(100 × count ÷ sum of the rows)`. The points missing to 100 go one each to the
largest remainders, the upper row first when they are equal. Without any count the card says
"No routed conversations in this period".

The note reads: "Each conversation counts for the first community it was handed to. One that
ended before that counts only if the Routing agent said goodbye itself."

## Page state

`OverviewTrafficState` holds finished values only:

- `shown_for`: the range the values belong to, empty while nothing is loaded. The cards show
  values and errors only while it equals `OverviewKpiState.range`, and are loading otherwise.
- `traffic`: the summary, the text for no or one interval, the points of the areas and the
  position and text of the peak. `ticks`, `times` and `points`: the scale, the labels and the
  rows of the table.
- `routes`: name, percent and whether the row is a community, for each row, at most six.
- `traffic_error`, `routing_error`, `announcement`.
- The number of the newest load, which stays on the server.

| State | Voice and text | Where calls go |
| --- | --- | --- |
| Loading | Title and subtitle of the selected range | Title and subtitle |
| Ready | Chart or text; stays while an automatic refresh runs | Rows and note, or text; stays the same way |
| Totals can't be read, or the role is refused | "Traffic data unavailable", **Retry** | "Routing data unavailable", **Retry** |
| Names can't be read | Ready | "Routing data unavailable", **Retry** |

Only the newest load writes. A result or failure of an earlier one, for another range or for the
same, changes nothing. **Retry** loads all
four cards and first moves focus to its card. If an automatic refresh removes a focused **Retry**,
its card takes the focus. After a range change or **Retry** the announcement is, for example, "Voice and text:
peak 101 at 16:00. Where calls go: most to Billing, 41%." It uses the text of the card when there
is no chart or no row, and is empty after a failure or a refresh.

## Log event

`overview.traffic` with `range` (`1h`, `24h`, `7d`), `outcome` (`success`, `failure`) and
`duration` (`under_1s`, `1s_to_5s`, `over_5s`), once for each load whose totals could be read.
It is a failure when either card is unavailable. Refused users write nothing.
