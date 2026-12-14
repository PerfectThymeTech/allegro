---
feature: 113-fix-int-copy-runbook
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

Round 1 (`Q1: A, Q2: A, Q3: A`, PR #190 comment 7717757285) is integrated in `spec.md` under
`## Clarifications`. The re-scan found one remaining decision.

The agent paused because this decision needs a human. Answer it from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: How the runbook path is verified on a mirror workstation

**Question:** How is SC-001 ("on a mirror workstation, the runbook's copy commands run as written") verified for this fix? (SC-001, FR-001, FR-003, FR-006)

Why it matters: The agent's sandbox has no package mirror, no GHCR sign-in and no Windows or macOS credential helper. It can run the script's tests and reproduce the lock refusal and the hidden Buildx, but it can't run the runbook end to end. Without a decision, SC-001 can't be marked met at converge, or the pull request would merge with the original failure unproven on real hardware.

**Recommended:** Option A: it proves the two reported failures are gone on the workstation where they happened, uses only read-only steps (the copy is already done and verified), and needs no write rights.

| Option | Description |
| --- | --- |
| A | Before merge, the maintainer follows the updated runbook once on a mirror workstation with the read-only steps only: tools preparation, temporary sign-in, Buildx check, preview without `--apply`, sign-out and clean-up, and the credential-free pull of both int references. They confirm the result in a PR comment. `--apply` isn't rerun: it is the preview command plus one flag, and the automated tests cover its write path. The agent verifies everything else in the sandbox. SC-001 is reworded to match. |
| B | The agent's sandbox checks are enough to merge. The maintainer's run moves to the next real copy, rerun or rollback, and SC-001 becomes a post-merge check named in the runbook. |
| C | As A, but the maintainer also reruns `--apply`. Both tags already match, so the script skips them and writes nothing, but the run needs write rights on both packages. |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Answers

Answered by @marvinbuss in PR #190 comment 7717977436: `Q1: A`. Integrated in `spec.md` under
`## Clarifications` → `### Session 2026-12-14` and in SC-001. The maintainer's run is a verification still to
come before merge, not a claim that it passed. `--apply` isn't rerun.
