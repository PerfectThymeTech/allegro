---
feature: 098-fix-image-publish-path
gate: analyze
round: 2
status: open
---

# Open questions: analyze round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

Round 1 (Q1: A, SC-003 exceptions) is applied in spec.md.

## Q1: Data-model fields without a task citation

**Question:** How should we resolve the data-model fields that no implementing task cites: `Image path.registry` (fixed `ghcr.io`), `Published image.path`, `Published image.digest` (unchanged digest for the int copy, FR-010) and `Published image.visibility` (public, FR-003)? (C1, HIGH)

Why it matters: without a citation, the implementer has no link from the task to the rule. For example, the copy task could miss that the digest must stay the same. Pass 1 missed this finding. HIGH findings must be fixed and can't be accepted as a risk.

**Recommended:** Option A: it only adds citations to existing tasks. Task IDs and the design don't change.

| Option | Description |
| --- | --- |
| A | In tasks.md, add `data-model.md` citations: `Image path.registry` to T002 and T003, `Published image.path` to T003 and T004, and `Published image.digest` and `Published image.visibility` to T008 (and visibility to T007) |
| B | Trim data-model.md to the fields that tasks already cite (`Image path.owner`, `.repository`, `.image`, `Published image.tag`), and move the digest and visibility rules into the FR-003 and FR-010 text only |
| Short | Your own resolution (10 words or fewer) |
