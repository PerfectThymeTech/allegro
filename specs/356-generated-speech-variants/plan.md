# Implementation Plan: Console v2 · Datasets: generated speech and variants

**Branch**: `copilot/feature-console-v2-datasets-generated-speech-varia` | **Date**: 2026-12-29 | **Spec**: [spec.md](spec.md)

## Summary

The runtime gets one operation that turns text into speech, built like the one for judges. The background task that
works off the runs also works off speech jobs: it asks for one case after the other, stores each clip, and at the end
adds all new cases with one save. The Datasets page gets two buttons, one dialog and a progress bar.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, security, privacy, destructive", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: High risk, because a new operation calls a paid model with text from the console and the job deletes clips. The design stays small by reusing the queue and counter of #126, the clips of #318, the sounds of #492 and the way the runtime asks the judges' model.

Checks: `ci.py check` (Ruff, mypy, locks) and `ci.py test` with the pytest files named in [quickstart.md](quickstart.md). CI runs both in the application jobs that `Project checks` aggregates.

Impact: Editors get two actions where the speech model exists. No environment has it, so merging changes nothing visible except two disabled buttons with a reason. A job uses the paid model for at most 200 cases, and a test run may wait for one case of a job.

Rollout: Deploy the runtime, then the console. Both work without the speech model. Switching it on is a separate change of the environment file (#520), after the independent security and privacy review of #273.

Success and failure checks: Tests prove that a finished job adds exactly the announced cases in one version; that a cancel, a failure and a restart add none and delete the clips; that the server refuses a second start, a tester and a missing model; and that no case text reaches logs or audit records. After the model is switched on, one text case is turned into speech and played before anyone uses it.

Recovery: Take the speech model out of the environment file. Then no job can start and an open one fails, while saved cases and clips stay playable. Don't go back to an older console image once variants are saved, because it can't read those dataset versions (see [data-model.md](data-model.md)). If that is unavoidable, first save each such dataset without its variants. The older image can then open the latest version, but not the earlier ones with variants.

## Technical Context

**Language/Version**: Python as locked in each application

**Primary Dependencies**: the existing FastAPI, Reflex, OpenAI, Azure Cosmos DB and Azure Blob clients. No new one.

**Storage**: the existing containers for runs, datasets, audit records and clips

**Testing**: pytest with fakes for the model and the storage, browser tests with the existing Playwright setup

**Target Platform**: the two existing Azure Container Apps and the Foundry deployment of #520

**Project Type**: two web applications

**Performance Goals**: conversations and judges keep their capacity. One speech request runs at a time, and only while a conversation slot is free.

**Constraints**: no new setting, container, role, Azure resource, worker or job framework; each call stays below the 240 seconds of the ingress

**Scale/Scope**: at most 200 cases per job, one job at a time, six open jobs, four tasks

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing Azure services and the two applications. No Terraform change.
- **II**: the workload identity and a one-time permit protect the operation. The server checks the role. Text and accent are untrusted data for the model.
- **III**: documents and diagram change in the same commits.
- **V**: the operation is in the FastAPI runtime, the job and the page in the Reflex app.
- **VI**: people's conversations come first; the runtime refuses speech when no slot is free.
- **VII**: logs hold codes, numbers and durations, never text, names or audio.
- **IX**: tests come first in each task, for what can break.
- **X**: the disabled-increment exception is under *Deferred review*.
- **XI**: a person answered Q1 to Q5. Q6 to Q13 are logged agent decisions. Implementation waits for approval.
- **XIII**: only this directory, `code/` and `docs/` change.
- **XVI**: no framework: one more kind of record in the queue that exists.
- **XVII**: existing components, native controls and words for every state.
- **XVIII**: the assistant's behavior doesn't change.

## Design

Fields and states are in [data-model.md](data-model.md), the operation in [the contract](contracts/speech.md), and
the open facts about the model in [research.md](research.md).

### Speech in the runtime

- `POST /v1/evaluation/speech` exists only with the speech model. It has the guard of the judge operation, with its own permit.
- It asks the model once, without storing and without tools. The instructions are fixed. Text, speed and accent are JSON data in the user message, so an accent can't become an instruction. The voice is one of a fixed list.
- It compares the spoken words with the text by letters and digits only, and refuses a difference as `unusable_answer`. This also catches a text or accent that made the model say something else.
- The console tries once more. This way each HTTP call stays short.

### The job in the console

- **Start**: checks role, model, clip storage, latest version, the announced number, the 200 cases and the accent. The same function calculates the number for the dialog and the start.
- **Work**: the existing task looks after the runs first. If none has work, it makes one case of the oldest job: ask for the parts of the text, join them, add noise, store the clip, and record its ID. If the job was canceled meanwhile, the clip is deleted at once.
- **Tries**: other words are asked for once more per case, not per part. Without capacity, or while people upload clips, the case waits and doesn't count as tried. If the model can't be reached, the case is tried again with growing pauses for 10 minutes, then the job fails. Every such wait ends the pass, so runs go on.
- **Long cases**: one request has whole turns up to about 3,000 characters, and the parts are joined.
- **Save**: read the latest version, add the cases and use the existing save as the person who started. On a conflict read again, up to five times. The existing lock of the runs covers the save, so a cancel comes either before it or finds the job finished.
- **End without a version**: first ask whether a version uses the clips, because an answer of the save can get lost. If so, the job counts as finished. If not, delete the clips. If that can't be checked, delete nothing and try again.
- **Restart**: an active job fails, and waiting ones go on. A clip that was stored right before a crash and isn't in the job yet goes with the hourly clean-up.
- **Limits**: a job fails after 18 hours, because a clip can be saved only in its first 20 hours.

### Variants

- The combinations of voice, speed and noise are put in an order that spreads evenly, and each case takes its next ones. Combinations that the dataset already has for the case are left out. They are recognized by the mark, the same scenario, turns and expectations, and the differences at the end of the name. Cases with the same content share their combinations. If an editor changes the differences in a name, that variant isn't recognized anymore. Accents that start with the same 40 characters count as the same.
- Every variant is spoken from the transcript. The noise is mixed in the console with the sounds and levels of #492.
- A name is the original's name and the differences, for example `Billing dispute · Coral, slow, Street`. An accent comes last, with at most 40 characters. The differences always stay whole; the original's part is shortened to fit 128.
- The spoken minutes come from the number of characters and the speed, rounded up.

### The page

Flow: **Generate speech** or **Make synthetic variants** → choose → read how many cases and minutes it makes → **Start** → a progress bar with "12 of 40" and **Cancel** → the new version appears, or a sentence says why there is none and that nothing was kept.

Layout: The two buttons sit below the cases next to **Add case**. While a job runs, the progress and **Cancel** take their place. The dialog has one column like the other dialogs of the page. At 320 pixels the buttons wrap below each other.

Reading order: In the dialog: title, voices, speeds, noise, accent, variants per case, number of new cases and minutes or the reason why it can't start, then **Start** and **Close**. The dialog for text cases leaves out speeds, noise and variants.

Accessible use: Native checkboxes in named groups, a labelled number field and buttons, all by keyboard. The count, the progress and the result are announced politely, and a disabled button has its reason as text next to it. No state is shown by color alone.

Diagram: The Evaluation Module diagram gets the speech job: page to job service to run store, background task to the speech operation of the runtime and its model, and background task to the clips service and the evaluation service. It shows that text leaves the console only to the runtime and that all cases enter through the existing save.

Diagram index: The diagram stays under "Evaluation Module" in `docs/architecture.md`, and `docs/management-frontend.md` links to it. The repository has no separate index for product diagrams.

## Rejected alternatives

| Alternative | Why not |
| --- | --- |
| A second background task for speech | It would need its own recovery and lock. The answer asks for no second worker |
| Several cases at once | It takes capacity from people and judges, and nobody waits in front of the page |
| Add noise to the original clip instead of speaking again | It can't change voice or speed |
| Hold all clips in memory until the end | 200 clips can be several gigabytes |
| Store the text of new cases in the job | More copies of content. The job can derive them from the dataset version |
| Two tries inside the runtime | One call could last longer than the ingress allows |

## Risks

| Risk | Answer |
| --- | --- |
| Someone else calls the operation and causes cost | Only the console's identity with a one-time permit for this text. Only editors start, one request runs at a time, and a job has at most 200 cases with two tries each |
| A text or an accent tries to give the model instructions | Both are data, the model has no tools, and other words than the text are refused |
| Content reaches logs or stays behind | Logs hold codes and numbers only, clips of a job that didn't finish are deleted, and tests check both |
| The model writes numbers in its transcript differently than the case does | The case fails and says so. Checked with the first real cases, before anyone uses it |
| A long job delays test runs | Runs go first; a run waits for at most one case |
| A job leaves clips that nobody uses | Deleted at the end, and by the hourly clean-up if that fails |
| The model ignores speed or accent | The words are still right. An editor can listen, and remove the case |

## Deferred review

**Disabled increment** (constitution, Principle X). No environment has the speech model, so nothing can be generated
after merging. Two things prove that before the merge: the tests refuse a start without the model, and T004 compares
the environment files, which name none. Reverting the pull request undoes it. The independent security and privacy
review of the new operation and the job is therefore asked to wait for [#273](https://github.com/PerfectThymeTech/allegro/issues/273),
owner @marvinbuss. It's due before the speech model is switched on in any environment. For `int` with one person and
made-up data, an independent review agent does it before the feature gets there
([#514](https://github.com/PerfectThymeTech/allegro/issues/514), option A). The approval of this plan decides that.
The reviews of the pull request aren't deferred.

## Project Structure

```text
code/backend/src/caller_runtime/    the speech operation, its service and its model client
code/management/management_app/     models, run store, job in the task, runtime client, Datasets page
docs/                               architecture, endpoints, security, console, configuration, runbook
```

**Structure Decision**: the job gets its own service module beside `services/evaluation_runs.py`, and the page its own
state and component modules beside those for audio clips. Everything else extends existing files.
