---
feature: 118-conversation-records
gate: clarify
round: 3
status: answered
---

# Open questions: clarify round 3

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A, Q3: A, Q4: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Rounds 1 and 2's answers are recorded in the spec's *Clarifications* section.
A fresh scan of the updated spec found these four gaps. All of them follow
from round 2's decision that a text record reopens, and from how text works
today (`docs/conversation-endpoints.md`): a failed turn leaves the stored
history unchanged so the caller can retry, Goodbye is an ordinary `lifecycle`
handover after which the same `conversationId` is still accepted, and the
stored history expires 30 days after its last turn.

## Q1: A failed text turn

**Question:** Should a text turn that fails with a public error code, or whose client disconnects, end the conversation's record? (FR-009, FR-010)

Why it matters: it decides whether a text conversation the caller recovers
from by retrying counts as an `error`, and whether "Errors" in the outcome
counts means "failed conversations" or "failed turns".

**Recommended:** Option A: the stored history lets the caller retry, so the
conversation hasn't ended; judging by the last turn matches the existing
`tool_timeout` rule ("the last work item") and doesn't count a recovered
conversation as an error.

| Option | Description |
| --- | --- |
| A | A failed turn does not end the record; it stays `active` until goodbye or idle close (end reason `goodbye` or `idle`). The outcome is `error` only if the last turn failed; the failed turn's public error code is listed on the record |
| B | A failed turn ends the record at once, with the public error code or lost client as end reason and outcome `error`; a retry then reopens it as decided in round 2 |
| C | Same as A, but the outcome is `error` if any turn failed, even when a later turn succeeded |
| Short | Provide a different short answer (<=5 words) |

## Q2: A turn after a goodbye or a runtime restart

**Question:** Should a text turn that arrives after a goodbye, or after a runtime restart ended the record, also reopen the same record, as round 2 decided for an idle close? (FR-001, FR-009)

Why it matters: the runtime accepts both turns today, so it decides whether
the record shows every turn, tool call and handover of a conversation id, and
whether an ended record's outcome can still change after a goodbye or a
restart.

**Recommended:** Option A: one rule for every text end keeps one record per
conversation id and hides no traffic; a retry after a restart is the normal
recovery, and its outcome is recalculated at the next end like any reopen.

| Option | Description |
| --- | --- |
| A | Any later text turn reopens the same record, whatever its end reason (`goodbye`, `idle`, runtime restart), exactly as decided for an idle close |
| B | Reopen after an idle close or a runtime restart; after a goodbye the record stays ended and the late turn is counted only in a metric |
| C | Reopen only after an idle close; after a goodbye or a restart the record stays ended and late turns are counted only in a metric |
| Short | Provide a different short answer (<=5 words) |

## Q3: Length of a reopened record

**Question:** Should the length of a text record that was reopened include the time it was closed between its end and the late turn? (FR-002, FR-009)

Why it matters: a conversation resumed after hours or days would otherwise
show that whole gap as its "Length", which skews average and longest lengths
on the overview and in insights.

**Recommended:** Option A: it is consistent with round 2's decision to leave
the final idle wait out of the length, so the length always measures time in
conversation.

| Option | Description |
| --- | --- |
| A | Length is the sum of the active periods: from the start to the first end, plus from each reopen to the next end; time the record was closed is not counted. The start and end times stay as they are |
| B | Length is the end time minus the start time, including the time it was closed |
| C | Length covers only the last active period, from the latest reopen to the end |
| Short | Provide a different short answer (<=5 words) |

## Q4: When retention starts

**Question:** Should a record's retention (90 days for production, 30 days for test origins) run from its start time or from its last write, given that a text record can reopen? (FR-014)

Why it matters: it sets how long conversation data is actually kept, and
whether a record can expire while its conversation can still continue; a
turn after such an expiry would then find no record to reopen.

**Recommended:** Option A: it matches the stored text history, which expires
30 days after its last turn, so a record never expires before its
conversation can no longer continue, and every record is still deleted on a
fixed schedule once it stops changing.

| Option | Description |
| --- | --- |
| A | Retention runs from the record's last write (its latest checkpoint or end); a reopen extends it |
| B | Retention runs from the start time, a fixed limit per record; a late turn after expiry starts a new record with the same id |
| C | Retention runs from the last write, but never beyond twice the retention after the start time |
| Short | Provide a different short answer (<=5 words) |
