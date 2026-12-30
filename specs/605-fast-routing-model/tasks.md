# Tasks: A fast model for Routing and Welcome, and quicker model requests

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/text-models.md)

Each task is one pushed commit with its tests first, and leaves every environment as it is. No task changes a file
below `code/infra/environments`, and none changes an instruction or `compose_instructions`. Results go into the ledger
history (`gates.py log`), never into this file. There is no setup and nothing shared to build first.

`<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py` (`docs/testing.md`).

## Phase 1: User Story 1 — Let an agent answer with the fast model (P1)

**Goal**: Editors choose "Thorough" or "Fast" for each agent, and its requests go to that model. **Independent test**: with a second deployment, set Routing to "Fast", publish, and compare the deployment of each request in voice and in text.

- [X] T001 [US1] Take the fast deployment from the setting `CALLER_TEXT_FAST_DEPLOYMENT` of [data-model.md](data-model.md#setting-of-the-runtime), and report it in the status as in [the contract](contracts/text-models.md#status) (FR-002, FR-004, FR-013)
  - Runtime, below `code/backend/src/caller_runtime/`: the setting in `settings.py`, handed over in `live.py` and `composition.py`; `fastText` in `api/status.py`; the optional fast deployment in `adapters/foundry_text.py`, which `ready` and `condense` never use. Without it, the adapter's `binding_hash` stays identical; a request to the fast deployment has a hash of its own.
  - Console: `code/management/management_app/adapters/runtime_status_client.py` accepts the optional entry in exactly this shape and has a method that says whether there is a fast model.
  - Documents: the entry in the status part of `docs/conversation-endpoints.md`, and the setting beside those of the voice deployment in `docs/configuration-guide.md`.
  - Tests first in `code/backend/tests/unit/test_live_settings.py`: with the setting, without it, and one table of the refused values. In `code/backend/tests/contract/test_status_endpoint.py`: the entry, and without the setting the same answer as today.
  - Tests first in `code/management/tests/contract/test_status_api.py`: both answers are accepted, and an entry with another shape is refused. In `code/tools/tests/test_application_settings_contract.py`: the runtime knows the setting, and Terraform doesn't yet.
  - Check: these files and `<ci> check` pass.
- [X] T002 [US1] Add the field of [data-model.md](data-model.md#the-choice-of-an-agent), `agent.model`, to the published configuration, and send each request to the model of its agent (FR-002, FR-008 to FR-013)
  - Configuration: `code/backend/src/caller_runtime/domain/configuration.py` and `domain/visibility.py` beside it; `models/configuration.py`, `services/configuration_publication.py`, `services/configuration_validation.py` and `api/configuration.py` below `code/management/management_app/`; `code/contracts/configuration.schema.json` and `code/contracts/README.md`. The schema version is the next free one on `main`, and only a version with the field gets it.
  - Runtime: the model of each agent in `services/conversation_agents.py`, and of the greeting and the goodbye in `services/conversation.py`, following *Which model a request uses* of [data-model.md](data-model.md#which-model-a-request-uses). Without a fast deployment, "Fast" uses the strong one.
  - Documents: the field and its version in `docs/configuration-guide.md`; the order of going back in `docs/runbooks/configuration.md`; the two text models in the diagram of *Speaking Model and Working Agents* in `docs/architecture.md`, with its text.
  - Tests first in the new `code/backend/tests/integration/test_text_models.py`, each in voice and in text: Routing on "Fast" and a specialist without a choice; greeting and goodbye; a published change reaches only new conversations; a draft with a choice, tested in the Test Lab, uses it; "Fast" without a fast deployment; no choice at all gives the requests and the recorded `binding_hash` of today, and a fast request records another one; a failed and a slow fast request end as with the strong model, and no request goes to the strong one instead; shortening, judge and simulated caller stay strong.
  - Tests first in `code/management/tests/integration/test_configuration_publication.py` and `code/management/tests/contract/test_runtime_configuration.py`: a version with "Fast" has the field and the new schema version, and the runtime reads it; a version without it keeps its bytes, version and hashes. In `code/management/tests/contract/test_configuration_api.py`: other values are refused, and people who can only test don't get the field.
  - Check: these files and `<ci> check` pass.
- [X] T003 [US1] Show the choice in Agent Studio, following `Flow:`, `Layout:`, `Reading order:` and `Accessible use:` of [plan.md](plan.md) (FR-006 to FR-009)
  - Console, below `code/management/management_app/`: the select and its sentence in `agent_fields` of `pages/agents.py`, and in `pages/studio_inspector/instructions.py`; the row, the suggestion and reading the status in the background in `state/configuration_editor.py`; the field in `edit_agent` of `state/editor_draft.py`, where "Thorough" removes it; "Model", "Fast" and "Thorough" in `services/revision_changes.py`.
  - Documents: the choice, the suggestion and when it's hidden in `docs/configuration-guide.md` and `docs/management-frontend.md`.
  - Tests first in the new `code/management/tests/unit/test_agent_model.py`: the suggestion for all four roles; "Thorough" for an agent without a choice; choosing "Fast" and back leaves the draft as it was; hidden without a fast model and with a failed status, while a stored choice stays; only people who may edit can change it. In `code/management/tests/unit/test_revision_changes.py`: the comparison in both directions. In `code/management/tests/integration/test_configuration_publication.py`: restoring a version keeps its choice.
  - Tests first in `code/management/tests/browser/test_configuration_editor.py` and `code/management/tests/browser/test_studio_inspector.py`: with a fast model, the choice works by keyboard, its sentence is its description, and the axe check and 320 px pass; without one, the page doesn't mention it.
  - Check: these files (`<ci> frontend` once before the browser tests) and `<ci> check` pass.

## Phase 2: User Story 2 — Add a fast model to an environment (P1)

**Goal**: The operator adds a second text model with one value and takes it out again. **Independent test**: plan with today's values and with a second model, and read the plan of taking it out.

- [ ] T004 [US2] Add the optional second text model to the environment file, with the fields of [data-model.md](data-model.md#app_environmentmodeltext_fast-the-second-text-model): `app_environment.model.text_fast.deployment`, `app_environment.model.text_fast.model`, `app_environment.model.text_fast.version`, `app_environment.model.text_fast.sku` and `app_environment.model.text_fast.capacity`. Follow *Environment file* and *Terraform* of [the contract](contracts/text-models.md#environment-file) (FR-001 to FR-003, FR-019)
  - Terraform: the deployment, last in the order, in `code/infra/terraform/modules/model-access/` (`main.tf`, `variables.tf`, `README.md`); the value, its rules and the setting in `code/infra/terraform/app_environment/` (`variables.tf`, `model_access.tf`, `container_apps.tf`).
  - Checks: the same rules in `code/tools/scripts/validate_environment.py`; the setting and the deployment in `code/tools/scripts/check_environment.py`.
  - Documents: a section *Fast text model* in `docs/runbooks/platform.md` with the value, the candidates, quota and cost, the platform review of #273 before the first step, updating both applications first, the check in the Test Lab, the comparison of SC-005 and Principle XVIII before a release, and going back; the names in `docs/runbooks/environment-bring-up.md`.
  - Tests first in `code/infra/terraform/modules/model-access/tests/model_access.tftest.hcl` and `code/infra/terraform/app_environment/tests/composition.tftest.hcl`: today's values give no new resource and no setting; a second model adds one deployment and one setting; each refusal.
  - Tests first in `code/tools/tests/`: the same refusals in `test_validate_environment.py`, each naming its value; a matching and a different setting and deployment in `test_check_environment.py`; in `test_application_settings_contract.py`, Terraform now knows the setting too.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check` (`docs/development-setup.md`), these pytest files and `<ci> check` pass, and `git diff origin/main -- code/infra/environments` is empty.
- [ ] T005 [US2] Accept that the fast text model is deleted once the file no longer names it, in `code/tools/scripts/terraform_delivery.py`, following *Protected delivery* of [the contract](contracts/text-models.md#protected-delivery) (FR-005)
  - Documents: the exception in `docs/runbooks/terraform-delivery.md`, and taking the model out in *Fast text model* of `docs/runbooks/platform.md`: first choose "Thorough" and publish, because running conversations can otherwise lose an answer.
  - Tests first in `code/tools/tests/test_terraform_delivery.py`, as one table: created; deleted with and without the value in the file; replaced in both orders; `text` deleted or replaced.
  - Check: this file and `<ci> check` pass.

## Phase 3: User Story 3 — Lose less time on each request (P2)

**Goal**: Requests use open connections, and the log says how long each took, whether it used an open connection and how much was reused. **Independent test**: five turns against a local server open one connection, and each request has one entry without content.

- [ ] T006 [US3] Keep the connections of a conversation open in `code/backend/src/caller_runtime/adapters/foundry_text.py`, following *Open connections* of [plan.md](plan.md) and *A connection* of [data-model.md](data-model.md#a-connection) (FR-014, FR-015, FR-017)
  - Runtime: one pool that the adapter owns and closes; a light client for each request on top of it; reading a finished stream to its end in the background, which counts neither as a running request nor for the end of the conversation; a wait of at most 50 ms for that end before the next request, as one constant.
  - Documents: how connections are used and closed, in *Speaking Model and Working Agents* of `docs/architecture.md`.
  - Tests first in the new `code/backend/tests/integration/test_model_connections.py`, against a local HTTP server that counts connections and requests: five turns open one connection, also with a change between both models; a request that starts while the last answer is still ending uses the same connection if the end comes within the 50 ms, and otherwise opens a second one after them, and both are used again; the greeting of a voice call uses the connection of the check before it, also with Welcome on "Fast", and the greeting of a text conversation opens the first one; a request that is cut before its answer or in the middle closes its connection and isn't sent again; a connection closed by the server is replaced; a stream that doesn't end is cut after one second and delays neither the answer nor the end of the conversation; two conversations never share a connection; each request has its own sign-in.
  - The existing tests of the limits, of cut requests and of the end of a conversation in `code/backend/tests/unit/test_conversation.py`, `code/backend/tests/unit/test_admission.py`, `code/backend/tests/integration/test_early_answer.py` and `code/backend/tests/contract/test_voice_endpoint.py` pass with unchanged expectations.
  - Check: these files and `<ci> check` pass.
- [ ] T007 [US3] Log each request of an agent as `test.model.request` with the fields of [the contract](contracts/text-models.md#log-entry), and keep the order of the instructions with a test (FR-011, FR-016, FR-018, FR-019)
  - Runtime, below `code/backend/src/caller_runtime/`: the event, its closed lists and whole numbers in `observability.py`; time, end, usage and whether a connection was opened from `adapters/foundry_text.py`; role, model and `first` from `services/conversation.py`.
  - Documents: the entry, what 0 reused tokens can mean, how to read `connection_reused` and decide about the 50 ms ([plan](plan.md#the-log-us3)), and how to compare the first with later requests, in *Handover, Delegation and History Events* of `docs/runbooks/monitoring.md`.
  - Tests first in `code/backend/tests/unit/test_observability.py`: each field with allowed and refused values, and no alert after a failure. In `code/backend/tests/integration/test_text_models.py`: one entry for each request of an agent, also greeting and goodbye, in voice and in text, with the exact reused number of the local answer; `strong_for_fast`; `connection_reused` as `false` for the first request on a local server and `true` for the next, with the wait included in the time; failed, slow and interrupted requests; no entry has a word of the conversation, an instruction, a deployment or an agent's identifier.
  - Tests first in `code/backend/tests/unit/test_agent_composition.py`: two requests of the same agent have identical instructions, which start with the platform rules and the global prompt, and the input of the earlier one is the exact beginning of the later one.
  - Merge `main` if one of the reasons in `.github/copilot-instructions.md` applies, then adapt the schema version and the order test to #613 and #634 if they are in it ([plan](plan.md#the-order-of-the-instructions-us3)), and run the commands of [quickstart.md](quickstart.md).
  - Check: the commands of [quickstart.md](quickstart.md) and `<ci> check` pass, and `git diff origin/main -- code/infra/environments` is empty.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-004 | T001 |
| FR-002, SC-001 | T001, T002, T004 |
| FR-010, FR-012, SC-002 | T002 |
| FR-013 | T001, T002 |
| FR-008, FR-009 | T002, T003 |
| FR-006, FR-007 | T003 |
| FR-001, FR-003 | T004 |
| FR-005 | T005 |
| FR-014, FR-015, FR-017, SC-003 | T006 |
| FR-011 | T002, T007 |
| FR-016, FR-018, SC-004, SC-006 | T007 |
| FR-019 | T001 to T005, T007 |
| SC-005 | Later, before a release. T004 describes it in the runbook |

The tasks run in this order. T002 needs the setting of T001, T003 needs the field of T002, T004 hands over the setting
of T001, T005 needs the address of T004, and T007 measures the requests of T002 and T006. None can run in parallel,
because they share files or build on each other. The first usable step is T001 to T004.
