## Agentic SDD: repeat-until-clean clarify loop

In this repository, clarification is a **loop of rounds**. It ends only when a
fresh scan of the updated spec finds nothing left to ask. The core procedure
at the end of this command defines **one round**. Where these rules differ from
the core text, these rules take precedence:

- **Shared policy.** Read `.specify/extensions/agentic/templates/questions-template.md`
  before every round or resumption. Follow its source verification, record
  and reconciliation protocol. Groups of five are for display only. Override
  the core queue, sequential questioning, validation and total question
  limits; never hide the rest of the queue or defer because of a quota.
- **Scope coverage.** On every scan read `gates.py status --format json`.
  Verify the cited statement, authority and impact facts. Compare
  `evidence.required` with the issue, observed failure and expected outcome.
  Never ask solely about `evidence.omitted` or for a track choice. Keep
  scope questions, including conflicting intent or unknown impacts, open for
  the human. Update `sdd-scope` with verified answers before rescanning.
- **The human answers the first round.** Ask everything in it. After that,
  settle what the shared policy's *Agent decisions* allow and ask only about
  the rest. Never treat silence as an answer. `yes`, `recommended`, or
  `suggested` accepts your recommendation.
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
  as already confirmed. This question can't be deferred. For interaction
  evidence also put `Visual decision: <answer and decision ID>` on its own
  line in the spec, tracing the actual human answer and reading order.
  Ask whether a diagram is required and record the human's answer as one
  `Diagram decision: required` or `Diagram decision: not required` line.
  Never write that line without the human answer; a missing, duplicate or
  unknown decision keeps the diagram and its index entry required.

### Interaction mode

- **Live**: a human is in this conversation and can reply, or you have a tool
  that asks the user and waits. Show the same complete list as async.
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
   - On **every** entry path (direct, resumed or sent back by analysis),
     before pushing a changed spec, log why and run
     `gates.py set plan=pending tasks=pending analyze=pending approval=pending approved_by=`.
     If implementation started, also set `implement=pending converge=pending`.
     Supersede obsolete analyze prompts. Keep clarification in progress
     until the updated spec passes a fresh scan.

1. **Ingest pending answers.** If `<FEATURE_DIR>/questions.md` has
   `gate: clarify` and `status: open`, collect answers from the user input or
   the triggering pull request comment (`P42 Q1: B`, `Q2: yes`, `Q3: <short text>`,
   `defer Q4: <reason>`). Verify sources, reload the presented list and run
   `decisions.py` before applying any reply. Require the displayed presentation
   ID, surface `reply_issues`, and never guess a missing or stale ID. Preserve partial answers and
   links per the shared policy. Integrate each valid answer like core step 6
   (a session bullet under `## Clarifications`, then update the affected
   sections, saving after each answer). Cite Q ID, coverage and provenance.
   Keep unresolved items open; only mark `status: answered` when all are
   resolved. After integrating any answers, re-validate the requirements
   checklist (core step 9), commit and push right away (`report_progress` in
   a Copilot cloud agent session, `git push` elsewhere), then go to step 3.
   Otherwise continue at step 2.

2. **Run one round** (core steps 1-9). First check the time budget:
   `gates.py budget`. When it exits non-zero, pause instead: commit and push
   everything, merge the default branch (`git fetch origin <default>` and
   `git merge --no-edit origin/<default>`), keep
   `clarify=in-progress awaiting=agent`, run
   `gates.py log "paused before clarify round <n>: session time budget"`, push,
   run `__SPECKIT_COMMAND_AGENTIC_PR__`, and end the session. Under **How to
   continue**, say: comment `@copilot continue` on the pull request.
   Complete core steps 1–4 for **all** candidates. Verify original sources
   and run `decisions.py` after the full scan. Integrate applicable settled
   decisions with citations, not new answers, and apply the allowed agent
   decisions; if the spec changes, save, push and rescan (step 4) before
   asking. If nothing remains, run core step 9 and go to step 4. Otherwise write the complete decision list
   to `<FEATURE_DIR>/questions.md` with `gate: clarify`,
   `round: <n>` and `status: open`. For new or changed prompts choose n
   above both `clarify_rounds` and the highest published clarify round,
   including open or superseded rounds. An unchanged presentation keeps
   its number; use that number when recording its answers. Retain core question
   quality, recommendations and alternatives. For a dependency error ask
   for the missing prerequisite or correction first.
   - **Live**: present the list and wait for one reply across any ready
     groups. Return to step 1.
   - **Async**: run
     `gates.py set awaiting=human`, run
     `gates.py log "clarify round <n>: <k> question(s) posted"`, commit and push, and
     run `__SPECKIT_COMMAND_AGENTIC_PR__` so the questions show on the pull
     request. **End the session** with the "How to answer" instructions. Don't
     run the remaining steps.

3. **Record the round.** Run `gates.py set clarify_rounds=<n>` and
   `gates.py log "clarify round <n>: <answered> answered, <deferred> deferred"`.

4. **Re-scan.** Repeat core step 3 (coverage scan) and core step 4 (queue
   generation) on the **updated** spec. Verify sources and run `decisions.py`
   again on the full scan. Also count `[NEEDS CLARIFICATION`
   markers and ambiguity-related unchecked items in
   `<FEATURE_DIR>/checklists/requirements.md`.
   - If anything remains, start the next round (go to step 2). In live mode,
     announce `Clarify round <n+1>` and continue.
     If the queue is empty but a marker or unchecked ambiguity item remains,
     formulate a question about that item rather than looping on an empty
     queue.
   - If nothing remains (all categories are Clear, or Outstanding items were
     explicitly deferred as low impact), close the gate.

5. **Close the gate.** Run `gates.py check --through clarify`. On failure,
   correct structural errors or reopen the material questions and rescan.
   Only on success run `gates.py set clarify=passed awaiting=agent` and
   `gates.py log "clarify passed after <n> round(s); fresh scan found no remaining questions"`.
   Then give the core Completion Report and state that the clarify gate is
   closed. Suggest `__SPECKIT_COMMAND_PLAN__`, or
   `__SPECKIT_COMMAND_AGENTIC_START__` to continue automatically.

---

## Core clarify procedure (one round)

{CORE_TEMPLATE}
