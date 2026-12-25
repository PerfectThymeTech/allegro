---
name: speckit-agentic-status
description: Show the active feature or idea assessment, its gate ledger, open questions,
  and the next step
compatibility: Requires spec-kit project structure with .specify/ directory
metadata:
  author: PerfectThymeTech/agentic-engineering
  source: extension:agentic
  version: 1.4.0
---

# Agentic Status Skill

# SDD status

## User Input

```text
$ARGUMENTS
```

If the user input names an issue (`#42`, `42`, or an issue URL), set
`ISSUE_NUMBER=<N>` before running the script.

This command is **read-only**. Apart from the `.specify/feature.json` pointer
that the script refreshes, do not modify files, commit, or push.

## Steps

0. **Idea assessments.** If `ISSUE_NUMBER` is set and exactly one
   `.specify/assessments/<NNN>-*/` directory exists for it (`NNN` zero-padded
   to three digits), or no issue was named and the current branch changes
   exactly one assessment directory (`git diff --name-only <default-branch>...HEAD`),
   report that assessment instead of a feature: use it as `FEATURE_DIR` in
   steps 2–4 and skip step 1. Its pull request is titled
   `[#<N>] Assess: ...` and its body references `Refs #<N>`. Recommend the
   next step by its phase: `running` →
   `/speckit-agentic-assess <issue>`; `clarify` or `approval` →
   answer the open questions or accept the verdict (`accept`,
   `override: <go|kill> <reason>`, or `park`); `review` → mark the pull
   request ready, then review and merge. Then go to step 6, naming
   `/speckit-agentic-assess <issue>` as the way to continue.
1. Run `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json` from the repository root and parse `FEATURE_DIR`,
   `FEATURE_ID`, `ISSUE`, and `BRANCH`.
   - If no feature is found, list the feature directories under `specs/` and
     the assessment directories under `.specify/assessments/` with their
     phases (`gates.py phase --feature-dir <dir>`), then explain how to
     start one: `/speckit-agentic-start <issue-number>` for a
     feature, or `/speckit-agentic-assess <issue-number>` for an
     idea. Stop.
2. Print the ledger summary:
   `python3 .specify/extensions/agentic/scripts/python/gates.py status --feature-dir <FEATURE_DIR>`
   (use `python` if `python3` is unavailable).
3. For open feature clarify or analyze lists, report the saved view only:
   **Ready** IDs with recommendations and links, **Blocked** choices with
   prerequisite IDs, then **Settled** context with sources. Link the full
   record. Show the presentation ID and invite one reply naming it and any
   ready items across groups. Show a
   sole implementation approval separately, never as a grouped answer.
   Do not apply answers, verify on behalf of the loop or change a gate.
   For other open questions in `<FEATURE_DIR>/questions.md`, list each
   in one line (`Q<n>: <question>`, with the recommended option) and repeat the
   "How to answer" instructions from that file.
4. If a pull request exists for the branch (GitHub MCP `list_pull_requests`
   or `gh pr view --json url,isDraft,reviewDecision,statusCheckRollup`), show
   its URL, draft state, review state, and failing checks.
5. Recommend exactly one next step, based on the phase:

   | Phase | Next step |
   | --- | --- |
   | `specify` | `/speckit-agentic-start <issue>` |
   | `clarify` | Answer the open questions, or run `/speckit-clarify` |
   | `plan` | `/speckit-agentic-start` (runs plan and tasks) |
   | `analyze` | Answer the ready analyze questions, or run `/speckit-analyze` |
   | `approval` | Respond to the sole approval prompt for the current design or request changes |
   | `implement` | `/speckit-agentic-start` (runs implement and converge) |
   | `review` | Review the pull request, address reviewer comments, and merge |

6. Finish with the device-independent ways to continue: reply on the pull
   request with `@copilot ...` (GitHub web or Mobile); open the agent session
   from the Agents tab, the Copilot app, or `copilot --resume`; or run
   `/speckit-agentic-start <issue>` in any IDE or CLI checkout.
