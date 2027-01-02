# Implementation Plan: A conversation goes on when a model fails

**Branch**: `copilot/feature-conversation-falls-back-to-other-models` | **Date**: 2027-01-02 | **Spec**: [#740](spec.md)

## Summary

Each kind of model gets a second one from the same environment: the other voice model after two
refused starts, and the other text model for a request that fails or has no first word after 6
seconds. The runtime counts failures and tries a broken model last for a minute. If nothing works,
the conversation ends with the reason `service_unavailable`.

**It is larger than the limit.** The trial has **843 new lines** of product code, not about 500.
[Size](#size) names them for each file and says what could be left out.

Rationale: The takeover belongs in the two adapters that talk to the models, because only they know whether the person already received a word and whether an attempt is still open. One small class counts the failures for both, so that the order of the models, the alarm and the notice follow the same rule.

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
    M -->|next request fails too| X
    C -->|voice connection breaks| X
```

Diagram index: The diagram goes into `docs/architecture.md`, section "Speaking Model and Working Agents", with the code of the text model. The repository has no separate index for diagrams.

**Voice start (FR-001, FR-002).** `GptLiveAdapter.start` tries its model twice, as today, then the
other one once, all within the ten seconds of a start. Where feature 696 makes no second attempt
(refused sign-in, no answer, invalid answer), there is none with the other model either. The
store accepts a further attempt only for another model ([data model](data-model.md)).

**Text request (FR-007 to FR-009).** `FoundryTextAdapter` runs a request with the model of the
agent, then once with the other one. The 6 seconds only apply if another model can follow; the last
one has the time of the whole request. Parts of an answer are held until the first word or tool call
arrives. After that, the other model stays out. Tool results are part of the request, so no tool
runs again. A failed request is closed at once, because only one may be open.

**Broken models (FR-012).** `model_health.py` counts for each model. After three failures in a row
within a minute, new conversations try it last for a minute. Then one conversation tries it first
again. A call decides this at its start; each text message decides anew.

**Orderly end (FR-010, FR-011).** A call sends `ended` with the code `service_unavailable` and
closes normally, also before it is ready. A text conversation does so after the second message in a
row without an answer. Faults of the store, the sign-in or the configuration keep their own codes.
The [contract](contracts/model-failure.md) has the messages, and the
[records contract](contracts/conversation-records.openapi.json) gets the reason as version 1.4.0.

**Log, alarm, notice (FR-013, FR-014).** `test.model.replaced` and `test.model.broken` are new
entries with fixed codes. A new alarm matches a broken model and an end without a model. The
service status lists both for one hour, and Overview reads them from there.

**Pretended failures (FR-015).** The signed permit of a test names one of five cases. The adapters
then fail before they send anything. Nothing is counted, no alarm is raised, and the codes in the
log end with `_pretended`. A permit for a caller from outside can't have it.

**Settings (FR-016).** `CALLER_LIVE_OTHER_DEPLOYMENT` and `CALLER_LIVE_OTHER_MODEL` name the other
voice model. Terraform fills them from the two voice models that an environment already describes.

Flow: In Test Lab, a tester picks the version, the voice and the pretended failure, then starts. A line in the running test names the failure, and the end shows "The conversation ended because no model was available." On Overview, the button of the notice leads to the card "Service health" on the same page, because everyone who sees the notice can open it.

Layout: The list "Pretend a failure" stands after the voice and looks like the lists next to it. The notice is the first entry of the existing card for things that need attention. Both wrap at 320 px like their neighbors.

Reading order: Version, voice, pretended failure, Start; then the line in the running test. On Overview, the notice comes before the other entries of the card.

Accessible use: The list is the existing select with a label that includes the current choice, and works with the keyboard. The line has the role `status`, so a screen reader announces it. Nothing depends on color alone.

## Size

Counted in a trial of the whole feature, without tests and documentation. Lines that only moved to
the right aren't counted; with them, GitHub will show about 921 added lines. Without blank lines and
comments, 733 remain.

| File | New lines | For |
| --- | --- | --- |
| `code/backend/src/caller_runtime/adapters/admission_repository.py` | 9 | the store accepts the attempt with the other voice model |
| `code/backend/src/caller_runtime/adapters/foundry_text.py` | 217 | the takeover, its limits and the counts of text requests |
| `code/backend/src/caller_runtime/adapters/gpt_live.py` | 76 | the attempt with the other voice model |
| `code/backend/src/caller_runtime/api/connection.py` | 1 | public name of the new reason |
| `code/backend/src/caller_runtime/api/status.py` | 4 | the failures of the last hour |
| `code/backend/src/caller_runtime/api/voice.py` | 14 | the orderly end of a call |
| `code/backend/src/caller_runtime/composition.py` | 88 | order of the models, settings, a failure at the start |
| `code/backend/src/caller_runtime/domain/conversation.py` | 13 | the pretended failure in the permit |
| `code/backend/src/caller_runtime/domain/records.py` | 1 | the reason in the record |
| `code/backend/src/caller_runtime/live.py` | 2 | passes the settings on |
| `code/backend/src/caller_runtime/observability.py` | 17 | two log entries and the alarm |
| `code/backend/src/caller_runtime/services/admission.py` | 7 | the rule for the third voice attempt |
| `code/backend/src/caller_runtime/services/conversation.py` | 11 | the end after two requests |
| `code/backend/src/caller_runtime/services/model_health.py` | 101 | new: counts failures, avoids a broken model, keeps the notice |
| `code/backend/src/caller_runtime/services/text_conversation.py` | 16 | the end of a text conversation |
| `code/backend/src/caller_runtime/settings.py` | 16 | the other voice model |
| `code/contracts/conversation-records.openapi.json` | 2 | the reason in the record |
| `code/infra/terraform/app_environment/container_apps.tf` | 3 | the two settings |
| `code/infra/terraform/modules/model-access/main.tf` | 4 | which voice model is the other one |
| `code/infra/terraform/modules/model-access/outputs.tf` | 10 | its name and model |
| `code/infra/terraform/modules/monitoring/main.tf` | 5 | the alarm |
| `code/management/management_app/adapters/record_client.py` | 1 | accepts the reason |
| `code/management/management_app/adapters/relay_frames.py` | 3 | accepts the reason |
| `code/management/management_app/adapters/runtime_status_client.py` | 28 | checks the failures in the status |
| `code/management/management_app/adapters/text_relay.py` | 6 | the end of a text conversation |
| `code/management/management_app/api/test_sessions.py` | 3 | puts the choice into the permit |
| `code/management/management_app/components/lab_audio_js.py` | 4 | passes the choice on |
| `code/management/management_app/components/lab_voice.py` | 44 | the list and the line in the running test |
| `code/management/management_app/components/live_audio_js.py` | 8 | sends the choice, accepts the reason |
| `code/management/management_app/models/test_session.py` | 18 | the choice and the reason |
| `code/management/management_app/pages/test_lab.py` | 9 | places the list |
| `code/management/management_app/services/attention.py` | 24 | the wording of the notice |
| `code/management/management_app/state/overview.py` | 7 | the notice as one more check |
| `code/management/management_app/state/status.py` | 11 | the notice as one more check |
| `code/management/management_app/state/test_console.py` | 2 | the sentence for the end |
| `code/management/management_app/state/test_session.py` | 46 | the state of the list |
| `code/tools/scripts/check_environment.py` | 12 | checks the two settings |
| **Total** | **843** | |

**What could be left out**, by a count of the trial's lines by hand:

| Part | New lines | What is missing without it |
| --- | --- | --- |
| Pretended failures in Test Lab | about 170 | Nobody can cause a failure in `int` on purpose; only automated tests show the behavior |
| Notice on **Overview** | about 115 | Failures are only in the log and the alarm |
| Both | about 285 | About 560 remain: the other models, the avoidance, the orderly end, the log and the alarm |

A shared helper for the greeting and the goodbye would save an estimated 35 more lines without any
loss. With both parts left out, this leads to about 525. The tasks put both parts last, so that
they can move to issues of their own.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the other models are in the same account, with the same identity and the same checks. Log
  entries have fixed codes only.
- **III**: contracts, configuration guide, architecture and runbook change with the code.
- **IV, XVI**: no new service or store. The one new class serves FR-012 to FR-014.
- **VI**: at most three voice starts and two requests to a text model, within today's limits.
  During a failure, a request can cost a second one; after three failures, the broken model is
  skipped.
- **VII**: the alarm has a threshold, and the runbook names its owner and what to do. Tests check
  that no words of a call get into the log.
- **VIII**: two settings and one alarm, reversible, routine for `int`.
- **IX**: each task writes its tests first and names the existing ones that change.
- **X**: standard track. No change of trust, permissions or sensitive data.
- **XVII**: the list and the notice use existing accessible parts; browser tests cover the keyboard
  and 320 px.
- **XVIII**: which model answers can change. Nothing is due before approval or merge. Before the
  release, each case of the [quickstart](quickstart.md) is checked in Test Lab in `int`, with the
  results linked from the pull request.
- **XI, XIII, XIV**: approval comes before any code in this branch. Separate agents review the
  change, and a person merges it.
- The other principles aren't affected.

## Project Structure

The product files are in [Size](#size). New tests are in
`code/backend/tests/unit/test_model_health.py` and
`code/backend/tests/integration/test_model_failure.py`; the others go into the existing test files of
each part. Documentation: `docs/conversation-endpoints.md`, `docs/architecture.md`,
`docs/configuration-guide.md`, `docs/management-frontend.md` and `docs/runbooks/monitoring.md`.

## Rollback

Deploy the version before the change, management and runtime together. Keep the new reason in the
list of reasons (one line each in `records.py`, `record_client.py` and the records contract):
without it, the list of conversations shows an error while a record with this reason exists.
