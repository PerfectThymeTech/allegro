# Data model: insights on the Conversations page

Nothing stored changes. These are values in memory.

## What a rule keeps of a conversation

Taken from the record: origin, the revisions it used, whether it is truncated, the first agent, the applied
handovers (time, path, agent, community) and the times of the interruptions. No conversation ID, no text and no caller
data.

## Finding

| Value | Interruptions | Moves |
| --- | --- | --- |
| Sentence | "Interruptions on {agent} up {n}% since {revision}" | "{n} conversations moved from {first} to {second}" |
| Effect | Interruptions of this week minus conversations of this week × earlier rate | Number of conversations |
| Target | Community, or the agent without one, and the live revision | The Routing agent |

Names are those of the live revision. The effect and the IDs of the target stay on the server.

## Result

| Value | Meaning |
| --- | --- |
| Findings | At most three, the largest effect first |
| Skipped | Whether a rule took too long |
| Live revision | The result counts only for this one |
| Calculated at | Kept for one hour from then |

| Findings | Skipped | The card says |
| --- | --- | --- |
| Some | Yes or no | The findings |
| None | No | "Nothing unusual in this week's conversations." |
| None | Yes | "Insights unavailable" with **Retry** |

A failed calculation has no result, and the card says the same as in the last row.
