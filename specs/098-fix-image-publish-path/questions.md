---
feature: 098-fix-image-publish-path
gate: analyze
round: 1
status: open
---

# Open questions: analyze round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

## Q1: Old path allowed in two places

**Question:** How should we resolve the conflict between SC-003, which allows zero occurrences of the old image path in docs and tests, and FR-004 and FR-010, which need the old path in the test that rejects it and as the source of the one-time copy? (I1, MEDIUM)

Why it matters: as written, SC-003 can't pass. quickstart.md step 3 and T011 already expect these two matches, so the spec and the verification steps disagree.

**Recommended:** Option A: it keeps SC-003 measurable and matches what quickstart.md and T011 already check, with no change to the design.

| Option | Description |
| --- | --- |
| A | Reword SC-003 in spec.md: zero occurrences remain, except the old-path source in the one-time copy instructions of `docs/runbooks/image-publishing.md` (FR-010) and the verifier tests that reject the old path (FR-004) |
| B | Keep SC-003 strict: build the old path from its parts in the tests and the runbook, so a literal search finds nothing |
| C | Accept as a known risk |
| Short | Your own resolution (10 words or fewer) |
