---
name: speckit-agentic-pr
description: Open or refresh the feature pull request and its status block
compatibility: Requires spec-kit project structure with .specify/ directory
metadata:
  author: PerfectThymeTech/agentic-engineering
  source: extension:agentic
  version: 1.3.1
---

# Agentic Pr Skill

# Sync the feature pull request

## User Input

```text
$ARGUMENTS
```

## Goal

Keep exactly one pull request per feature. It links the issue, shows the gate
ledger and any open questions, and leaves draft state only when every gate
has passed. The pull request is the place people track progress and answer
questions from any device.

## Steps

1. Run `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json` from the repository root and parse `FEATURE_DIR`, `ISSUE`,
   and `BRANCH`. Read `<FEATURE_DIR>/spec.md` for the feature title and a one
   to three sentence summary.

2. Build the status block:

   ```markdown
   <!-- sdd-status:start -->
   ### SDD status
   <output of: python3 .specify/extensions/agentic/scripts/python/gates.py status --feature-dir <FEATURE_DIR>>

   Artifacts: [spec](<FEATURE_DIR>/spec.md) · [plan](<FEATURE_DIR>/plan.md) · [tasks](<FEATURE_DIR>/tasks.md) · [gates](<FEATURE_DIR>/gates.md) · [questions](<FEATURE_DIR>/questions.md)

   <If questions are open: list "Q<n>: <question> (recommended: <option>)" lines and the answer instructions>
   <!-- sdd-status:end -->
   ```

   Link only to artifacts that exist. The `SDD gates` check also rewrites
   this block from the ledger on every run (`tooling/ci/status_block.py`), so
   it catches up even if a session ends before this step.

3. Build or refresh the pull request body. Keep what people wrote outside the
   `sdd-status` markers, but refresh the **Summary** so it describes the pull
   request as it is now (for example, once implementation lands, not "specify
   stage only"). A new body has this layout:

   ```markdown
   Closes #<ISSUE>

   ## Summary
   <1-3 sentences from spec.md>

   <status block>

   ## How to continue from any device
   - Answer open questions: add one PR comment that starts with `@copilot`, such as `@copilot Q1: B, Q2: yes`.
   - Continue after a pause (the status block shows ⏸️ **Paused**): comment `@copilot continue`. Each session takes one phase of tasks, or stops early to stay within its time limit. With automatic continuation on, the status block shows 🔁 instead and the next session starts by itself.
   - Resume interactively: open the agent session from the Agents tab, GitHub Mobile, or the Copilot app, or run `/speckit-agentic-start <ISSUE>` in an IDE or CLI checkout.
   ```

4. Apply the body, depending on where you run:
   - **Copilot cloud agent** (GitHub created your `copilot/*` branch and pull
     request): don't call `gh`. Put the body in the pull request description
     with your normal progress reporting, and use the title
     `[#<ISSUE>] <feature title>`.
   - **Workstation or Codespace** with an authenticated `gh`: push the branch
     (`git push -u origin HEAD`). Run `gh pr view --json number,isDraft`. If
     there is no pull request, create one with
     `gh pr create --draft --title "[#<ISSUE>] <feature title>" --body-file <tmpfile>`.
     Otherwise, update it with `gh pr edit --body-file <tmpfile>`.
   - **No GitHub access**: print the body and ask the human to paste it.

5. **Readiness.** Run
   `python3 .specify/extensions/agentic/scripts/python/gates.py check --feature-dir <FEATURE_DIR> --require merge`.
   - If the check passes, move the pull request out of draft. Use
     `gh pr ready` on a workstation. In a cloud agent session, finish the
     session and tell the human to select **Ready for review** if the pull
     request is still a draft. Moving out of draft triggers Copilot code
     review and the spec-conformance reviewer.
   - If the check fails, keep the pull request in draft and list the failing
     items in the status block.

6. Report the pull request URL and its draft state.
