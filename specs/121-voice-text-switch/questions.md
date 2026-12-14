---
feature: 121-voice-text-switch
gate: clarify
round: 1
status: answered
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B, Q4: A, Q5: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

## Q1: What a switch looks like on today's Test page and in the docs

**Question:** Should today's Test page show a switch as the issue describes, and should the docs draw the two switches as sequence diagrams like the issue's? (FR-028, FR-030)

Why it matters: This is the only screen this feature changes, and the browser tests and docs will check exactly this structure and copy.

The reading to confirm: changing **Mode** during a conversation keeps the log
and the agent shown in the metadata, and adds one status row "Switched to
text · same conversation, same agent" (or "Switched to voice · same
conversation, same agent") before the first turn in the new mode. A refused or
failed switch uses today's alert row with the copy of FR-015 to FR-017, and
the conversation stays in its mode. Stopping a test still clears the
conversation. `docs/conversation-endpoints.md` gets two Mermaid sequence
diagrams, voice → text and text → voice, with the participants Browser,
Management relay, Runtime, History store and GPT-Live, as in the issue.

**Recommended:** Option A: it matches the issue's *Expected visuals or UX* and keeps today's page layout until Test Lab (#132) replaces it.

| Option | Description |
| --- | --- |
| A | Yes, exactly as described above |
| B | Keep **Mode** clearing the conversation; add a separate "Switch to text" / "Switch to voice" button that switches, with the same status rows and diagrams |
| C | As A, but the status row also names the agent ("Switched to text · same conversation, still with <agent>") |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q2: How long saved voice transcripts are kept

**Question:** How long should the voice transcripts that a switch saves into a conversation be kept? (FR-022)

Why it matters: Storing voice transcripts is new stored caller data; retention decides the deletion path, the threat model and what conversation records (#118, #133, #143) can show later.

**Recommended:** Option A: one retention rule for the whole conversation, matching the Console v2 banner "Test transcripts stay with their owner for 30 days.", with expiry as the only deletion path as for text today.

| Option | Description |
| --- | --- |
| A | Kept with the conversation for 30 days after its last leg, like text; expiry is the only deletion path |
| B | Kept only for the console session: a conversation that had a voice leg is deleted when its console session ends; text-only conversations keep 30 days |
| C | Kept for a shorter fixed time (for example 24 hours) after the last leg, then expired |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q3: How the voice assistant learns what was said in text

**Question:** When a conversation switches to voice, how should the speaking model (GPT-Live) learn what was said in the earlier legs, so that it doesn't ask again? (FR-010)

Why it matters: It decides whether the voice assistant can avoid repeating questions on its own, what caller content reaches the speaking model, and how long the switch to voice takes.

**Recommended:** Option A: the latest entries go in as labelled, untrusted conversation (never as instructions), with no extra model call on the switch; the plan must confirm that GPT-Live accepts initial conversation input, otherwise this question comes back.

| Option | Description |
| --- | --- |
| A | The latest earlier turns (caller and assistant text only, bounded, for example 4 KiB) as untrusted conversation items when the voice leg starts |
| B | A bounded recap (for example at most 1,000 characters) written by a text model from the history, given as untrusted conversation |
| C | Nothing beyond the delegation scope: the speaking model delegates, and the working agents answer with the whole history |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q4: When the voice history is saved

**Question:** Should a voice leg's history be saved only when it switches (and at a server-side end), or also after every completed exchange? (FR-014, FR-016)

Why it matters: It decides how much a lost voice leg (broken connection, lost browser, runtime restart) loses, and how many history writes a voice call makes.

**Recommended:** Option A: a lost leg then loses at most the exchange in progress; each save is one bounded, conditional write off the audio path.

| Option | Description |
| --- | --- |
| A | After every completed exchange, at a switch and at a server-side end |
| B | Only at a switch and at a server-side end; a lost voice leg loses everything since its start |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q5: Whether call limits count per leg or per conversation

**Question:** Should the voice idle timeout and the 10-minute call limit count per voice leg, or across all legs of the console session? (FR-018)

Why it matters: It decides when a switched conversation must end, how a goodbye-ended voice leg may continue, and how much voice time one conversation can use.

**Recommended:** Option A: each voice leg behaves exactly like a voice call today; the 20-leg bound (FR-006) and the sign-in expiry cap the total.

| Option | Description |
| --- | --- |
| A | Per voice leg: each voice leg has its own idle timeout and 10-minute limit; text legs have no new limit |
| B | Idle per leg, but the 10-minute limit counts the total voice time of the conversation |
| C | Both per console session: idle and the 10-minute limit run on wall-clock time from the first leg, across voice and text |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.
