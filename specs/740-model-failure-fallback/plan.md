# Implementation Plan: A conversation goes on when a model fails

**Branch**: `copilot/feature-conversation-falls-back-to-other-models` | **Date**: 2027-01-02 | **Spec**: [#740](spec.md)

## Summary

Each kind of model gets a second one from the same environment: the other voice model after two
refused starts, and the other text model for a request that fails or has no first word after 6
seconds. The runtime counts failures and tries a broken model last for a minute. If nothing works,
the conversation ends with the reason `service_unavailable`.

The limit is **600 new lines** of product code, and about 555 are expected. [Size](#size) names them
for each file. The notice on **Overview** and the pretended failures are PerfectThymeTech/allegro#763.

Rationale: The takeover belongs in the two adapters that talk to the models, because only they know whether the person already received a word and whether an attempt is still open. One small class counts the failures for both, so that the order of the models and the alarm follow the same rule.

Checks: The new tests of each task fail before its change and pass after it, the existing tests pass except those that the tasks name, and the repository check, the docs check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged, interaction, interface, data","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","diagram","diagram index","tasks","current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`, Reflex in `code/management`, Terraform in
`code/infra`; pytest, ruff and mypy through `ci.py`. No new dependency, service or store. The
counts are in memory: each replica learns on its own, and a restart forgets them.

## Design

Diagram: The flow below shows the order of the attempts for a call and for a request.

```mermaid
flowchart TD
    S[Call starts] --> V1[Voice model]
    V1 -->|refused| V2[Same voice model again]
    V2 -->|refused| V3[Other voice model]
    V1 & V2 & V3 -->|begins| C[Call runs]
    V3 -->|refused| X[Ends: service_unavailable]
    C --> T1[Request to its text model]
    T1 -->|first word| A[Answer]
    T1 -->|fails, or 6 s without a word| T2[Other text model, once]
    T2 -->|first word| A
    T2 -->|fails| M["I could not finish that, please try again."]
    M -->|next request fails too| G["Voice says: I'm sorry, I can't help right now. Please try again later."]
    G --> X
    C -->|voice connection breaks| X
```

Diagram index: The diagram goes into `docs/architecture.md`, section "Speaking Model and Working Agents", with the code of the text model. The repository has no separate index for diagrams.

**Voice start (FR-001, FR-002).** `GptLiveAdapter.start` tries its model twice, as today, then the
other one once, all within the ten seconds of a start. Where feature 696 makes no second attempt
(refused sign-in, no answer, invalid answer), there is none with the other model either. The
store accepts a further attempt only for another model ([data model](data-model.md)).

**Text request (FR-007 to FR-009).** `FoundryTextAdapter` runs a request with the model of the
agent, then once with the other one. The greeting and the goodbye are almost the same code today; they
get one shared function, so that the takeover is written once for both. The 6 seconds only apply if
another model can follow; the last one has the time of the whole request. Parts of an answer are held until the first word or tool call
arrives. After that, the other model stays out. Tool results are part of the request, so no tool
runs again. A failed request is closed at once, because only one may be open.

**Broken models (FR-012).** `model_health.py` counts for each model. After three failures in a row
within a minute, new conversations try it last for a minute. Then one conversation tries it first
again. A call decides this at its start; each text message decides anew.

**Orderly end (FR-010, FR-011).** A call sends `ended` with the code `service_unavailable` and
closes normally, also before it is ready. The management accepts only `ready` as the first message
today, so its relay and its simulated calls learn this end: Test Lab shows the sentence, and a
simulated call that finds no model at its start waits and tries again, as it does today. If a running call ends because of the text models, `session_end.py` ends it as today with a
goodbye and its time limits, but doesn't ask a model for the words: GPT-Live gets one fixed sentence to
say in the language of the call. It takes the place of "I could not finish that" for this request. A
text conversation ends after the second message in a row without an answer. Faults of the store, the sign-in or the configuration keep their own codes.
The [contract](contracts/model-failure.md) has the messages, and the
[records contract](contracts/conversation-records.openapi.json) gets the reason as version 1.4.0.

**Log and alarm (FR-013, FR-014).** `test.model.replaced` and `test.model.broken` are new
entries with fixed codes. A new alarm matches a broken model and an end without a model.

**Settings (FR-016).** `CALLER_LIVE_OTHER_DEPLOYMENT` and `CALLER_LIVE_OTHER_MODEL` name the other
voice model. Terraform fills them from the two voice models that an environment already describes.

Flow: A tester starts a test in Test Lab as today. If it ends because no model worked, the conversation stays on the page with one more row, "The conversation ended because no model was available." Without a conversation, only this row is there. The tester can start the next test as after any other end.

Layout: The row looks like the rows for the other reasons and is in the same place, below the last message. It wraps at 320 px like them.

Reading order: It stays as it is.

Accessible use: As for the other reasons, a screen reader hears "Ended", and the row can be read in the conversation, which the keyboard reaches. Nothing depends on color.

## Size

The limit is 600 new lines of product code, without tests and documentation (Q20). The numbers come
from a trial of the whole feature, which had 843. Lines that only moved to the right aren't counted.

| File | At most | For |
| --- | --- | --- |
| `code/backend/src/caller_runtime/adapters/admission_repository.py` | 9 | the store accepts the attempt with the other voice model |
| `code/backend/src/caller_runtime/adapters/foundry_text.py` | 217 * | the takeover, its limits and the counts of text requests |
| `code/backend/src/caller_runtime/adapters/gpt_live.py` | 76 * | the attempt with the other voice model |
| `code/backend/src/caller_runtime/api/connection.py` | 1 | public name of the new reason |
| `code/backend/src/caller_runtime/api/voice.py` | 15 | the orderly end of a call |
| `code/backend/src/caller_runtime/composition.py` | 88 * | order of the models, settings, a failure at the start |
| `code/backend/src/caller_runtime/domain/records.py` | 1 | the reason in the record |
| `code/backend/src/caller_runtime/live.py` | 2 | passes the settings on |
| `code/backend/src/caller_runtime/observability.py` | 17 * | two log entries and the alarm |
| `code/backend/src/caller_runtime/services/admission.py` | 7 | the rule for the third voice attempt |
| `code/backend/src/caller_runtime/services/conversation.py` | 11 | the end after two requests |
| `code/backend/src/caller_runtime/services/model_health.py` | 101 * | new: counts failures, avoids a broken model |
| `code/backend/src/caller_runtime/services/session_end.py` | 14 ‡ | the fixed sentence before the end |
| `code/backend/src/caller_runtime/services/text_conversation.py` | 16 | the end of a text conversation |
| `code/backend/src/caller_runtime/settings.py` | 16 | the other voice model |
| `code/contracts/conversation-records.openapi.json` | 2 | the reason in the record |
| `code/infra/terraform/app_environment/container_apps.tf` | 3 | the two settings |
| `code/infra/terraform/modules/model-access/main.tf` | 4 | which voice model is the other one |
| `code/infra/terraform/modules/model-access/outputs.tf` | 10 | its name and model |
| `code/infra/terraform/modules/monitoring/main.tf` | 5 | the alarm |
| `code/management/management_app/adapters/caller_voice_client.py` | 3 † | a simulated call waits if no model works at its start |
| `code/management/management_app/adapters/record_client.py` | 1 | accepts the reason |
| `code/management/management_app/adapters/relay_frames.py` | 3 | accepts the reason |
| `code/management/management_app/adapters/test_session_client.py` | 10 † | passes on an end before `ready` |
| `code/management/management_app/adapters/text_relay.py` | 6 | the end of a text conversation |
| `code/management/management_app/components/live_audio_js.py` | 12 * † | accepts the reason, also before `ready` |
| `code/management/management_app/models/test_session.py` | 18 * | the reason |
| `code/management/management_app/state/test_console.py` | 2 | the sentence for the end |
| `code/tools/scripts/check_environment.py` | 12 | checks the two settings |
| **Total** | **682** | |

\* In the trial, these files also held code of the two parts that moved to PerfectThymeTech/allegro#763.
Sorted by hand, that is about 90 lines in all of them together, so **about 590** remain. The shared
function for the greeting and the goodbye saves an estimated 35 more, which leads to **about 555**.

† 17 lines in these three files are an estimate for the end of a call before `ready`, which the last
check of the documents added. The trial didn't count them.

‡ Counted in a separate trial of the fixed sentence (Q19): 15 lines, one of them in `voice.py`.

The total is counted after each task and logged in the ledger:

```bash
git diff -w --numstat origin/main...HEAD -- code ':(exclude,glob)**/tests/**'
```

If a task would lead to more than 600, the work stops before it, and the pull request says what could
be left out.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the other models are in the same account, with the same identity and the same checks. Log
  entries have fixed codes only.
- **III**: contracts, configuration guide, architecture and runbook change with the code.
- **IV, XVI**: no new service or store. The one new class serves FR-012 to FR-014. Nothing is
  prepared for #763.
- **VI**: at most three voice starts and two requests to a text model, within today's limits.
  During a failure, a request can cost a second one; after three failures, the broken model is
  skipped.
- **VII**: the alarm has a threshold, and the runbook names its owner and what to do. Tests check
  that no words of a call get into the log.
- **VIII**: two settings and one alarm, reversible, routine for `int`.
- **IX**: each task writes its tests first and names the existing ones that change.
- **X**: standard track. No change of trust, permissions or sensitive data.
- **XVII**: the one new sentence is a row like those for the other reasons, with the same accessible
  use; a browser test covers it.
- **XVIII**: which model answers can change. Nothing is due before approval or merge. Before the
  release, normal conversations are checked in Test Lab in `int`, with the results linked from the
  pull request ([quickstart](quickstart.md)). Nobody can cause a failure there on purpose until
  PerfectThymeTech/allegro#763, so automated tests show the cases of a failure,
  and that issue checks them in `int`.
- **XI, XIII, XIV**: approval comes before any code in this branch. Separate agents review the
  change, and a person merges it.
- The other principles aren't affected.

## Project Structure

The product files are in [Size](#size). New tests are in
`code/backend/tests/unit/test_model_health.py` and
`code/backend/tests/integration/test_model_failure.py`; the others go into the existing test files of
each part. Documentation: `docs/conversation-endpoints.md`, `docs/architecture.md`,
`docs/configuration-guide.md`, `docs/management-frontend.md`, `docs/runbooks/monitoring.md` and
`docs/runbooks/scaling.md`.

## Rollback

Deploy the version before the change, management and runtime together. Keep the new reason in the
list of reasons (one line each in `records.py`, `record_client.py` and the records contract):
without it, the list of conversations shows an error while a record with this reason exists.
