## Agentic SDD: repeat-until-clean clarify loop

In this repository, clarification is a **loop of rounds**. It ends only when a
fresh scan of the updated spec finds nothing left to ask. The core procedure
at the end of this command defines **one round**. Where these rules differ from
the core text, these rules take precedence:

- **Per-round budget.** The core limit of five questions applies to each
  round, not to the whole loop. Each new round starts with a fresh budget.
- **The human answers.** Never answer your own questions and never assume an
  answer to keep going. `yes`, `recommended`, or `suggested` accepts your
  recommendation.
- **Early stop.** If the human says `done`, `stop`, or `proceed` while
  candidate questions remain, don't stop silently. List the remaining items
  and ask whether to defer them. Only low-impact items can be deferred
  (terminology, minor UX copy, observability detail). Items that affect
  scope, security or privacy, the data model, acceptance criteria, or the
  structure of visual output can't be deferred: the gate stays open. Record each deferral in the spec's
  `## Clarifications` section as `- Deferred: <item> (reason: <reason>)`.
- **Visual output.** Add a category to the core coverage scan: *Visual
  structure and intended reading*. It applies when the feature produces
  diagrams, UI, or other visual output, including documentation with
  diagrams. Then the loop must ask at least one question about the
  structure (what the parts are and how they connect), the layout, and what
  a reader should see at a glance. The category stays Partial until a human
  has answered such a question (a session bullet under `## Clarifications`).
  Put the question in the first round, ahead of lower-impact categories.
  When the issue's *Expected visuals or UX* section describes the visuals,
  ask to confirm that reading, with it as the **Recommended** option and
  structural alternatives as the other options; don't treat the description
  as already confirmed. This question can't be deferred.

### Interaction mode

- **Live**: a human is in this conversation and can reply, or you have a tool
  that asks the user and waits. Ask one question at a time, as the core
  procedure describes.
- **Async**: you were started by an issue assignment, an `@copilot` pull
  request comment, an Automation, or a headless run. Post the round's
  questions to `questions.md` and end the session (step 2). If unsure, use
  async.

### Loop

0. **Set up.**
   - Resolve the feature:
     `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --json`
     (PowerShell: `.specify/extensions/agentic/scripts/powershell/resolve-feature.ps1 -Json`).
     Use its `FEATURE_DIR`. In this section, `gates.py <subcommand>` means
     `python3 .specify/extensions/agentic/scripts/python/gates.py <subcommand> --feature-dir <FEATURE_DIR>`
     (use `python` if `python3` is unavailable).
   - Run `gates.py init`, then `gates.py set clarify=in-progress awaiting=agent`.

1. **Ingest pending answers.** If `<FEATURE_DIR>/questions.md` has
   `gate: clarify` and `status: open`, collect answers from the user input or
   the triggering pull request comment (`Q1: B`, `Q2: yes`, `Q3: <short text>`,
   `defer Q4: <reason>`). Integrate each valid answer exactly like core step 6
   (a session bullet under `## Clarifications`, then update the affected
   sections, saving after each answer). Questions without a valid answer stay
   open and are asked first in the next round. When every question is
   answered, set `status: answered` in `questions.md`, run core step 9 to
   re-validate the requirements checklist against the updated spec, then go to
   step 3. Commit and push the integrated answers right away
   (`report_progress` in a Copilot cloud agent session, `git push` elsewhere).

2. **Run one round** (core steps 1-9). First check the time budget:
   `gates.py budget`. When it exits non-zero, pause instead: commit and push
   everything, merge the default branch (`git fetch origin <default>` and
   `git merge --no-edit origin/<default>`), keep
   `clarify=in-progress awaiting=agent`, run
   `gates.py log "paused before clarify round <n>: session time budget"`, push,
   run `__SPECKIT_COMMAND_AGENTIC_PR__`, and end the session. Under **How to
   continue**, say: comment `@copilot continue` on the pull request.
   - **Live**: follow the core procedure as written.
   - **Async**: complete core steps 1-4 to build the prioritized queue (up to
     five questions). If the queue is empty, run core step 9 to re-validate
     the requirements checklist and go directly to step 4 without posting
     questions or setting `awaiting=human`. Otherwise, instead of the
     sequential questioning loop, write
     **all** queued questions to `<FEATURE_DIR>/questions.md` using
     `.specify/extensions/agentic/templates/questions-template.md`. Use
     `gate: clarify`, `round: <clarify_rounds + 1>`, and `status: open`, and
     follow the core question-writing rules (a `**Question:**` line, *Why it
     matters*, `**Recommended:**`, and an options table). Then run
     `gates.py set awaiting=human`, run
     `gates.py log "clarify round <n>: <k> question(s) posted"`, commit and push, and
     run `__SPECKIT_COMMAND_AGENTIC_PR__` so the questions show on the pull
     request. **End the session** with the "How to answer" instructions. Don't
     run the remaining steps.

3. **Record the round.** Run `gates.py set clarify_rounds=<n>` and
   `gates.py log "clarify round <n>: <answered> answered, <deferred> deferred"`.

4. **Re-scan.** Repeat core step 3 (coverage scan) and core step 4 (queue
   generation) on the **updated** spec. Also count `[NEEDS CLARIFICATION`
   markers and ambiguity-related unchecked items in
   `<FEATURE_DIR>/checklists/requirements.md`.
   - If anything remains, start the next round (go to step 2). In live mode,
     announce `Clarify round <n+1>` and continue.
     If the queue is empty but a marker or unchecked ambiguity item remains,
     formulate a question about that item rather than looping on an empty
     queue; it still needs a human answer.
   - If nothing remains (all categories are Clear, or Outstanding items were
     explicitly deferred as low impact), close the gate.

5. **Close the gate.** Run `gates.py set clarify=passed awaiting=agent` and
   `gates.py log "clarify passed after <n> round(s); fresh scan found no remaining questions"`.
   Then give the core Completion Report and state that the clarify gate is
   closed. Suggest `__SPECKIT_COMMAND_PLAN__`, or
   `__SPECKIT_COMMAND_AGENTIC_START__` to continue automatically.

**Re-entry.** If the analyze loop finds requirement gaps and sends work back
here, run the loop again. If the spec then changes materially, also set
`plan=pending tasks=pending analyze=pending approval=pending`, and, if
`implement` is not `pending`, `implement=pending converge=pending`.

---

## Core clarify procedure (one round)

{CORE_TEMPLATE}
