## Agentic SDD: implementation gate

In this section, `gates.py <subcommand>` means
`python3 .specify/extensions/agentic/scripts/python/gates.py <subcommand> --feature-dir <FEATURE_DIR>`
(use `python` if `python3` is unavailable). Resolve `FEATURE_DIR` with
`.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json`
(PowerShell: `.specify/extensions/agentic/scripts/powershell/resolve-feature.ps1 -Json`).

**Before the core procedure:**

0. **Ingest pending answers.** If `<FEATURE_DIR>/questions.md` has
   `gate: implement` and `status: open`, read the human's answer from the user
   input or the triggering pull request comment (`proceed`, `stop`, or
   specific direction). Apply it, set `status: answered` in `questions.md`,
   and log it with `gates.py log`. If the answer is `stop` or there is no
   answer yet, stop.
1. The ledger must show `analyze=passed` and `approval=approved`. Otherwise,
   **stop**: implementation needs a clean analyze loop and human approval.
   Point to `__SPECKIT_COMMAND_ANALYZE__`. The only exception is a converge
   loop that sends you here to implement appended Convergence tasks; that
   exception requires approval too.
2. Run `gates.py set implement=in-progress awaiting=agent`.
3. **Checklist gate (core step 2).** The human's approval in the analyze loop
   listed any unchecked checklist items, so `approval: approved` is the answer
   to the core question "Do you want to proceed with implementation anyway?".
   Proceed without asking again. If a checklist gained unchecked items after
   the approval (compare with the approval entry in the ledger history), ask
   the human instead: live, ask directly; async, post the question to
   `questions.md` with `gate: implement`, set `awaiting=human`, push, and stop.
4. **Bounded session.** One session implements at most one `tasks.md` phase,
   and at most 10 of its tasks, because long runs degrade near context
   compaction and an Actions session ends at its time limit. Run
   `gates.py progress`: its *session scope* lists the open tasks to do now,
   the next open tasks of the phase (the `##` section) that holds the next
   open task. Tasks that the converge loop appends form their own section, so
   they get their own session scope. Log it with
   `gates.py log "implement session: <first>–<last> (<phase>)"`, and give the
   core procedure only these tasks. Leave the rest for the next session, even
   when time remains.
5. **Before each task, check the time budget:** `gates.py budget`. When it
   exits non-zero, don't start the task: pause (step 8). It reports no limit
   outside a cloud agent session on GitHub Actions; the session scope still
   applies.
6. **Work test-first** when the constitution or the tasks ask for tests.
7. **One pushed commit per task.** When a task is finished, tick it `[X]` in
   `tasks.md` and commit the task's changes together with that tick, using a
   Conventional Commit message that names the task and ends with
   `Refs #<issue>`, for example `feat(albums): add the upload form (T014)`.
   Push the commit right away: in a Copilot cloud agent session, call
   `report_progress`, which commits and pushes (you can't run `git push`
   there); elsewhere, run `git push`. Work you haven't pushed is lost when a
   session hits its time limit. Don't batch several tasks into one commit;
   the `speckit.git.commit` hooks then find nothing left, or only the ledger.

   Never put implementation evidence in `tasks.md`, even if an approved task
   asks for notes beside or under it. Do the work and record observed results,
   allocations and other evidence in ledger history (`gates.py log`), the
   feature's `research.md` or the pull request. Tick only the checkbox;
   leave the approved wording and indented lines unchanged.
8. **Pause cleanly** when the session scope is done and open tasks remain, or
   when the budget says stop:
   - Make sure every finished task is committed and pushed.
   - Merge the default branch: `git fetch origin <default>` and
     `git merge --no-edit origin/<default>`. When the merge changed anything,
     run the tests again.
   - Keep `implement=in-progress awaiting=agent` (also `converge=in-progress`
     when the converge loop sent you here), and log the pause:
     `gates.py log "paused after <last finished task>: <reason>"`, where the
     reason is `<phase> done`, `task range <first>–<last> done`, or
     `session time budget`.
   - Commit and push the ledger, run `__SPECKIT_COMMAND_AGENTIC_PR__` so the
     status block shows the progress and the pause, and end the session.
   - Under **How to continue**, say that the next session resumes from the
     ticked tasks. When the repository has automatic continuation on (the
     status block shows 🔁 **Continues automatically**), it starts by itself.
     Otherwise, comment `@copilot continue` on the pull request, or run
     `__SPECKIT_COMMAND_AGENTIC_START__` in a live session.

**After the core procedure:**

9. When every task in `tasks.md` is checked, run `gates.py set implement=done`
   and `gates.py log "implementation complete"`. If tasks remain open, pause
   (step 8).
10. Unless the converge loop invoked you, or the human asked you to stop after
    implementation, continue with `__SPECKIT_COMMAND_CONVERGE__`. When the
    converge loop invoked you, return to that loop instead.

---

## Core implement procedure

{CORE_TEMPLATE}
