---
feature: 121-voice-text-switch
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B, Q4: A, Q5: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

Round 1's answers are in `spec.md` (Clarifications, Session 2026-12-14). Q1 to
Q3 are the recap decisions that the Q3 answer asked to flag. In every option,
the recap is never stored, logged or put in an event (FR-032). The plan must
confirm that GPT-Live accepts the recap as conversation content; if it
doesn't, the decision comes back to you rather than falling back to another
option (spec, Assumptions, Speaking model input).

## Q1: What the recap may draw on

**Question:** Which parts of the earlier conversation may the text model use to write the recap for the speaking model? (FR-032)

Why it matters: It decides which caller and tool data reach the speaking model (GPT-Live). Today GPT-Live hears the caller and speaks Allegro's replies but never sees tool calls or results. The threat model and the privacy tests follow from this choice.

**Recommended:** Option A: the speaking model then learns no more than the caller already typed, said, read or heard; tool results stay with the working agents, which keep the whole history.

| Option | Description |
| --- | --- |
| A | Only what the caller and Allegro said or wrote to each other in all earlier legs (typed text, caller speech, voice assistant speech, agent answers, greetings, goodbyes and progress updates); no tool calls or results, handover details or prompts |
| B | The whole shared history of all earlier legs, tool calls and results included |
| C | As A, but only the latest earlier leg |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q2: What happens when the recap fails

**Question:** If the recap isn't written in time or the text model fails, should the voice leg start without it, or should the switch to voice be refused? (FR-033)

Why it matters: It decides whether a slow or failing text model also blocks switching to voice, and whether the voice assistant may ask again for something said in text.

**Recommended:** Option A: the tester still gets voice. The working agents still have the whole history, so only the voice assistant's own questions can repeat something, and monitoring shows the recap outcome.

| Option | Description |
| --- | --- |
| A | Start the voice leg without a recap (delegation scope only); the console shows the normal status row; the switch event records the recap outcome |
| B | As A, but the Test page's status row reads "Switched to voice · same conversation, same agent · earlier details may be asked again" |
| C | Refuse the switch: the conversation stays in text and the console shows "Voice isn't available right now. Keep typing." |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q3: Recap bounds and switch-time targets

**Question:** What size and time limits should the recap have, and what 90th-percentile switch times should each direction meet? (FR-031, SC-003)

Why it matters: The recap adds a text model call before a continued voice leg is ready. Its bounds decide how much the voice assistant learns and how long the switch to voice takes, and Principle VI needs measured targets before release.

**Recommended:** Option A: 1,000 characters is the example of the round 1 option you chose, and 4 seconds is the text greeting's budget, which keeps the switch well inside the voice leg's 10-second admission budget.

| Option | Description |
| --- | --- |
| A | Recap at most 1,000 characters, written within 4 seconds; voice → text at most 2 s; text → voice at most 6 s from the leg request to `ready`, recap included (both at the 90th percentile) |
| B | Recap at most 2,000 characters within 5 seconds (the voice greeting's budget); voice → text at most 2 s; text → voice at most 7 s (both at the 90th percentile) |
| C | As A, but text → voice is only measured, without a target |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q4: Which revision a later leg uses

**Question:** When a revision is published between two legs of a conversation, should the later leg use the newly active revision, or keep the revision the first leg used? (FR-019)

Why it matters: Today each text turn uses the active revision, and the runtime can load only the active one. Keeping the first leg's revision needs a new way to load an earlier revision. #142 (Test Lab: revision, voice and Session tab) plans that path for test snapshots, but it comes after this feature (#121 blocks #132, which #142 depends on).

**Recommended:** Option A: no new revision-loading path and the same behaviour as text today. When #142 adds test snapshots, its permit names the snapshot for every leg of a console session.

| Option | Description |
| --- | --- |
| A | Each leg uses the revision active when it starts, as text turns do today; an active agent that the new revision no longer allows starts over at Welcome with every entry kept; each leg records its revision; #142 decides pinning for test snapshots |
| B | Every leg uses the revision the first leg used (the issue's proposal); this feature adds a way for the runtime to load that revision by id, and a leg whose revision can't be loaded is refused |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q5: The Test page after a voice leg ends on its own

**Question:** After a voice leg on today's Test page ends on its own (idle or time limit, with a goodbye), can the tester continue the same conversation there, or does the test end as today? (FR-028, FR-018)

Why it matters: The runtime allows a later leg after such an end (FR-018). This decides whether the interim page offers it, and what the tester sees and can do after the goodbye.

**Recommended:** Option B: it keeps the interim page's states as today. Continuing after a goodbye stays available through the endpoints (the `int` acceptance run, simulated callers) and later in Test Lab (#132).

| Option | Description |
| --- | --- |
| A | The page keeps the log and the conversation after the goodbye; changing **Mode** or typing continues it with the status row; **Start** still begins a new conversation |
| B | The test ends as today: the log stays visible until the next **Start**, which begins a new conversation |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.
