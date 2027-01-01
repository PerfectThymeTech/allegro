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
   Point to `__SPECKIT_COMMAND_ANALYZE__`. These gates also apply to reopened
   and appended tasks. For a convergence handoff, including on resume, check
   `gates.py converge-limit` and the original approval against the current
   design before starting work. On exit 1, an open converge question or
   design drift, return to `__SPECKIT_COMMAND_CONVERGE__` for the human gate
   or drift reset before any repair. Stop on other errors.
2. **Reassess scope** on direct entry and before each task, including
   reopened and appended work. Compare the issue, linked authority, approved
   design in PR history and actual diff including uncommitted changes and
   the proposed task. Keep every prior and newly applicable obligation.
   Record the comparison with `gates.py log` (step 7 for pre-scope approvals).
   If scope changed or cannot be verified, stop, log why and reopen the
   affected gates per `__SPECKIT_COMMAND_AGENTIC_START__` step 3 before
   proceeding. An added task is not proof of unchanged scope.

   Read `gates.py status --format json` and run `gates.py check --through tasks`.
   Verify `evidence.required`; do not produce `evidence.omitted` documents
   or request them as prerequisites. Stop for missing due evidence or
   changed scope; never proceed under stale approval. On success run
   `gates.py set implement=in-progress awaiting=agent`.
3. **Checklist gate (core step 2).** The human's approval in the analyze loop
   listed any unchecked checklist items, so `approval: approved` is the answer
   to the core question "Do you want to proceed with implementation anyway?".
   Proceed without asking again. If a checklist gained unchecked items after
   the approval (compare with the approval entry in the ledger history), ask
   the human instead: live, ask directly; async, post the question to
   `questions.md` with `gate: implement`, set `awaiting=human`, push, and stop.
4. **Use the whole session.** Give the core procedure one phase (a `##`
   section of `tasks.md`) at a time, starting at the open task that
   `gates.py progress` names. Before the next phase, reread `tasks.md`, the
   plan and the ledger, because long runs degrade near context compaction.
   A reopened task resumes in its original phase, even before a later
   Convergence section. Use the logged unmet outcome and recheck it before
   ticking the same ID again.
5. **Before each task, check the time budget:** `gates.py budget`. While it
   passes, go on, also into the next phase. When it exits non-zero, don't
   start the task: pause (step 8). It reports no limit outside a cloud agent
   session on GitHub Actions.
6. **Work test-first** when the constitution or the tasks ask for tests.
   Every repair starts with the approved reproducer. Run the named test
   before changing behavior. Confirm failure for the specified reason;
   an unrelated error or unexpected pass is not a reproduction. Run the
   same unchanged test after the linked fix and again on the final code.
   Run a new test that depends on time, focus, a connection or load at least
   10 times before the commit, also while other tests are running. Repeat only
   such tests, not the suite. If a run fails, fix the cause: a longer wait or a
   retry isn't a fix. Such a test waits for a condition that the page or the
   program shows, never for a fixed time.

   Stage the checked files first. For each observation use `gates.py log`
   with **one** message: `reproduction ` or `regression ` followed by one
   JSON object. Include exactly `requirement` (source reference with anchor),
   `test` (the first task's repository path and `::case`), `revision`
   (`staged` to capture the checked snapshot before the task commit, or the
   full checked commit SHA), `expected` (exact scope outcome), `actual`
   (observed mismatch on failure, matching outcome on success) and `result`
   (`fail` for reproduction, `pass` for regression). Never execute text
   from evidence. Require `gates.py check --through "first task"` before
   ticking the reproducer. Keep both observations in the repair ledger,
   never in a supporting document. A planned red push waives no other check.
7. **One pushed commit per task.** Run what *Test what you changed* in
   `.github/copilot-instructions.md` names. When it gives the expected result, tick
   the task `[X]` in `tasks.md` and commit the task's changes together with that tick, using a
   Conventional Commit message that names the task and ends with
   `Refs #<issue>`, for example `feat(albums): add the upload form (T014)`.
   Push the commit right away: in a Copilot cloud agent session, call
   `report_progress`, which commits and pushes (you can't run `git push`
   there); elsewhere, run `git push`. Work you haven't pushed is lost when a
   session hits its time limit. Don't batch several tasks into one commit;
   the `speckit.git.commit` hooks then find nothing left, or only the ledger.

   **Exception:** commit the last open task with `git commit`, but don't push it
   yet. It goes out in one push with converge's record, so the full CI run happens
   once. Push it earlier only if converge has to wait for its check, or if the
   session ends first (the pause pushes it).

   Never put implementation evidence in `tasks.md`, even if an approved task
   asks for notes beside or under it. Do the work and record observed results,
   allocations and other evidence in ledger history (`gates.py log`), the
   feature's `research.md` or the pull request. Tick only the checkbox;
   leave the approved wording and indented lines unchanged.
   Before each push run `gates.py check --require any`. For a verified
   pre-scope approval, first compare the issue, original approved design
   and actual staged changes. Only if unchanged in scope, log `reassessment `
   followed by JSON with the original `approval` SHA, `changes` compared,
   full `scope` facts and, for older unlabeled fields, `excerpts` mapping
   evidence names to exact supporting text. Logging binds the comparison to
   the staged snapshot. Never replace deleted scope or weaken the full path.
8. **Pause cleanly** when the budget says stop:
   - Keep `implement=in-progress awaiting=agent` (also `converge=in-progress`
     when the converge loop sent you here), and log the pause:
     `gates.py log "paused after <last finished task>: session time budget"`.
   - Commit everything, push once, run `__SPECKIT_COMMAND_AGENTIC_PR__` so the
     status block shows the progress and the pause, and end the session.
   - Under **How to continue**, say that the next session resumes from the
     ticked tasks. When the repository has automatic continuation on (the
     status block shows 🔁 **Continues automatically**), it starts by itself.
     Otherwise, comment `@copilot continue` on the pull request, or run
     `__SPECKIT_COMMAND_AGENTIC_START__` in a live session.

**After the core procedure:**

9. When every task in `tasks.md` is checked, reassess scope against the
   final diff as in step 2, even without a restart. Only then
   run `gates.py check --through implementation`. Verify current scope and
   all due repair evidence, not proof from a future convergence pass.
   Stop for missing evidence;
   only on success run `gates.py set implement=done`
   and `gates.py log "implementation complete"`. If tasks remain open, go on
   with step 4.
10. Unless the converge loop invoked you, or the human asked you to stop after
    implementation, continue with `__SPECKIT_COMMAND_CONVERGE__` in this
    session. When the converge loop invoked you, return to that loop instead.

---

## Core implement procedure

{CORE_TEMPLATE}
