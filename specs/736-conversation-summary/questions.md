---
feature: 736-conversation-summary
gate: clarify
round: 1
status: answered
presentation_id: P736C1
---

# Open questions: clarify round 1

The [spec](spec.md) is written, and a person has made these six decisions. Nothing is built yet.
Presentation ID: **P736C1**

- **On the pull request**, add one comment. To accept every recommendation:
  `@copilot P736C1 Q1: A, Q2: A, Q3: A, Q4: A, Q5: A, Q6: A`
- **In a live agent session**, answer in chat when the agent asks.

You can answer some or all questions in one reply; the others stay open. `Q2: recommended` accepts that
recommendation. A short answer of your own may have up to five words. Write `defer Qn: <reason>` to
defer a low-impact question.

**Answered** by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8305593810): Q1: A, Q2: A but replace digits, Q3: A, Q4: B, Q5: A, Q6: A. The [spec](spec.md#clarifications) has each answer.

## Ready

## Q1: Who sees summaries

**Question:** Who sees the summaries: only editors, or also testers, who can open Conversations today? (FR-007)

Why it matters: a summary tells what a person said, and today testers see only times, agents and outcomes.

**Recommended:** Option A: the issue speaks only of editors, and fewer people see content. Testers keep the page as it is today, and the server never sends them a summary.

| Option | Description |
| --- | --- |
| A | Only editors |
| B | Editors and testers |
| Short | Provide a different short answer (up to five words) |

Depends on: none. Covers: [FR-007](spec.md#functional-requirements).
Scope, premises and consequences: The export is for editors only already, so it stays as it is.

## Q2: Check before storage

**Question:** What must the check before storage find in a summary? (FR-005)

Why it matters: the issue refers to an existing check for secrets and personal data, but I found only one for secrets (keys, passwords and access tokens), in the console. Nothing in the code looks for personal data.

**Recommended:** Option A: it is strict, small and needs no second service. It can't recognize a name or an address without digits: only the instructions to the model prevent those, and the privacy review must accept that.

| Option | Description |
| --- | --- |
| A | The known secrets, every digit, e-mail addresses and web links |
| B | The known secrets, e-mail addresses, web links and long numbers such as phone, card and account numbers; short numbers such as "2 invoices" are allowed |
| C | Like A, and also a separate service that recognizes names and addresses; that means a second request, new costs and more than the planned size |
| Short | Provide a different short answer (up to five words) |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope, premises and consequences: In every option, one hit drops the whole summary, and the page says "No summary". With A, a summary that mentions a date or an amount in digits is lost, so the instructions ask for words without numbers.

## Q3: No free capacity

**Question:** What happens if the limits of the judges leave no free place when a conversation ends? (FR-009)

Why it matters: judges and simulated callers share two places, and none of them starts while five conversations are open. In busy minutes, this decides how many conversations stay without a summary.

**Recommended:** Option A: it uses the 30 seconds that the issue allows and needs no stored waiting list. The words of a call stay in memory only for that time.

| Option | Description |
| --- | --- |
| A | Try again until the 30 seconds are over, then "No summary" |
| B | Try once, then "No summary" |
| C | Write it later, when there is room; this keeps the words of a voice call longer |
| Short | Provide a different short answer (up to five words) |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope, premises and consequences: An unusable answer is never asked again, in any option. Conversations always go first.

## Q4: Which conversations

**Question:** Do conversations of simulated callers and quality runs get a summary too? (FR-001)

Why it matters: a run can start many conversations at once, and their summaries would compete with its own judges for the same two places.

**Recommended:** Option A: a run already keeps the words and verdicts of its conversations, so a summary adds little. Real conversations and those from Test Lab get one.

| Option | Description |
| --- | --- |
| A | No, only real conversations and those from Test Lab |
| B | Yes, all conversations |
| Short | Provide a different short answer (up to five words) |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements).
Scope, premises and consequences: With A, conversations of simulated callers and runs say "No summary" in Conversations.

## Q5: End of a text conversation

**Question:** When does a text conversation without a goodbye get its summary, and what happens if it goes on afterwards? (FR-001)

Why it matters: such a conversation counts as ended only after 30 to 120 seconds without a message, and the person can still continue it later. Its recorded end is the last reply, so 30 seconds from there can't be met.

**Recommended:** Option A: the summary always fits the whole conversation. It costs one more request each time a conversation goes on, so it reads "one request for each conversation" as one for each end.

| Option | Description |
| --- | --- |
| A | Within 30 seconds after the waiting time is over; if the conversation goes on, a new summary replaces the old one at the next end |
| B | Within 30 seconds after the waiting time is over; the first summary stays, even if the conversation goes on |
| C | Only text conversations that end with a goodbye get a summary |
| Short | Provide a different short answer (up to five words) |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements).
Scope, premises and consequences: While a conversation goes on, its old summary isn't shown in A. Voice calls aren't affected: they end when the person or Allegro hangs up.

## Q6: Language

**Question:** In which language is a summary written? (FR-013)

Why it matters: the console is in English, but callers may speak other languages, and the planned grouping of reasons has to compare them.

**Recommended:** Option A: every editor can read it, and reasons can be compared and grouped later.

| Option | Description |
| --- | --- |
| A | Always English |
| B | The language of the conversation |
| Short | Provide a different short answer (up to five words) |

Depends on: none. Covers: [FR-013](spec.md#functional-requirements).
Scope, premises and consequences: The mood uses fixed English words in both options.

## Blocked

None.

## Settled

None.

## Presentation

```json
{"gate": "clarify", "revision": "commit:ba7fcd5cd92582520d94cceb30989b8cb4ba1064", "presentation_id": "P736C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"], "prior_ids": []}
```
