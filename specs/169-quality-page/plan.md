# Implementation Plan: Console v2 · Quality: run everything and see if it passes

**Branch**: `copilot/console-v2-quality-page` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md)

## Summary

A Quality run is a run of the existing engine with cases and callers together, and one small mark. It
tests the live version or a frozen copy of the editor's own draft. The copy comes from Test Lab (#347),
lives as long as the run and 24 hours at most. The runtime learns one thing: a permit may name a run and a
copy together. `services/run_summary.py` decides what passed, as for the Simulated callers page. What
both pages show moves out of the callers page into shared parts first.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because an unpublished draft is used by up to 200 conversations and kept for up to 24 hours instead of 15 minutes, and only its owner may read the results. It adds no role, grant, setting, container, model deployment, dependency or Terraform. It is reversible: nothing runs until #273 switches the evaluation setting on.

Checks: the targeted tests in [quickstart.md](quickstart.md) for a run with both kinds, a changed draft, another person's draft and its result, a copy outside its run or after its end, a second run, the limit of 200, a new live version, roles and logs, then `ci.py check`, one keyboard journey in both themes and the required CI jobs.

Impact: on merge nothing changes for anyone, because no environment has the evaluation setting. Once switched on, a Quality run keeps other runs with callers from starting until it ends, and tries find no free place more often.

Rollout: deploy the runtime first, then the management app. An older runtime refuses a permit with a run and a copy, so those conversations would be errors, never conversations with the live version. #273 switches the setting on after the reviews below.

Success and failure checks: tests prove that without the setting the page says that it isn't set up and nothing starts, that stored runs and permits of today keep their exact form, that a copy is gone after the run ends in every way it can end, that nobody but the owner reads or cancels a run on a draft, and that an unreadable copy never leads to a passed conversation or to the live version.

Recovery: remove the setting and restore the reviewed fingerprint from before, then deploy the older app. It can't read Quality runs: its engine skips and logs them, but its list of runs fails. So the setting stays off until this version is back. Copies left behind expire by themselves within 24 hours. Nothing stored has to be changed.

## Technical Context

Python 3.15, Pydantic, Reflex, httpx and the async Azure Cosmos SDK, all in use already. Tests use
pytest, in-memory containers, stand-ins for the models and the runtime, and Playwright. The app runs as
one instance, as the engine already assumes. The runtime (`code/backend`) changes one rule of the permit;
everything else is in `code/management`.

This plan is written against the branch of #457. `main` is merged with it before the first code change. If
its review changes a part named here, the merged code is used and the difference goes into the ledger.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps, containers and model deployments. No Terraform and no new service.
- **II**: the server checks role and owner at each start, cancel and read, in one place. Logs, metrics and
  audit records hold no content.
- **III**: the documents and the diagram change with the code.
- **VI**: 200 conversations in one run, three at once, one such run at a time, 24 hours for a copy.
- **VII**: the log lines of the engine stay: numbers, codes and counts only.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they are
  marked so. Implementation waits for approval.
- **XVI**: shared code moves instead of being copied. Nothing is built for earlier revisions, numbers over
  time, prices or running a single case.
- **XVII**: existing components, words beside every color, checked with axe and the keyboard.
- **XVIII**: no agent, judge or fixed rule for a model changes.

## Design

### Start

`services/quality_runs.py` is what the page talks to: overview, start, cancel and one conversation. It
keeps no state of its own.

1. **Role**: editor, or the answer is `forbidden` before anything is read.
2. **What runs**: datasets with the use `quality_gate` that aren't archived, in their latest version, with
   their text cases, and every text caller once. Datasets without a text case are left out here, because
   the engine refuses them. A run with only cases or only callers works too.
3. **Total**: the page sends the total from its dialog. If it has changed, the start is refused with
   `conflict` and the dialog shows the new one. More than 200 is `limit_reached`, nothing is `invalid`.
4. **Target**: the server takes the draft of the signed-in session, or the live version if there is none.
   A request has no field for a draft of someone else. The page also says which of the two it showed; if
   that isn't the target any more, the answer is `conflict`.
5. **Draft**: the check, the audit record and the copy of Test Lab, in this order: `RevisionChoices.check`,
   `record`, `freeze`. The check gets the life of the copy, 15 minutes or 24 hours, and its answer also
   carries the named problems of a rejected draft; what Test Lab answers stays the same. Without the audit
   record nothing is stored. If the engine then refuses the run, the copy is discarded. After
   `unavailable` it isn't known whether the run was stored, so the copy stays until the run ends or it
   expires.
6. **One at a time**: in the step that creates the run, the store refuses it while a run with callers or a
   Quality run is open. It is the check of #457 with one more condition, for both pages. It has its own
   query, because the one for **Latest run** leaves Quality runs out. Runs with only datasets that aren't
   Quality runs stay as they are.

### A run on a draft

- The run names the copy where other runs name the live version. It also keeps the fingerprint, the time
  the copy expires, and a short list of the draft's agents: ID, name, role and the names of their tools.
- **Why the list**: scoring reads names of agents and tools after the run has ended, when the copy is gone.
  The engine also takes the agents of a conversation with a caller from it. So only the runtime and the tool
  rule read the copy. Runs on the live version read their revision, as today.
- **A copy that can't be read**: the runtime answers as when it is out of reach, so the rules of the engine
  stay. A conversation that hasn't started waits, and if none can start the run stops with
  `no_item_started`. One that is going on is an error. None of them uses the live version.
- **Permit**: `Talks.permit` gets the copy's ID and fingerprint. The runtime then reads this content for
  each turn and compares both, as for Test Lab. The tool rule of #347 is checked at every tool call and
  needs no change: a tool must be allowed by the copy and by the live version.
- **New live version**: three places in the engine compare the run with the live version. They use one
  helper, which leaves runs on a draft out. Runs on the live version stop as today.
- **24 hours**: the copy gets one fixed expiry in the storage when it is made. A conversation takes 10
  minutes at most, so the engine stops the run with the new reason `copy_expired` when less than that is
  left. Then none starts, and running ones end after their current turn, long before the copy is gone.
- **End**: `EvaluationRuns.settled` deletes the copy once `endedAt` is set and before the run is marked as
  settled. It also runs right after a start, when it leaves the copy alone. This one step runs after a
  finish, a cancel, a stop and a restart. Whatever error the deletion has, the cancel still succeeds, the
  run stays unsettled and the engine tries again, as for audit records.
- **Only this run**: a ticket and a publish can't name any copy already. Test Lab also asks which copy its
  own session uses; it refuses copies of runs.
- **Which host**: only a host with drafts has copies, today the test host. It already gives the content
  endpoint and the tool rule their reader of copies; the Quality service gets the same copies. The live app
  has no drafts (#347), so the page there offers the live version only. Giving it drafts isn't part of this.

### Who reads a run

One method of `EvaluationRuns` reads a run for a person. For a run on a draft that someone else started
it answers `not_found`, as for a run that doesn't exist. Everything a person can ask goes through it: run,
answers, cancel, results, conversations and trying a judge on them. Three methods read the store
directly today and move to it: `Judging.conversations`, `Judging.attempt` and `CallerRuns._found`, which also
answers `not_found` for every Quality run. The list of runs leaves such runs out in its query. The background work of the engine reads
without a person.

While someone else's draft run is open, the overview of both pages says only that another Quality run is
going on.

The Conversations page reads the records of the runtime and not runs, so it needs its own rule: its service
leaves out every record of an evaluation whose revision is a copy, and answers "gone" when one is asked for
by its ID. That holds for the owner too, who reads them on the Quality page. If nothing of a read page is
left, it reads the next one, so the list never looks empty too early. The check whether there is any
conversation reads whole pages for this too, so 200 left out ones cost a few reads and not one each. The total above the list comes from
the runtime and still counts them. Conversations with the live version and those of Test Lab stay as they are.

### What the banner says

| Situation, the first match wins | Banner |
| --- | --- |
| My Quality run is waiting or going on, or one on the live version | Progress and **Cancel run** |
| No Quality run for the target | Not run |
| The newest one was cancelled or stopped | Not run, with the reason |
| Scores are missing | Scoring goes on |
| The draft's fingerprint isn't the one of the run | Out of date, with the old answer in words |
| The rules of `run_summary` say no verdict | No verdict |
| The rules say passed or failed | Passes or fails the gate |

- **Which run belongs to the target**: for a draft, my newest Quality run on a draft that started after
  this draft was created. For the live version, the newest one on exactly this version. So a published
  draft starts as "Not run" until it is run again; showing its result on Releases is #465.
- **Number**: "Draft R14" is always the number it would get now. If another version goes live, the same
  draft is called R15, and its result stays, because the content is the same.
- **A draft with problems** has another content than the one that was tested, so it is out of date.

### What passed

`services/run_summary.py` stays the only place that decides. It gets one more answer: how many cases and
how many callers passed and ended, for the two cards. The rows for this are added to its table of tests.
Everything else in it stays, also that a broken case is an error for every judge that fits cases.

**Pass rate** is passed ÷ ended, rounded down. **Judges below threshold** counts the judges that can block
a release and are below theirs.

### Shared parts

This is the first code change, and the tests of #457 stay green and unchanged.

| From | To | What |
| --- | --- | --- |
| `state/caller_runs.py` | `state/run_view.py` | progress, verdict words, judges, failed conversations, results of a conversation, and the state with read, cancel, open and close |
| `components/caller_runs.py` | `components/run_view.py` | failed conversation, judge, dialog with the transcript, question before the cancel, asking again every 5 seconds |
| `services/caller_runs.py` | `services/run_reading.py` | latest run with its summary and one conversation with its scores |

Both states inherit from the shared one and say only which service they ask and which words they use. For
cases the shared conversation reads the stored answers next to the turns of the case.

## Page

```mermaid
flowchart LR
    E[Editor] -->|Run all, confirm| Q[Quality service<br/>role, own draft, total]
    Q -->|draft: check, audit, copy| C[(Frozen copy<br/>24 h at most)]
    Q -->|start with the mark| R[Queue of runs<br/>one with callers or Quality at a time]
    R -->|permit names run and copy| T[Runtime]
    T -->|reads the named content| C
    T -->|answers| D[(evaluation-records)]
    R -->|run ended: delete| C
    D --> J[Judges] --> D
    D --> S[run_summary<br/>what passed]
    S --> O{Owner, or a run on<br/>the live version?}
    O -->|yes| B[Banner, two cards,<br/>failed conversations]
    O -->|no| N[Same answer as for<br/>a missing run]
```

Flow: Open Quality → **Run all on Draft R14** → the dialog shows how many conversations, about how long, what is left out and which tools the live version doesn't allow → **Start run** → "42 of 180 done" → optionally **Cancel run** and confirm → "Scoring goes on" → "Draft R14 passes the gate" or "fails the gate" → open a failed conversation → read the transcript and all results → close it and be back at the same place.

Layout: One column. At the top the banner with a shield, the sentence, then **Pass rate**, **Judges below threshold** and **Last run**, and the run button. During a run a bar with its text and **Cancel run** take the place of the numbers. Below it two cards beside each other, **Datasets** and **Simulated callers**, each with "120 of 120 passed", a bar and a link. Below them the failed conversations, three at first and all of them after **Show all**. On a narrow screen everything is below each other. The transcript, the start and the cancel open in dialogs.

Reading order: Title, banner sentence, reason if it is not run or out of date, pass rate, judges below threshold, last run, button, refusal. Then the Datasets card, the Simulated callers card, failed conversations, number of others and of errors. Start dialog: what runs against which version, number and time, what is left out, tools that aren't allowed live, problems, buttons. Transcript dialog: case or caller, how it ended, messages from old to new, results of all judges with reasons.

Accessible use: Native controls with visible labels. Passed, failed, out of date and not run are words beside a color and an icon. The reason why the button is off is text beside it. Progress has a text, and only a change of state is announced politely, not each count. Refusals are alerts. Dialogs keep the focus inside and give it back to the control that opened them, and the button keeps the focus when it becomes **Cancel run** and back. Testers see the same text without the controls.

Diagram: The flow above, from the button over the copy, the queue and the runtime to the judges, the counting and the owner rule. It shows that only the run uses the copy and that it is deleted at the end.

Diagram index: The flow goes under "Evaluation Module" in `docs/architecture.md`, after the flow of runs with callers, and `docs/management-frontend.md` links to it. The repository has no separate index for product diagrams.

**Navigation**: an entry **Quality** in the group TEST for editors and testers, only in v2.

**Messages**: not set up here (without the evaluation setting, as on the three other evaluation pages),
loading, slow, failed with **Try again**, nothing to run, more than 200, another run is going on (a run of
simulated callers or another Quality run), a full queue, no live version, and problems of the draft with
their names.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| Someone reads the result of another person's draft | One method checks the owner for every page that reads a run, the list leaves the runs out in the query, and the Conversations page leaves out their records. Tests ask every way to read with another editor and a tester |
| An unpublished draft is kept longer than today | One copy for each run, deleted at its end, with a fixed expiry of 24 hours in the storage and at every read |
| A copy is used outside its run | Only the engine signs permits with a run and a copy. A ticket, a publish and Test Lab refuse it |
| A draft calls a tool that isn't allowed live | The rule of #347 at every call. The dialog names such tools, whose calls then fail in the run |
| The runtime is older than the console | It refuses the permit, so the conversations are errors, never passed and never the live version |
| The owner loses the editor role during a run | The run ends as every run does. The server refuses them the result, and nobody else can read it |
| One long run blocks the other page | One person works with Allegro for now. The page says what is going on, and the owner can cancel |
| The move breaks the Simulated callers page | It is the first task, and the tests of #457 stay unchanged |

**Deferral, asked with the approval**: the independent security review of the copy, the permit and the
owner rule, and the independent privacy review of the stored conversations with drafts, both to
[#273](https://github.com/PerfectThymeTech/allegro/issues/273), which @marvinbuss owns. He names the
reviewers; owning the issue isn't reviewing it. Until both are recorded there, nobody sets
`CALLER_EVALUATION_STORAGE` in an environment or grants access to the evaluation containers. Reviews of the
pull request aren't deferred.

**Why it is inactive everywhere**: without the setting there is no evaluation container, no engine, no
service for the page, which then only says that it isn't set up here. The permit rule alone starts nothing,
because only the engine asks for such a permit.

## Project Structure

```text
code/backend/src/caller_runtime/
└── domain/conversation.py                         a permit may name a run and a copy
code/management/management_app/
├── models/evaluation_runs.py, models/test_session.py   mark, draft of a run, permit
├── adapters/evaluation_run_store.py               one at a time, newest runs, list without others' drafts
├── adapters/test_copies.py                        copies that live as long as a run
├── services/evaluation_runs.py                    target, owner rule, expiry, end of the copy
├── services/evaluation_talk.py, services/judging.py    copy in the permit, agents of a draft run
├── services/test_revisions.py                     named problems and the life of a copy in the shared check
├── state/conversations.py                         without conversations of runs on drafts
├── services/run_summary.py                        numbers of cases and callers
├── services/run_reading.py                        new: shared, moved from caller_runs.py
├── services/quality_runs.py                       new: what the page asks for
├── state/run_view.py, components/run_view.py      new: shared, moved from caller_runs.py
├── state/quality.py, components/quality.py, pages/quality.py   new: the page
└── page_registry.py, composition.py               navigation and wiring
docs/                                              architecture, management-frontend, conversation-endpoints, security, testing
```

## Complexity Tracking

No violation to justify.
