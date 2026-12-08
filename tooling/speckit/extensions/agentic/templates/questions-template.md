---
feature: [FEATURE]
gate: [clarify|analyze|implement|converge|assess]
round: [N]
status: open
---

# Open questions: [GATE] round [N]

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: B, Q2: yes, Q3: 15 minutes`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

<!--
`status` is `open` while waiting for answers, `answered` once every
question is integrated, or `superseded` when a spec rewrite or plan change
made the questions obsolete. Only `open` blocks the merge check.

Repeat this block for each question (max 5 for clarify, max 10 for analyze):

## Q1: [Topic]

**Question:** [Full interrogative sentence ending with a question mark]? ([FR-### / finding ID])

Why it matters: [One plain-language sentence on the stake.]

**Recommended:** Option [X]: [1-2 sentence reasoning]

| Option | Description |
| --- | --- |
| A | [...] |
| B | [...] |
| Short | Provide a different short answer (<=5 words) |
-->
