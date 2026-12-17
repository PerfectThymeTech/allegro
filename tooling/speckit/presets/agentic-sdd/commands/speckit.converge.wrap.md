## Agentic SDD: repeat-until-converged loop

Convergence is a **loop**: converge, implement the appended tasks, then
converge again until the result is `Converged`. The core procedure at the end
of this command defines **one pass**.

In this section, `gates.py <subcommand>` means
`python3 .specify/extensions/agentic/scripts/python/gates.py <subcommand> --feature-dir <FEATURE_DIR>`
(use `python` if `python3` is unavailable). Resolve `FEATURE_DIR` with
`.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json`
(PowerShell: `.specify/extensions/agentic/scripts/powershell/resolve-feature.ps1 -Json`).

**For every task you append**, including failed checks and in-scope human
guidance, keep the check and expected outcome in the task. If it requires
recording observed results, allocations or other evidence, name a destination:
ledger history (`gates.py log`), the feature's `research.md` or the pull request.
Never direct evidence anywhere in `tasks.md`, including beside or under a task.
Adding a note to an approved task reopens approval.

0. **Ingest pending answers.** If `<FEATURE_DIR>/questions.md` has
   `gate: converge` and `status: open`, read the human's direction from the
   user input or the triggering pull request comment. For example: `Q1: A`
   (run another set of passes), guidance on the remaining gaps (add it as
   Convergence tasks), or a scope change. If there is no explicit decision
   answering this question, stop. A routine `@copilot continue` is not an
   answer. When integrating the decision, set `status: answered` and log it.
   - **A scope change reopens the design.** Record it in `spec.md`, then run
     `gates.py set clarify=pending plan=pending tasks=pending analyze=pending approval=pending approved_by= implement=pending converge=pending converge_gap_passes=0 awaiting=agent`
     and `gates.py log "converge answer changed scope; design gates reopened"`.
     Commit and push, then continue with `__SPECKIT_COMMAND_AGENTIC_START__`.
     Never keep converging under the previous approval, even if clarify
     later finds nothing more to change.
   - **Another set of passes without a scope change.** Only after the human
     explicitly directs this, run `gates.py set converge_gap_passes=0 awaiting=agent`.
     Set `implement=in-progress` if Convergence tasks are open so they are
     implemented first. Commit and push the answer, reset, and any new tasks
     before starting more work.
1. **Precondition.** The ledger must show `approval=approved` and
   `implement=done`. Otherwise, stop and point to
   `__SPECKIT_COMMAND_IMPLEMENT__`. Run
   `gates.py set converge=in-progress awaiting=agent`.
2. **Pass.** Run `gates.py converge-limit` first. On exit 1 (five or more
   nonconverging passes), go to step 5, not the pause. On any other error,
   stop and report it. On exit 0, check the time budget:
   `gates.py budget`. When it exits non-zero, pause (step 6) before the pass;
   a skipped pass counts toward neither counter. Run the core procedure once.
   Read `gates.py get converge_passes` and use the next total as `<n>` in
   step 3 or 4.
3. **Converged.** Run the project's tests and linters, as defined by the
   constitution and `plan.md`. If they pass, run
   `gates.py set converge=converged implement=done awaiting=agent converge_passes=<n>` and
   `gates.py log "converged after <n> pass(es); tests green"`. Commit the
   final ledger and other convergence changes before the post-execution
   hooks, which refresh the pull request and mark it ready. If tests fail,
   treat each failure like an appended task (step 4).
4. **Tasks appended.** Read `gates.py get converge_gap_passes` (defaults to
   zero on older ledgers) and use the next count as `<g>`. Run
   `gates.py set converge=in-progress implement=in-progress converge_passes=<n> converge_gap_passes=<g>`
   and check `gates.py converge-limit` again as in step 2. On exit 1, go
   directly to step 5 before starting implementation or pausing. On exit 0,
   commit and push the appended tasks with the updated ledger. If this
   session already implemented tasks (a phase, or an earlier Convergence
   section), pause (step 6) so the new tasks start in a fresh session.
   Otherwise run `__SPECKIT_COMMAND_IMPLEMENT__` for the new tasks under the
   Convergence section; its session scope and budget apply. The implement gate
   accepts this because approval already exists. Then run the next pass (step 2).
5. **Safety valve.** After five nonconverging passes **across sessions**
   without a new human decision, stop. Write `<FEATURE_DIR>/questions.md`
   using the questions template, with `gate: converge`, `round:` set to the
   lifetime pass total, and `status: open`. Ask how to proceed (`Q1: A` for
   another set of passes, or give direction on the remaining gaps). Run
   `gates.py set awaiting=human` and log the remaining gaps. Commit and push
   the question, ledger, and any appended tasks together
   (`report_progress` in a Copilot cloud session, `git push` elsewhere), then
   refresh the pull request with `__SPECKIT_COMMAND_AGENTIC_PR__`. In live
   mode, ask the question and return to step 0 when the human answers. In
   async mode, end the session with **How to answer**. Never declare the
   remaining gaps acceptable on your own.
6. **Pause cleanly** (the budget said stop, or appended tasks wait for a fresh
   session): keep both pass counters unchanged. Commit and push everything,
   merge the default branch (`git fetch origin <default>` and
   `git merge --no-edit origin/<default>`;
   run the tests again when the merge changed anything), keep
   `converge=in-progress awaiting=agent`, and run
   `gates.py log "paused in converge after pass <n>: <reason>"`. Push again, run
   `__SPECKIT_COMMAND_AGENTIC_PR__`, and end the session. Under **How to
   continue**, say: comment `@copilot continue` on the pull request, or run
   `__SPECKIT_COMMAND_AGENTIC_START__` in a live session.

---

## Core converge procedure (one pass)

{CORE_TEMPLATE}
