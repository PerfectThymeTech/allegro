# Contract: log event `test.delegation`

The runtime writes this event for operators when a voice request ends. Its name, outcomes, reasons
and other fields stay as in
[feature 007](../../007-shared-conversation-history/contracts/observability.md). Two fields change:

| Field | Value |
| --- | --- |
| `untranscribed` | `true` if words were missing at the end of the wait: the last transcribed word ends more than 1.5 seconds before the handover, or the request has no transcribed word and the transcript hasn't reached the handover. Otherwise `false` |
| `transcript_gap_seconds` | New and optional. The seconds from the end of the last transcribed word to the handover at the end of the wait, 0 to 600. 0 if the word ends after the handover. Left out if the request has no transcribed word |

- With a gap in the event, `untranscribed` is `true` exactly if the gap is above 1.5.
- The event never contains words. Like for the other fields, a value outside the allowed range or
  of another type is refused.

Compatibility: The new field is optional, so existing queries keep working. The share of events with untranscribed true falls because the rule is narrower, so shares from before this change can't be compared with later ones.
