## Agentic SDD: interactive, repeat-until-clean analyze loop

The core analyze command produces a read-only report. In this repository,
analyze runs as an **interactive remediation loop**: every finding becomes a
question for the human, the chosen remediation is applied where the problem
originates, and analysis runs again until a pass finds nothing. Where these
rules differ from the core procedure at the end of this command, these rules
take precedence:

- **Each pass is read-only.** The analysis itself (the core procedure) never
  edits files. Edits happen only between passes, and only to apply a
  remediation the human chose. That answer is the explicit approval the core
  procedure requires.
- **Every severity is in scope.** CRITICAL and HIGH findings must be fixed.
  MEDIUM and LOW findings are fixed, or the human accepts them as a known risk
  with a reason. Constitution conflicts are always CRITICAL and can't be
  accepted here; changing the constitution needs its own pull request.
- **Core steps 7 and 8 are replaced.** Instead of offering a remediation plan,
  run the question loop below.
- **Preconditions.** The ledger must show `clarify=passed`, `plan=done`, and
  `tasks=done`. Otherwise, stop and name the missing command.

### Interaction mode

- **Live**: a human is in this conversation and can reply, or you have a tool
  that asks the user and waits. Ask one question at a time.
- **Async**: you were started by an issue assignment, an `@copilot` pull
  request comment, an Automation, or a headless run. Post the questions to
  `questions.md` and end the session. If unsure, use async.

### Loop

0. **Set up.** Resolve the feature:
   `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json`
   (PowerShell: `.specify/extensions/agentic/scripts/powershell/resolve-feature.ps1 -Json`).
   In this section, `gates.py <subcommand>` means
   `python3 .specify/extensions/agentic/scripts/python/gates.py <subcommand> --feature-dir <FEATURE_DIR>`
   (use `python` if `python3` is unavailable). Check the preconditions. If the
   ledger shows `analyze=passed` and `approval=pending`, the loop is only
   waiting for approval: ingest the answer (step 1) and continue at step 6.
   Otherwise, run `gates.py set analyze=in-progress awaiting=agent`.

1. **Ingest pending answers.** If `<FEATURE_DIR>/questions.md` has
   `gate: analyze` and `status: open`, collect answers from the user input or
   the triggering pull request comment (`Q1: A`, `Q2: yes`,
   `accept Q3: <reason>`, `approve`, or a short custom resolution). Apply them
   (step 4). Unanswered questions are asked again after the next pass. When
   every question is answered, set `status: answered`.

2. **Run a pass.** First check the time budget: `gates.py budget`. When it
   exits non-zero, pause instead: commit and push everything, merge the
   default branch (`git fetch origin <default>` and
   `git merge --no-edit origin/<default>`), keep
   `analyze=in-progress awaiting=agent`, run
   `gates.py log "paused before analyze pass <n>: session time budget"`, push,
   run `__SPECKIT_COMMAND_AGENTIC_PR__`, and end the session. Under **How to
   continue**, say: comment `@copilot continue` on the pull request.
   Otherwise run the core procedure (steps 1-6) and produce its report.
   Increment `analyze_passes` with `gates.py set analyze_passes=<n>`. Ignore
   findings already listed under `## Accepted risks` in `gates.md`; match them
   by category, location, and summary, because IDs can shift between passes.

3. **Ask about each remaining finding.** If no findings remain, go to step 6.
   Otherwise, ask one question per finding, ordered CRITICAL to LOW. Merge
   near-identical findings into one question:

   ```markdown
   **Question:** How should we resolve <the finding in plain words>? (<ID>, <SEVERITY>)

   Why it matters: <impact on implementation or acceptance>.

   **Recommended:** Option A: <reasoning>

   | Option | Description |
   | --- | --- |
   | A | <concrete remediation: artifact, section, and change> |
   | B | <alternative remediation> |
   | C | Accept as a known risk (MEDIUM and LOW only) |
   | Short | Your own resolution (10 words or fewer) |
   ```

   - **Live**: ask one at a time. Apply each answer (step 4) before the next
     question.
   - **Async**: write up to ten questions to `<FEATURE_DIR>/questions.md` using
     `.specify/extensions/agentic/templates/questions-template.md`, with
     `gate: analyze`, `round: <pass>`, and `status: open`. Then run
     `gates.py set awaiting=human` and
     `gates.py log "analyze pass <n>: <k> finding(s) posted as questions"`,
     commit and push, run `__SPECKIT_COMMAND_AGENTIC_PR__`, and **end the
     session** with the "How to answer" instructions.

4. **Apply answers where the problem originates.**
   - Requirement gaps or ambiguity: update `spec.md`. Record the decision under
     `## Clarifications` → `### Session YYYY-MM-DD` as
     `- Q: <question> → A: <answer>`, then update the requirement.
   - Design problems: update `plan.md`, `data-model.md`, or `contracts/`.
   - Coverage or ordering problems: update `tasks.md`. Keep existing task IDs
     stable and give new tasks the next free ID.
   - Accepted risk: add `- <ID> (<SEVERITY>) <summary> — accepted by @<user> on <date>: <reason>`
     under `## Accepted risks` in `gates.md`, and increment `accepted_risks`.
   - Never edit `.specify/memory/constitution.md` in this command.
   - If `spec.md` changed materially, refresh the downstream artifacts
     (`__SPECKIT_COMMAND_PLAN__` or `__SPECKIT_COMMAND_TASKS__`) before the next
     pass.
   - Commit with a message such as
     `docs(spec): resolve analyze findings from pass <n>`, followed by
     `Refs #<issue>`, and push it right away (`report_progress` in a Copilot
     cloud agent session, `git push` elsewhere).

5. **Next pass.** Go to step 2. If a finding reappears after its remediation,
   say so in the question (`reappeared after remediation`) and recommend a
   different fix.

6. **Approval.** When a pass reports no unresolved findings, count the
   unchecked items in every file under `<FEATURE_DIR>/checklists/`. Then ask:

   ```markdown
   **Question:** Do you approve the spec, plan, and tasks for implementation?

   Why it matters: implementation starts automatically once you approve.
   <If any checklist has unchecked items: "Checklists with unchecked items:
   <file>: <n> unchecked (<item summaries>). Approving also confirms that
   implementation may proceed with these items unchecked.">

   | Option | Description |
   | --- | --- |
   | A | Approve: start implementation |
   | B | Request changes (describe them) |
   ```

   In async mode, this is the only question in `questions.md`.

   Before asking, record the clean pass:
   `gates.py set analyze=passed` and
   `gates.py log "analyze passed after <n> pass(es); waiting for approval"`.
   The phase is now `approval`. On approval, run
   `gates.py set approval=approved approved_by=<login> awaiting=agent` (the
   login without `@`) and `gates.py log "approved for implementation by @<login>"`.
   Use the login of the person who answered. Treat requested changes as
   remediation answers: set `analyze=in-progress` and go back to step 4.

7. **Report.** Show the final pass's report, the number of passes, the risks
   that were accepted, and the next step: `__SPECKIT_COMMAND_IMPLEMENT__`, or
   `__SPECKIT_COMMAND_AGENTIC_START__` to continue automatically.

---

## Core analyze procedure (one read-only pass)

{CORE_TEMPLATE}
