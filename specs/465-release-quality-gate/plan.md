# Implementation Plan: Console v2 · Releases: check the quality result before publishing

**Branch**: `copilot/feature-console-v2-check-quality-result` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md)

## Summary

The Quality page already knows the answer about a draft or a version. That answer moves into one small
reader. Releases, Datasets, the Overview, the notification and the publish check ask it. The check is a second
condition beside the approval of #355, at the one place that every publish goes through.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because the check decides whether content goes live, and results of unpublished drafts show in more places. It adds no role, grant, container, model deployment, dependency or Terraform. It is off by default, and removing the setting ends it.

Checks: the targeted tests in [quickstart.md](quickstart.md): a table with every answer of the Quality page, a changed draft, a publish without a draft, both conditions, another person's draft, roles and logs; then `ci.py check`, one keyboard journey in both themes and the required CI jobs.

Impact: on merge nothing changes for anyone. No environment has the evaluation setting, none requires the gate, and the live app has no drafts.

Rollout: only the management app. Turning the gate on needs drafts and the evaluation setting in the same environment, plus test cases or callers and a judge that can block a release. Otherwise nothing could be published there. That is a later decision after the reviews below.

Success and failure checks: tests prove that without the setting every publish works as today and reads no result, that with it only a passed result of exactly this content is published, that a read that fails refuses the publish, and that no other person learns of a run on a draft.

Recovery: remove `CALLER_QUALITY_GATE`, restore the reviewed fingerprint of the settings from before and restart: publishing works as before. If the storage of the results is down while the gate is required, nobody can publish until it is back or the setting is removed. An older app ignores the new notifications. Nothing stored has to be changed.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex and the async Azure Cosmos SDK, all in use already. Tests use pytest,
in-memory containers, stand-ins for models and runtime, and Playwright. Everything is in `code/management`.

This plan is written against the branch of #466. `main` is merged with it before the first code change. If
its review changes a part named here, the merged code is used and the difference goes into the ledger.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing app and containers. No Terraform and no new service.
- **II**: the server decides, for the content it stores, and refuses when it can't know. Logs and audit
  records have codes only.
- **III**: the documents and the diagram change with the code.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they are
  marked so. Implementation waits for approval.
- **XVI**: one reader is moved instead of written again. Nothing is built for several people, emergencies or
  older runs.
- **XVII**: existing components, words beside every color, checked with axe and the keyboard.
- **XVIII**: no agent, judge or fixed rule for a model changes.

## Design

### One reader

`services/quality_result.py` answers about a draft, a version or a dataset. The states and their order are in
[data-model.md](data-model.md).

- It takes over from `QualityRuns.overview` which run counts and whether it is out of date, and from
  `banner_of` which state that is. `QualityRuns` and the banner then use it. `banner_of` keeps its words.
- `run_summary` still decides what passed. For a dataset it gets one more count, with the function that
  already counts cases and callers.
- The fingerprint of a loaded draft comes from the function that `RevisionChoices.draft` uses today. It is
  made callable for a view, so the publish check uses the view that it publishes.
- For a dataset the run store gets one query. It has the owner rule in it, as the list of runs has.
- The reader is asked about a version or a dataset only for an editor or a tester, with the check that the
  Quality page uses. It is asked about a draft only by the draft service, which has checked its owner.

### The check on publishing

1. `DraftService.publish` checks version, conflicts and confirmations as today.
2. Only where the gate is required, it asks the reader for the view it is about to publish. All reads together
   may take 5 seconds. A failure or a longer read is `unavailable`. The person's rights are checked again
   after it, as they are today right before the write.
3. The answer goes to `ConfigurationRepository.publish` beside the approval. This method collects one issue
   for each unmet condition and refuses before it writes anything.
4. A publish that brings no answer is refused with `quality_needs_draft`: the older pages, the API and the
   command. `initialize` has no such check.
5. The write still needs the ETags of the draft and of the live version from step 1. A draft that changes in
   between is a conflict, as today.

A newer run that someone starts between steps 2 and 5 doesn't matter: this content has passed.

**Setting and wiring**: `CALLER_QUALITY_GATE` works as the setting of the approval, with the two refusals at
the start in [the contract](contracts/quality-gate.md). The repository gets whether the gate is required, and
the draft service gets the same value and the reader in one small object, as with `ApprovalPolicy`. The
composition refuses two different values. The evaluation parts are built after the drafts, so the reader is
handed over as a function that is asked at each use.

### Releases

`DraftService.review` adds `quality` for the same view it checks, with the same limit of 5 seconds. The
Overview waits 10 seconds for this answer, so a slow result costs neither page the rest of the check. The card shows it as a row. The gate is one
more reason for the disabled button, after the approval. Where it isn't required, everything but a pass is one
more warning. `_reset()` also clears `revision`.

### Overview and Datasets

- **Overview**: one rule in `services/attention.py` with the page Quality. The live version is read with the
  reader, and the draft's result comes with the review that the Overview reads already. The rule waits for
  both and is handed over with `_look`. If one can't be read, a known failure of the other still shows, and
  the card says that something couldn't be checked. Without the evaluation setting the rule answers
  "nothing".
- **Datasets**: the detail gets the row **Last result**. It names the version of the dataset if a newer one
  exists.

### Notification

One function decides whether a run sends an event, and builds it. It is called at two places, because a run
without judges never reaches the scoring:

| Where | Sends for |
| --- | --- |
| The end of a run (`EvaluationRuns.settled`) | a run that stopped on its own, and a finished one without any judge |
| After the scoring (`JudgingTask`) | a finished run, once `judgedAt` is stored |

Only Quality runs count, and never a cancelled one. The result comes from the reader. Sending never raises.
As with all notifications, one can be lost if the app stops at that moment.

## Page

```mermaid
flowchart LR
    RS[run_summary<br/>what passed] --> R[quality_result<br/>one reader]
    ST[(evaluation-runs)] --> R
    R --> Q[Quality page]
    R --> RV[Releases<br/>Ready to publish?]
    R --> OV[Overview, Datasets]
    R --> N[Notification to<br/>who started the run]
    E[Editor] -->|publish| D[Draft service<br/>loads the draft]
    D -->|this content?| R
    D -->|content and answer| C{Repository:<br/>gate required?}
    O[Publish without<br/>a draft] --> C
    C -->|no, or passed| L[(Live version)]
    C -->|anything else| X[Refused with the reason,<br/>nothing published]
```

Flow: Open Releases with a draft → **Ready to publish?** checks it and shows the quality result → if it isn't "passed", follow the link to Quality and run all → get "Quality run finished" → go back to Releases → "Passed, 180 of 180 conversations" → **Publish R14**.

Layout: Only additions. In **Ready to publish?** one row for the quality result stands above the button, in the form of the approval's row: icon and word, the number of conversations, the link. The reason at the disabled button stays where it is. In a dataset's detail **Last result** is the last labeled row above the cases. **Needs attention** and the notifications get a line in their existing form. On a narrow screen the row wraps.

Reading order: In the card: title, result of the check, problems and warnings, approval if it is required, quality result with its number and link, confirmation, note, button, reason. In the dataset: the rows of today, then **Last result**, then the cases. In the Overview line: what fails, then the link to Quality.

Accessible use: Native link and button with visible labels. Every state is a word beside its icon and color. The reason of the disabled button is connected to it as today, and a changed result is announced politely with the check. The focus stays when the card reads again. Both themes, 320 px and the keyboard are covered by the journey.

Diagram: The flow above, from the runs over the one reader to the pages, the notification and the check. It shows that every publish passes the repository and that only a passed result of the loaded draft gets through.

Diagram index: The flow goes under "Evaluation Module" in `docs/architecture.md`, after the flow of the Quality page, and `docs/management-frontend.md` links to it. The repository has no separate index for product diagrams.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| A way to publish goes around the gate | The condition is in the one method that all of them use, and it refuses when no answer comes with the publish. Tests go through session, access token and command |
| Another content is published than the one that passed | Fingerprint of the loaded view, and the ETags at the write |
| The storage of the results is down | Refused with its own reason. Recovery above |
| Someone learns of a run on another person's draft | The review is only about the own draft, the dataset query has the owner rule, and the event is for one account. Tests ask as another editor and as a tester |
| The move changes the Quality page | It is the first task, and the tests of #466 stay unchanged |
| Someone requires the gate too early | No start without drafts and evaluation. The guide says what else an environment needs |

**Deferral, asked with the approval**: the independent security review of the publish check, and the independent
privacy review of the places that now show results of a draft, both to
[#273](https://github.com/PerfectThymeTech/allegro/issues/273), which @marvinbuss owns. He names the
reviewers; owning the issue isn't reviewing it. Until both are recorded there, nobody sets
`CALLER_QUALITY_GATE` or `CALLER_EVALUATION_STORAGE` in an environment. Reviews of the pull request aren't
deferred.

**Why it is inactive everywhere**: without the evaluation setting there are no runs and no reader, so the pages
look as today and nothing is sent. Without its own setting the check doesn't exist, and with it the live app
doesn't start while drafts are off.

## Project Structure

```text
code/management/management_app/
├── services/quality_result.py                     new: the one reader, partly moved
├── services/quality_runs.py, state/quality.py     use it
├── services/run_summary.py                        count for one dataset
├── services/test_revisions.py                     fingerprint of a loaded draft
├── adapters/evaluation_run_store.py               newest finished run of a dataset
├── settings.py, live.py, composition.py, services/apply_default_prompts.py   setting and wiring
├── adapters/configuration_repository.py, adapters/draft_repository.py        the condition
├── services/drafts.py                             asks for the result, adds it to the review
├── api/configuration.py, services/issue_wording.py                           codes and words
├── state/release_card.py, components/release_card.py                         row, reason, fix
├── services/attention.py, state/overview.py       line in Needs attention
├── state/datasets.py                              Last result
└── models/notifications.py, services/notifications.py,
    services/evaluation_runs.py, services/judging.py                          the event
docs/                                              architecture, configuration-guide, security,
                                                   management-frontend, testing
```

## Complexity Tracking

No violation to justify.
