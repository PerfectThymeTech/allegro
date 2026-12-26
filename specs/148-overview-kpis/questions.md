---
feature: 148-overview-kpis
gate: clarify
round: 1
status: answered
presentation_id: P148-1
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P148-1 Q1: A, Q2: A, Q3: B, Q4: A`.
- **In a live agent session**, answer in chat when the agent asks.

You can name any or all questions in one reply. Omitted ones stay open.
`Q2: yes` or `Q2: recommended` accepts that recommendation. A short answer may
have up to five words. Write `defer Qn: <reason>` to defer a low-impact question;
Q1 can't be deferred.

The questions refer to the [specification](spec.md) at revision `a6b0f115`.

## Presentation

```json
{"gate": "clarify", "revision": "a6b0f115", "presentation_id": "P148-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

## Answered

## Q1: Card layout

**Question:** Should the range and the two cards be arranged as described in option A? (FR-001, FR-006, FR-011)

Why it matters: this fixes what people see first and the order in which a screen reader reads it. The first image shows the change of Conversations in green; the issue text asks for a neutral color.

**Recommended:** Option A: It matches your images and gives the line enough room in a one-column card. Where the image and the text differ, the text is the acceptance criterion.

| Option | Description |
| --- | --- |
| A | As in the issue. The range sits on the right of the page header. Each card shows, from top to bottom: label, large value, change with its comparison, and a line across the card's width. The Conversations change is neutral, as the text says. |
| B | The same, but with the line next to the value, as the existing v2 KPI card draws it today. |
| Short | Provide a different short answer (5 words at most) |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements), [FR-006](spec.md#functional-requirements), [FR-011](spec.md#functional-requirements).
Scope: Layout and reading order of the range and both cards. Premises: The issue's images are the visual reference; The issue text sets a neutral color for the Conversations change. Consequences: Sets the visual decision. Option A needs a small addition to the v2 card components.

## Q2: Diagram

**Question:** Does this feature need a new diagram in the documentation? (FR-002)

Why it matters: a required diagram must be drawn, indexed and maintained.

**Recommended:** Option A: It is one read of data that already exists, with no new service, endpoint or stored data.

| Option | Description |
| --- | --- |
| A | No. A table of the three ranges and a short text in the Overview documentation are enough. |
| B | Yes. Add a diagram of how the figures travel from the conversation records to the cards. |
| Short | Provide a different short answer (5 words at most) |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements).
Scope: Documentation of the two cards and the time range. Premises: The existing conversation aggregates are read unchanged. Consequences: Sets the diagram decision for the plan and the documentation.

## Q3: 7-day period

**Question:** Which period does "last 7 days" cover? (FR-002)

Why it matters: it decides which conversations count and what the previous 7 days are. The latency (#149) and traffic (#161) cards use the same period later.

**Recommended:** Option A: It gives seven points, one per day, and extends the way "Conversations today" counts. With B the line has up to eight points, and the first and last are only parts of a day. The trade-off: in A today is still incomplete, so early in the day it covers little more than six days.

| Option | Description |
| --- | --- |
| A | Today and the six days before it, in UTC days, up to now. Compared with the same stretch one week earlier. |
| B | Exactly the last 168 hours, up to now. Compared with the 168 hours before. |
| Short | Provide a different short answer (5 words at most) |

Depends on: none. Covers: [FR-002](spec.md#functional-requirements).
Scope: The 7-day period and its comparison, for these and later Overview cards. Premises: The 7-day line uses one interval per UTC day, as decided in the issue. Consequences: Sets the 7-day row of FR-002. Both options compare periods of equal length.

## Q4: Trend line

**Question:** What should the small line in each card show? (FR-006)

Why it matters: the same data can give a line that goes up and down or one that only rises.

**Recommended:** Option A: It shows when conversations took place and when the share changed. With B the Conversations line can only rise, so a quiet hour is hard to see.

| Option | Description |
| --- | --- |
| A | Each interval on its own: conversations started in it, and the resolved share of those that ended. Intervals without an ended conversation are skipped in the Resolved line. The newest interval is still running, so its count can be low. |
| B | The running result since the start of the period: total conversations so far, and the resolved share so far. It ends at the value on the card. |
| Short | Provide a different short answer (5 words at most) |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
Scope: The trend line of both cards in all ranges. Premises: Intervals are 5 minutes for 1 h, an hour for 24 h and a day for 7 days, as decided in the issue. Consequences: Sets what the line in FR-006 shows, including gaps in the Resolved line.

## Blocked

None.

## Settled

Q1 to Q4: option A each, for revision `a6b0f115`, in [answer P148-1](https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8088888495)
from @marvinbuss's account. Decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
these are not personal decisions of @marvinbuss.

- Q1: As in the issue's images, line across the card's width, neutral change of
  Conversations. Covers: [FR-001, FR-006, FR-011](spec.md#functional-requirements).
- Q2: No diagram; a table of the three ranges and a short text. Covers:
  [FR-002](spec.md#functional-requirements).
- Q3: Today and the six days before it, in UTC days, up to now, compared with the
  same stretch one week earlier. Covers: [FR-002](spec.md#functional-requirements).
- Q4: Each interval on its own. Covers: [FR-006](spec.md#functional-requirements).
