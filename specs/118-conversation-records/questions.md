---
feature: 118-conversation-records
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A, Q3: A, Q4: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Round 1's answers are recorded in the spec's *Clarifications* section. A fresh
scan of the updated spec found these four gaps. Three come from how text
conversations work today: each turn is one request that any runtime replica
may serve, and the stored history lets the caller continue the same
conversation for 30 days. The issue proposes that a text conversation ends on
goodbye, or when no new turn arrives within the revision's idle timeout (30 to
120 seconds).

## Q1: Text conversations between turns

**Question:** How should the record of a text conversation behave while it waits for the caller's next turn, when no runtime replica is checkpointing it? (FR-009, FR-022)

Why it matters: as written, the 30-second rule ("no checkpoint for 30 seconds
means a runtime restart, outcome `error`") would end every text conversation
whose caller takes more than 30 seconds to type, and drop it from the live
read; that would distort the outcome counts, "Live now" and the restart tests.

**Recommended:** Option A: a waiting caller is never counted as an error, the
live read shows every text conversation that can still continue, and the
issue's proposed idle rule stays as it is.

| Option | Description |
| --- | --- |
| A | The record stays `active` and appears in the live read until the revision's idle timeout passes after the last reply; then it ends with end reason `idle` and an outcome from the normal rules. The 30-second restart rule applies only while a voice session or a text turn is running |
| B | Same end rule as A, but the live read shows a text conversation only while a turn is running (checkpointed in the last 30 seconds) |
| C | Same as A, but text uses a fixed idle limit of 10 minutes, configurable per environment, instead of the revision's 30 to 120 second idle timeout |
| Short | Provide a different short answer (<=5 words) |

## Q2: A turn after the idle close

**Question:** What should happen to the record when a text turn arrives after its conversation was closed as idle, since the stored history lets the caller continue? (FR-001, FR-009)

Why it matters: it decides whether one conversation id always maps to exactly
one record (the single-record read and "what happened in conversation `c1`"),
and whether an ended conversation's outcome can still change.

**Recommended:** Option A: it keeps one record per conversation id, as the
issue's acceptance criteria assume (the record id is the `conversationId`);
the record keeps its start time and bucket and gets exactly one new outcome
when it ends again.

| Option | Description |
| --- | --- |
| A | Reopen the same record: back to `active`, end fields cleared, the new turn's rows appended; it keeps its start time and gets a new end time, end reason and outcome at its next end |
| B | Start a new record for the continuation, with its own id and a reference to the earlier record; both carry the conversation id |
| C | Keep the record ended and record nothing about the late turn except a metric |
| Short | Provide a different short answer (<=5 words) |

## Q3: End time of an idle-closed text conversation

**Question:** What end time, and so what length, should a text conversation closed as idle get? (FR-009)

Why it matters: it sets the "Length" of most text conversations and any
average length; counting the idle wait adds 30 to 120 seconds to every
idle-closed text conversation.

**Recommended:** Option A: the length then measures the conversation itself,
not the wait after the last reply.

| Option | Description |
| --- | --- |
| A | The end of the last reply; the idle wait is not counted |
| B | The moment the idle timeout passed (the last reply plus the idle timeout) |
| Short | Provide a different short answer (<=5 words) |

## Q4: Time that places a record in a range or bucket

**Question:** Which time should place a record in a list range and in an aggregate bucket, and should conversations that are still active count? (FR-017, FR-020)

Why it matters: it decides whether "Conversations today" counts
conversations that started or ended today, whether running conversations
appear in the counts, and how the list and aggregate tests are built.

**Recommended:** Option A: start time matches the list's "Started" column and
its newest-first order and gives every conversation one stable bucket;
running conversations show in totals and channel counts right away, and
outcome counts include only ended conversations, so they can add up to less
than the total.

| Option | Description |
| --- | --- |
| A | Start time. Active records appear in the list and count in the total and by channel; they count by outcome only once they end |
| B | Start time. The list shows active records, but aggregates count only ended records |
| C | End time. Only ended records appear in the list range and in aggregates |
| Short | Provide a different short answer (<=5 words) |
