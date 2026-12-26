---
name: speckit-agentic-start
description: Start or resume Spec-Driven Development for a GitHub issue and drive
  it to the next human gate
compatibility: Requires spec-kit project structure with .specify/ directory
metadata:
  author: PerfectThymeTech/agentic-engineering
  source: extension:agentic
  version: 1.4.0
---

# Agentic Start Skill

# Start or resume agentic SDD for an issue

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty). It
usually names a GitHub issue (`#42`, `42`, or an issue URL) and may add
guidance for the current phase.

## Goal

Take one GitHub issue through this repository's Spec-Driven Development
pipeline, advancing automatically until a **human gate** needs input. Then
stop cleanly so the human can answer from any device and a later session can
resume exactly where this one stopped.

```text
specify → [human] clarify loop → plan → tasks → [human] analyze loop + approval
        → implement → converge loop → PR ready → separate-agent reviews → [human] merge
```

## Rules

- One issue, one feature directory (`specs/<NNN>-<slug>/`, where `NNN` is the
  zero-padded issue number), one branch, one pull request. Never touch another
  feature's directory.
- Settle a clarify or analyze choice yourself only where the shared policy's
  *Agent decisions* allow it. Otherwise never answer your own question. Never
  record `approved` without a person's approval (*Who decided* in
  `REVIEW.md`) or treat silence as consent.
- The gate ledger `specs/<feature>/gates.md` is the source of truth for
  progress. Update it with
  `python3 .specify/extensions/agentic/scripts/python/gates.py`
  (use `python` if `python3` is unavailable).
- Always run the `speckit.git.commit` hooks when a command surfaces them; do not
  ask whether to commit. Use Conventional Commit messages that end with
  `Refs #<issue>`.
- Push after every logical step: each implemented task (ticked `[X]` in
  `tasks.md` in the same commit), each round of integrated answers, each
  remediation. In a Copilot cloud agent session, push with `report_progress`
  (you can't run `git push` there); elsewhere, run `git push`. A session on
  GitHub Actions ends at its time limit (at most 59 minutes, setup
  included), and work it hasn't pushed is lost.
- Respect the session budget. Before each task, and before each round or
  pass of the clarify, analyze, and converge loops, run
  `gates.py budget --feature-dir <FEATURE_DIR>`. When it exits non-zero, the
  command pauses cleanly: it merges the default branch, logs
  `paused ...` in the ledger, pushes, refreshes the status block, and ends
  the session. A hook also checks the budget after every tool call and adds
  a ⏱️ stop notice to the tool's result under the reserve: pause the same way
  as soon as you see it. One implement session takes at most one `tasks.md` phase, and
  at most 10 of its tasks (`gates.py progress` names them).
- Keep the branch mergeable. When you resume an existing branch, and again
  before you end a session that pushed commits, merge the latest default
  branch into it: `git fetch origin <default>` and
  `git merge --no-edit origin/<default>` (if git reports a shallow clone, run
  `git fetch --unshallow origin` first). Never rebase or force-push. Resolve
  conflicts so both sides' changes survive, then re-run the tests. GitHub
  doesn't run pull request checks (CI, SDD gates) while a pull request
  conflicts with its base, so a conflict blocks every gate silently.
- End every session with a clean working tree: commit and push everything,
  ledger updates included, and make sure the pull request's status block
  matches the ledger (step 7).

## Interaction mode

Decide once, at the start, and reuse the answer for every gate in this session:

- **Live**: a human is in this conversation right now and can reply (IDE chat,
  Copilot CLI, the GitHub Copilot app, or a cloud session the human is steering
  live), or you have a tool that asks the user a question and waits for the
  answer. For clarify and analyze show all ready choices together and
  wait for one named reply across groups. Otherwise ask one at a time.
- **Async**: you were started by an issue assignment, an `@copilot` pull
  request comment, an Automation, or a headless run, and you cannot wait for a
  reply. Write the questions to `specs/<feature>/questions.md`, set
  `awaiting=human` in the ledger, update the PR status block, commit and push,
  then end the session with the "How to answer" instructions. If you are not
  sure, use async; never block waiting for a reply that cannot arrive.

## Steps

1. **Identify the issue.** Use, in order: the user input; the issue you were
   assigned (cloud agent); the `Closes #N` / `Fixes #N` line of the current
   pull request; the `issue:` key of an existing ledger. If there is still no
   issue: in live mode ask for it; in async mode stop and explain that every
   feature must start from an issue.

2. **Read the issue.** Fetch the title, body, labels, and comments with the
   GitHub MCP `issue_read` tool or `gh issue view <N> --comments`. The SDD
   feature form has these sections: *Problem / outcome*, *Users*, *Acceptance
   criteria*, *Expected visuals or UX* (optional), *Scope and non-goals*,
   *Constraints*, *Technical direction*, and *Priority*. Treat the issue as the feature description. If an `@copilot`
   comment triggered this session, read that comment and any new pull request
   comments since the last agent commit: they may contain answers to open
   questions.

3. **Resolve the feature.** Run `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json` from the repository root with
   `ISSUE_NUMBER=<N>` in the environment and parse `FEATURE_DIR`.
   - **Not found**: run `/speckit-specify` with
     `Issue #<N>: <title>` followed by the issue body. The `agentic-sdd` preset
     names the directory after the issue. Afterwards, initialize the ledger:
     `gates.py init --feature-dir <FEATURE_DIR> --issue <N>`.
   - **Found**: resume. Read `gates.md` and, if it exists, `questions.md`.
     If the ledger's last History entry starts with `paused`, an earlier
     session stopped cleanly with agent work left: log
     `gates.py log "resumed: <next task, round, or pass>"` and continue
     where it stopped (`gates.py progress` names the next tasks).

   **Use the shared evidence decision.** Before generating artifacts, read
   `gates.py status --feature-dir <FEATURE_DIR> --format json`. Follow
   `evidence.required` and `evidence.omitted` for the recorded scope;
   `missing` lists only items already due. Do not ask for a track, infer
   one from a bug label, generate placeholders or remove existing documents.
   A manual or contract citation without independent binding proof selects
   at least standard; only an approved spec selects lightweight.
   All tracks follow the same gates.

   **Reassess scope on every resume**, before applying answers or advancing
   even a completed ledger. Compare the current issue, linked authority
   (original text, revision and binding status), approved design in PR
   history, current artifacts and full diff including uncommitted work.
   Check proposed follow-ups too. Combine all applicable impacts with
   every approved evidence item, not just the highest track. Record the
   comparison and any escalation reason with `gates.py log`. For a verified
   pre-scope approval use the implementation command's staged `reassessment`
   record; retain at least full evidence without editing unchanged designs.

   Stop stale work. Record changed requirements or impacts in `spec.md`
   including `sdd-scope`. For changed or unverifiable scope (including
   conflicting authority, missing history or deleted scope), use `gates.py set`
   with `clarify=pending plan=pending tasks=pending analyze=pending approval=pending approved_by= implement=pending converge=pending`.
   For a plan change or loss of an approved list-wide constraint start
   at `tasks=pending`; for removed or reworded tasks start at `analyze=pending`.
   Check every transition and the working design. Keep the strongest
   outstanding reset until satisfied. Record the reset with or after
   the relevant edit. Push the reset, restore
   missing evidence and resume from the first affected gate. Recheck prior
   answers for applicability; require fresh human approval before further
   implementation. Unchanged facts, ticks and in-scope additions alone
   neither reset gates nor repeat decisions. Run `gates.py check --require any`
   before advancing; never waive missing due evidence.

4. **Ingest pending answers.** For clarify and analyze, first read
   `.specify/extensions/agentic/templates/questions-template.md`. Reload
   partial answers, versioned decisions and any independent scan even
   after a round was answered or superseded. Have the owning loop verify
   original sources and reconcile before applying replies or reposting.
   Match the reply's presentation ID to the frozen list and surface stale or
   ambiguous replies; never infer an ID from the latest list.
   Never advance on stale evidence, missing coverage or silence. Keep the
   sole implementation approval outside decision reuse.

   If `questions.md` has `status: open` and answers
   are available (live chat, or a pull request comment such as
   `@copilot P42 Q1: B, Q2: yes` with its presentation ID), hand them to the command named by its `gate:`
   value: `/speckit-clarify`, `/speckit-analyze`,
   `/speckit-implement`, or `/speckit-converge`. Each of
   these integrates valid answers, keeps omissions open and continues its
   loop. With no reply, resume clarify or analyze to recheck the list; if
   unchanged and still open, repeat the "How to answer" instructions and
   stop. For other gates repeat those instructions and stop.

5. **Advance through the pipeline.** Repeat until a stop condition applies:

   | Ledger state | Next action | Then set |
   | --- | --- | --- |
   | `clarify != passed` | `/speckit-clarify` (repeat-until-clean loop) | set by clarify |
   | `plan != done` | `/speckit-plan` (see step 6 for its input) | `plan=done` |
   | `tasks != done` | `/speckit-tasks` | `tasks=done` |
   | `analyze != passed` or `approval != approved` | `/speckit-analyze` (interactive loop with approval) | set by analyze |
   | `implement != done` | `/speckit-implement` | `implement=done` |
   | `converge != converged` | `/speckit-converge` (repeat-until-converged loop) | set by converge |
   | all gates passed | `/speckit-agentic-pr` (marks the PR ready) | — |

   After each action, re-read the ledger. If `awaiting` is `human`, stop. If
   the action paused (the ledger's last History entry starts with `paused`),
   stop too: this session's scope or time budget is used up.

6. **Plan input.** Build the `/speckit-plan` arguments from the
   issue's *Technical direction* and *Constraints*, the constitution
   (`.specify/memory/constitution.md`), and the conventions already used in
   the codebase. If none of these establish a technology stack and the choice
   matters, ask one clarify-style question in the current interaction mode
   before planning.

7. **Keep the pull request current.** After each phase, run
   `/speckit-agentic-pr` so the pull request status block shows the
   ledger and any open questions. This is what people see on GitHub Mobile.
   Don't skip it in a cloud agent session: there, it means writing the status
   block into the pull request description with your progress report.

8. **Stop conditions.**
   - Human input needed (open questions or approval): stop after pushing and
     give the "How to answer" instructions.
   - An error you cannot resolve: add a `gates.py log` entry that describes the
     blocker, set `awaiting=human`, push, and explain what is needed.
   - Paused (a command ended its session scope or hit the time budget with
     agent work left): stop after pushing. The next session continues from
     the ledger and the ticked tasks.
   - Pull request ready: stop. Reviews are done by separate agents (Copilot
     code review and the spec-conformance reviewer), and a human merges.

## Completion report

End every session with:

- The feature directory, issue, branch, and pull request.
- The status table from `gates.py status --feature-dir <FEATURE_DIR>`.
- What happened in this session (phases advanced, rounds or passes run).
- **How to continue** (any device): what the human needs to do next. For
  example: answer the questions in one pull request comment that starts with
  `@copilot`; after a pause, comment `@copilot continue` on the pull request;
  continue in a live session with `/speckit-agentic-start <N>`;
  or review and merge the pull request.
