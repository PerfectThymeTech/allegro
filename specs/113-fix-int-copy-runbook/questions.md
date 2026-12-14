---
feature: 113-fix-int-copy-runbook
gate: clarify
round: 1
status: answered
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: B, Q2: yes, Q3: 15 minutes`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

## Q1: Where the short-lived GHCR credential may live

**Question:** Where may the maintainer's short-lived GHCR credential be stored while the temporary Docker configuration is in use? (FR-003)

Why it matters: The runbook today says "memory-backed configuration or credential helper, not on disk", but on Windows and macOS an empty temporary configuration makes `docker login` fall back to the operating system's credential store, which is shared with the normal configuration, so signing out of the temporary one also signs out any normal `ghcr.io` sign-in.

**Recommended:** Option A: it works on every platform the development setup supports, keeps the token out of plain-text files, and the runbook can warn about the shared sign-out explicitly.

| Option | Description |
| --- | --- |
| A | Per platform: on Linux (and WSL) put the temporary configuration on memory-backed storage (`$XDG_RUNTIME_DIR` or `/dev/shm`) so the file credential stays in memory; on Windows and macOS use the operating system's credential helper (Credential Manager or Keychain) from the temporary configuration. Afterwards `docker logout ghcr.io` and delete the directory; the runbook warns that this also removes a normal `ghcr.io` sign-in held by the same helper. |
| B | Memory-backed only: require running the copy from Linux or WSL with the temporary configuration on memory-backed storage; no operating-system credential helper on Windows or macOS. |
| C | Allow a temporary configuration on ordinary disk with the credential in its file, deleted right after sign-out (weakens today's "not on disk" rule). |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q2: Whether the script names a missing Buildx

**Question:** Should this fix also change the copy script so that a missing Buildx produces its own failure reason instead of `inspection_inconclusive`? (FR-005)

Why it matters: The issue marks the script change as optional; including it adds a code change and tests, leaving it out keeps this a documentation-only fix where the cause stays hidden in the script's output.

**Recommended:** Option A: a check before any lookup makes the cause obvious (`buildx_unavailable`) without weakening fail-closed behavior, and it is small and fully testable with the existing stubs.

| Option | Description |
| --- | --- |
| A | Yes: before any lookup, the script checks that Buildx runs and otherwise stops with `buildx_unavailable` (exit 2, no writes); registry problems keep `inspection_inconclusive`. |
| B | Yes, but keep the `inspection_inconclusive` reason and add the cause to it (for example `inspection_inconclusive: buildx_unavailable`), so tooling that matches the old prefix keeps working. |
| C | No: documentation only (the runbook's Buildx check covers it); the script stays unchanged. |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Q3: Which command the runbook gives for mirror workstations

**Question:** Which script invocation should the runbook give for a workstation that uses the package mirror? (FR-001)

Why it matters: The command decides whether the copy runs with the hash-checked versions of the tools lock or with a version typed into the runbook that can drift from the lock.

**Recommended:** Option A: it is the path `docs/development-setup.md` already documents, follows the lock with hash checks, and repeats no version in the runbook.

| Option | Description |
| --- | --- |
| A | Prepare once with `ci.py prepare` (which loads the ignored mirror settings), then run the script in the prepared tools environment without syncing (`uv run --project code/tools --no-sync ...`); keep `--locked` for CI and the public registry. |
| B | Document only a pinned one-off command (`uv run --no-project --with httpx==<locked version> ...`), with a test that keeps the version equal to the lock. |
| C | Document both A and B, with A preferred. |
| Short | Provide a different short answer (<=5 words) |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

## Answers

Answered by @marvinbuss in PR #190 comment 7717757285: `Q1: A, Q2: A, Q3: A`. Integrated in `spec.md` under
`## Clarifications` → `### Session 2026-12-14` (FR-001 to FR-005, FR-008, SC-003).
