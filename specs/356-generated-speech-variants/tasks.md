# Tasks: Console v2 · Datasets: generated speech and variants

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/speech.md)

Each task is one pushed commit with its tests first and its documents, and does nothing visible without the speech
model. There is no setup, and nothing shared to build first. Tests cover what can break, not each field or label.
Results go into the ledger history (`gates.py log`), never into this file.

## Phase 1: User Story 1 — Turn text cases into spoken ones (P1)

**Goal**: A job turns the text cases of a dataset into spoken ones. **Independent test**: start a job through the service with a fake model and play the new cases.

- [X] T001 [US1] Add the speech operation of [the contract](contracts/speech.md) to the runtime in `code/backend/src/caller_runtime/api/speech.py`, `services/speech.py`, `domain/speech.py` and `adapters/foundry_speech.py` beside those for judging, with its permit and wiring in `composition.py` and its route name in `metrics.py` (FR-005, FR-011, FR-013, FR-015)
  - Tests first in `code/backend/tests/contract/test_speech_endpoint.py` and `code/backend/tests/unit/test_speech.py`, with the new path in `code/backend/tests/contract/test_route_inventory.py`: the same words with other case and punctuation pass, other words are refused; the accent reaches the model only as data; no speech without the model, with a wrong or used permit, or while all conversation slots are taken; no text in the log.
  - Documents: the operation in `docs/conversation-endpoints.md`, what reaches the model and what stops misuse in `docs/security.md`.
  - Check: `ci.py check` and the backend tests of `ci.py test` pass (`docs/testing.md`).

- [ ] T002 [US1] Add the job for speech from text cases to the console, with `SpeechJob.id`, `SpeechJob.number`, `SpeechJob.recordType`, `SpeechJob.kind`, `SpeechJob.dataset`, `SpeechJob.voices`, `SpeechJob.accent`, `SpeechJob.total`, `SpeechJob.clips`, `SpeechJob.state`, `SpeechJob.reason` and `SpeechJob.settled` as in [data-model.md](data-model.md) (FR-001, FR-003 to FR-005, FR-007 to FR-013, FR-015)
  - The record in `code/management/management_app/models/evaluation_speech.py`; its start, change and audit in `adapters/evaluation_run_store.py`; the rules, the number of cases and minutes and the end of a job in `services/evaluation_speech.py`; one case per pass, after the runs, in `services/evaluation_runs.py`; deleting clips in `services/evaluation_clips.py`; the call in `adapters/speech_client.py`; the wiring in `composition.py`.
  - Tests first in `code/management/tests/integration/test_evaluation_speech.py`: all cases come in one version, also after somebody else saved; a wrong text is tried once more and then fails the job; cancel, failure and restart leave no version and no clip, also when the cancel comes while a case is spoken or meets the save, or the answer of the save is lost; a second start, a tester, a changed number and a missing model are refused; a waiting run goes before the next case, also while the job waits for capacity; no text or name in logs and audit records.
  - Documents: the job in the Evaluation Module diagram and text of `docs/architecture.md`; limits, expiry and clean-up in `docs/runbooks/evaluation.md`; stored voices and roles in `docs/security.md`.
  - Check: `ci.py check` and the management tests of `ci.py test` pass (`docs/testing.md`).

## Phase 2: User Story 2 — Make variants of spoken cases (P1)

**Goal**: The same job makes variants. **Independent test**: ask for three variants with two voices, two speeds and one noise, and compare the new cases with the announced number.

- [ ] T003 [US2] Add variants to the job, with `Case.variant`, `SpeechJob.speeds`, `SpeechJob.noises` and `SpeechJob.perCase` as in [data-model.md](data-model.md) (FR-002 to FR-004, FR-006)
  - The mark in `code/management/management_app/models/evaluation.py`, kept by the form in `state/datasets.py` and refused by `services/evaluation_import.py`; the choice of combinations, the names and the mixing of noise in `services/evaluation_speech.py`.
  - Tests first in `code/management/tests/unit/test_evaluation_speech.py`: combinations are spread evenly and never repeat, also not after an earlier job, a renamed original, or for two cases with the same content; more than possible is refused with the possible number; variants aren't the source of variants; a long name with a long accent keeps its differences; stored versions without the mark stay readable and unchanged; noise is audible in the clip and keeps its length.
  - Documents: the mark and the warning about older images in `docs/runbooks/evaluation.md`.
  - Check: `ci.py check` and the management tests of `ci.py test` pass (`docs/testing.md`).

## Phase 3: User Stories 3 and 4 — Follow, cancel, and see why it isn't available (P1, P2)

**Goal**: Editors do all of this on the Datasets page. **Independent test**: start, reload, cancel, and open the page as a tester and without the speech model.

- [ ] T004 [US4] Add the two buttons, the dialog, the progress and **Cancel** to the Datasets page in `code/management/management_app/pages/datasets.py`, `components/datasets_speech.py` and `state/datasets_speech.py`, as the plan's *The page* describes (FR-001 to FR-003, FR-007, FR-011, FR-012, FR-015)
  - Tests first in `code/management/tests/browser/test_datasets.py`: from both buttons to the new version, with the number shown before; too many variants or a case that is too long keeps **Start** off with a reason; progress after a reload, and cancel; both buttons off with a reason without the model; a tester sees the progress and can't start or cancel, also not by calling the event; keyboard and 320 pixels.
  - Documents: the page in `docs/management-frontend.md` with a link to the diagram, and in `docs/configuration-guide.md`; the first check with a real model in `docs/runbooks/platform.md`, next to switching the speech model on.
  - Attach a screenshot of the dialog and of the progress to the pull request. Merge `main`. Compare the files in `code/infra/environments/`: none names a speech model, and this branch doesn't change them. Log both with `gates.py log`.
  - Check: `ci.py check` and all of `ci.py test` pass (`docs/testing.md`).

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-003, FR-007, FR-011, FR-012, FR-015, SC-001, SC-002, SC-004 | T002, T004; FR-011 and FR-015 also T001 |
| FR-002, FR-004, FR-006 | T003; FR-002 also T004, FR-004 also T002 |
| FR-005, FR-013, SC-005 | T001, T002 |
| FR-008 to FR-010, SC-003 (User Story 3) | T002 |
| FR-014 | T001 to T004 |

The tasks run in this order, because each builds on the one before. None can run in parallel.
