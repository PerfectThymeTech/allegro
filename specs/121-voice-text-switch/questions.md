---
feature: 121-voice-text-switch
gate: clarify
round: 4
status: open
---

# Open questions: clarify round 4

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

Round 3's answers are in `spec.md` (Clarifications, Session 2026-12-15).
A fresh scan of the updated spec found three questions. Q2 and Q3 come from
round 3: a later leg may now continue after an automatic goodbye or a lost
voice leg, and the Test page continues in text after a lost leg. Q1 was in
the spec from the start: the spec counts each text turn as a leg, and the
scan found that this conflicts with the 20-leg bound.

## Q1: What the 20-leg bound counts

**Question:** Should the 20-leg bound count every text turn, so that a conversation ends after 20 text turns and voice legs together, or only the stretches between switches? (FR-006)

Why it matters: The spec defines a leg as one voice session or one text turn, because each text turn needs its own permit and admission slot, as today. Read that way, FR-006 caps every conversation, text-only conversations included, at 20 turns. Today a text conversation has no turn limit, only its size limits. User story 3, scenario 4, says that a refused further switch keeps the conversation in its current mode, which suggests that text turns go on. The bound decides the data model, the refusal tests and whether text-only conversations change.

**Recommended:** Option A: text-only conversations behave as today, and the bound still caps switches and the extra recap calls. It matches the issue's "a further switch is refused with `limit_exceeded`".

| Option | Description |
| --- | --- |
| A | Each text turn stays a leg for permits, slots, revisions and records, but the bound counts stretches: each voice leg and each run of consecutive text turns. At 20 stretches, a switch or a new voice leg is refused with `limit_exceeded`, and text turns in the current text stretch go on |
| B | Every leg counts, as written: at most 20 text turns and voice legs together in every conversation, text-only ones included; a 21st text turn is refused with `limit_exceeded` |
| C | Only voice legs count: at most 20 voice legs per conversation; text turns never count |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q2: Which later legs count as a switch

**Question:** When the next leg is in the other mode but the voice leg before it ended without a switch (stopped, automatic goodbye or lost), does it count as a switch, with its own `conversation.switch` event and "Caller switched to text" timeline row? (FR-023, FR-025)

Why it matters: After round 3, a text turn may continue after an automatic goodbye or a lost voice leg, and the Test page shows the "Switched to text" status row after a lost leg. FR-023 and FR-025 don't say whether that text turn emits a switch event. So the switch counts, the "switched mid-call" flag for #118 and SC-004's one-event-per-switch check can't be tested yet. A voice leg after another voice leg (for example after a lost leg) changes no mode, yet it gets a recap, and FR-023 records the recap's outcome and the leg's revision only in switch events.

**Recommended:** Option A: the switch events and the channels list in records then always agree, and the reason still tells a requested switch from a continuation after a leg end. The leg event records the recap and the revision of every leg, including a voice leg after a voice leg.

| Option | Description |
| --- | --- |
| A | Every leg in a different mode from the leg before it is a switch: one `conversation.switch` event and one timeline row. Its reason says how the earlier leg ended (requested, `stopped`, an automatic goodbye code or lost), and `switch_seconds` is given only for a requested voice → text switch and for every text → voice switch. Every leg start also emits one content-free leg event with its mode and revision id, plus the recap's outcome, size and duration for a continued voice leg |
| B | Only a requested voice → text switch and a voice leg after a text turn are switches; a text turn after a voice leg that ended any other way is a continuation without a switch event or timeline row. The same leg event as in A records every leg |
| C | Switches as in A, with no leg event; a voice leg after a voice leg also emits a `conversation.switch` event (voice to voice) that carries its recap and revision |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q3: Which voice endings the Test page treats as lost

**Question:** Which voice leg endings after `ready` should today's Test page treat as a lost leg (keep the log and conversation and show "The last spoken part of the call couldn't be kept."), rather than ending the test with the error alert as today? (FR-028, FR-016)

Why it matters: After `ready`, a voice leg ends either with `ended` or with `error`, or its connection just closes. A broken GPT-Live connection ends with an `error`, and a runtime restart closes the connection. Other errors can end a leg too, for example `limit_exceeded` (a work deadline or a frame limit) or `internal_error`. For some of these, continuing would likely fail again, or the loss copy would be wrong. The browser engine and the browser tests need one rule.

**Recommended:** Option B: the loss copy is true for the causes that round 3 named, and the other errors keep their own alert, which points to a limit or a defect. The endpoints still allow continuing after any leg end (FR-025).

| Option | Description |
| --- | --- |
| A | Every end after `ready` other than `ended`: any `error`, or the connection closing without `ended` |
| B | Only the causes that round 3 named: an `error` that reports a broken speaking-model connection, or the connection closing without `ended` or `error` (runtime restart); every other error ends the test as today, with its own alert |
| C | As B, but every other error also keeps the log and conversation, with its own alert instead of the loss copy, and changing **Mode** to text continues the conversation |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.
