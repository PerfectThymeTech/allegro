---
feature: 121-voice-text-switch
gate: clarify
round: 3
status: answered
---

# Open questions: clarify round 3

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

Round 2's answers are in `spec.md` (Clarifications, Session 2026-12-15). All
three questions come from those answers. An automatic goodbye is now a leg
end that a later leg may continue (Q5). A later leg may start over at
Welcome when its revision no longer allows the agent (Q4). The Test page
keeps today's end states (Q5).

## Q1: The agent after an automatic voice goodbye

**Question:** When a later leg continues a conversation whose voice leg ended with an automatic goodbye (idle, time limit or another server-side end), which agent should it continue with? (FR-018)

Why it matters: Before it writes the goodbye, the runtime moves the conversation to the Goodbye agent, a quiet `lifecycle` handover. Goodbye reaches no other agent. If that move is saved as the conversation's position, every later leg is answered by Goodbye only. This decides whether continuing through the endpoints (round 2, Q5) picks up where the caller was.

**Recommended:** Option A: an automatic goodbye is a leg end, not the conversation's end (round 2, Q5). The goodbye's transcript and the handover stay in the history, so the agent knows that the call ended and why.

| Option | Description |
| --- | --- |
| A | The agent, community and pending Routing destination active before the automatic goodbye; the move to Goodbye stays in the history as a handover entry but isn't saved as the position |
| B | The Goodbye agent, as saved; it answers every later request and reaches no other agent |
| C | Start over at Welcome, which hands over to Routing without a new greeting, with every entry kept |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q2: The status row when a switch starts over at Welcome

**Question:** Which status row should today's Test page show for a switch whose revision no longer allows the agent, so that the conversation starts over at Welcome and Routing takes over? (FR-028, FR-019)

Why it matters: The confirmed rows say "same agent". In this case the agent does change: the client gets `agent.changed`, and the agent shown on the page changes. A row that says "same agent" would then be wrong.

**Recommended:** Option A: it keeps the confirmed row's shape and tells the tester why the agent shown changed. The no-recap ending is added as in round 2.

| Option | Description |
| --- | --- |
| A | "Switched to text · same conversation, new agent" or "Switched to voice · same conversation, new agent", with " · earlier details may be asked again" added when a voice leg got no recap |
| B | "Switched to text · same conversation" or "Switched to voice · same conversation" (no agent claim); the agent shown changes as today, with the same no-recap ending |
| C | The same-agent row, even though the agent changed |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q3: The Test page after a lost voice leg

**Question:** After a voice leg on today's Test page is lost (broken GPT-Live connection or runtime restart), can the tester continue the same conversation there, or does the test end as today? (FR-028, FR-016)

Why it matters: FR-016 continues the conversation from the last saved history and shows "The last spoken part of the call couldn't be kept." Round 2 ended the test after an automatic goodbye but didn't decide on a lost leg. If the test ends, that copy has no place on the interim page, and the loss path is tested only through the endpoints. A lost browser ends the page anyway.

**Recommended:** Option A: it gives FR-016's copy its surface in this feature and lets the browser suite test the loss path. A lost leg is neither the tester's choice nor a goodbye.

| Option | Description |
| --- | --- |
| A | The page keeps the log and the conversation and shows "The last spoken part of the call couldn't be kept." in the alert row; changing **Mode** to text continues the conversation; **Start** begins a new conversation |
| B | The test ends as today with the error alert, and the log stays until the next **Start**; the loss copy appears only where a later leg continues the conversation (the endpoints, Test Lab #132) |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.
