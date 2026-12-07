---

description: "Task list for feature 008: Allegro Platform Hardening"
---

# Tasks: Allegro Platform Hardening

**Input**: Design documents from `specs/008-allegro-platform-hardening/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), contracts ([voice-session](contracts/voice-session.md), [test-authority](contracts/test-authority.md), [community-descriptions](contracts/community-descriptions.md), [observability](contracts/observability.md), [delivery](contracts/delivery.md)), [quickstart.md](quickstart.md)

**Tests**: Required. Constitution IX requires automated tests for every change, and the slot release and abrupt end are bug fixes that need regression tests. Within each phase, tests come first and must fail before the implementation.

**Paths**:

- Runtime: `code/backend/src/caller_runtime/`, tests in `code/backend/tests/`.
- Management: `code/management/management_app/`, tests in `code/management/tests/`.
- Tools: `code/tools/`. Infrastructure: `code/infra/`.

**Test commands**: see [quickstart.md](quickstart.md). After management tests, always run `git checkout -- code/management/reflex.lock`. Run tools scripts with `code/tools/.venv/Scripts/python.exe` when `uv run` hangs on the local mirror.

**Deployment order**: management before runtime. The relay must accept the new `ended` codes (T040) before a runtime sends them. The runtime is deployed with no test active, because authority 1.1.0 is unreadable for an older runtime. A rollback first deletes the authority item by hand, with no test active (runbook step in T027; Principle VIII in constitution 2.3.0, verified by T086; research R15).

**Delivery**: the code merges as one change, with its documentation tasks inside it (Constitution III). The repository rename (T107–T110) and the int model change (T094) follow the merge.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on incomplete tasks)
- **[Story]**: User story the task belongs to (US1–US7)

---

## Phase 1: Setup (branch and probes)

**Purpose**: Work on the feature branch and prepare the probes of [research.md](research.md#r13-probes).

- [X] T001 Create the branch `008-allegro-platform-hardening` from `main` (`git switch -c 008-allegro-platform-hardening`) and commit the spec, checklist, plan, research, data model, contracts and quickstart under `specs/008-allegro-platform-hardening/`.
- [X] T002 [P] Create `code/tools/scripts/probes/text_model_compat.py` (P1) on top of `code/tools/scripts/probes/common.py`. It sends 10 Responses calls to `CALLER_TEXT_DEPLOYMENT`, each with:
  - `reasoning.effort = "low"`, `store=false` and `max_output_tokens` 256;
  - one function tool and one SDK-style handoff tool;
  - a fixed synthetic prompt.

  It records acceptance, refusal code and first-token latency per call, and supports `--preview`.
- [X] T003 [P] Create `code/tools/scripts/probes/wait_feedback_timing.py` (P3) on top of `common.py`. It starts a `gpt-live-1` session with client delegation and the shipped voice instructions. Modes:
  - `--delays 5,15,25`: for each delay, sends the remark cues of `services/wait_feedback.py` on its timetable (first at 2.5 s, then every 10 s until the delay) as `session.commentary.append`, and records cue-to-first-output-audio latency and the output transcript of each remark.
  - `--languages en,de`: first appends a synthetic German turn so the conversation is German, then repeats `--delays`.
  - `--goodbye`: appends a synthetic two-sentence goodbye and then the fallback guidance of `services/session_end.py`, and records the time to the last output delta.

  It prints one JSON line per run (`probe`, `run`, `outcome`, `value`) and supports `--preview`. Transcripts are printed only as word counts and a hash. It imports the remark cues and the fallback guidance from the runtime, so it is finished after T036 and T063; only its skeleton and `--preview` are done in Setup.
- [X] T004 [P] Extend `code/tools/tests/test_probes.py` for T002 and T003:
  - `--preview` makes no network call;
  - output is closed JSON lines only, with no transcript text;
  - every prompt and cue is a module constant or imported from the runtime modules.

  The import assertions for T003 are added after T036 and T063.

**Checkpoint**: Branch and probe scripts ready.

---

## Phase 2: Foundational (Python version and authority 1.1.0)

**Purpose**: The Python move and the authority shape that US1 and US2 both build on.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T005 Move the applications to Python 3.15 (research R2), with no library upgrade yet (`uv lock` without `--upgrade`):
  - **`code/backend`, `code/management`, `code/e2e`**: in each `pyproject.toml`, `requires-python = ">=3.15,<3.16"`, ruff `target-version = "py315"`, mypy `python_version = "3.15"`; `.python-version` set to the latest 3.15 patch; each `uv.lock` relocked.
  - **`code/tools`**: `requires-python = ">=3.14,<3.15"`, `py314`, `3.14`, latest 3.14 patch, `uv.lock` relocked.
- [X] T006 Update `code/backend/Dockerfile` and `code/management/Dockerfile` to `python:3.15.<patch>-alpine<latest>` pinned by digest, and the Python version in `.github/workflows/release.yml` (`setup-python`) and any other workflow step that names 3.12. Update the expectations in `code/tools/tests/test_management_image.py` and `code/tools/scripts/test_images.py`.
- [X] T007 Probe P2: push the branch and run CI and the image builds of `.github/workflows/images.yml` (build only on a branch). For each application that fails on 3.15 because a compiled dependency has no cp315 musllinux wheel:
  1. revert that application and `code/e2e` to 3.14;
  2. record the package, the missing wheel and the revisit trigger under R14 in `specs/008-allegro-platform-hardening/research.md`, and in the dependency record written by T055.
- [X] T008 [P] Write failing tests in `code/backend/tests/unit/test_conversation_slot.py` (new) for the authority shape of [data-model.md](data-model.md#test-authority-runtime-cosmos-browser-test-authority-v1):
  - `schemaVersion` `"1.0.0"` and `"1.1.0"` load;
  - `owners` "At most 16 entries";
  - phase `closing` with `closing.reason` in `inactivity | time_limit | other`;
  - `closing.closeBy` "`startedAt < closeBy ≤ expiresAt`". For `inactivity`, "`closeBy ≤ idleExpiresAt + 15 s` at the moment closing began". For `time_limit`, "`closeBy = expiresAt − 1 s`". For `other`, "`closeBy ≤ min(expiresAt, authExpiresAt) − 1 s`";
  - `fencedAt` "required when `terminalFence` is true";
  - `terminalFence` stays true exactly in `ending` and `cleanup_pending`; `closing` is not terminal;
  - `CleanupEvidence` kind `released_unconfirmed` with `unconfirmed` "Not empty", values `live | model`, and `closure` null when `live` is unconfirmed.
- [X] T009 Implement the authority 1.1.0 shape in `code/backend/src/caller_runtime/domain/conversation.py` to pass T008. Writers write `"1.1.0"`. `lastUserAt` keeps its name; its docstring says it is the idle clock start (R8).
- [X] T010 Extend `verify_transition` in `code/backend/src/caller_runtime/adapters/admission_repository.py` for the new fields:
  - allowed transitions `active → closing`, `closing → ending`, plus the existing ones;
  - `fencedAt` is set exactly once on entering `ending`;
  - an owner may change only its own `owners` entry, except the pruning of entries older than 1 hour;
  - `released_unconfirmed` removal follows the same two-phase rule as other evidence.

  Add cases to `code/backend/tests/unit/test_admission.py`.

**Checkpoint**: All suites green on the new Python versions; the authority reads 1.0.0 and 1.1.0.

---

## Phase 3: User Story 1 - A failed test never blocks the next one (Priority: P1) 🎯 MVP

**Goal**: A slot of a failed voice or text test is released within 30 s of the failure, without operator action ([research R7](research.md#r7-releasing-the-slot-within-30-seconds-of-any-failure), [test-authority](contracts/test-authority.md)).

**Independent Test**: Inject each kind of failure into a voice and a text test, then start a new test with the same manager. It starts within 30 s and no operator acts.

### Tests for User Story 1

- [X] T011 [P] [US1] Write `code/backend/tests/integration/test_slot_release_failures.py` (new). It drives both modalities through the real admission service, an in-memory authority repository and a fake clock. One case per failure kind:
  - voice start fails;
  - Live connection lost or failing;
  - `session.closed` never arrives;
  - model call fails;
  - state store briefly unavailable;
  - browser disconnects, by close and by 10 s silence;
  - restart: the owner disappears and a new owner sweeps;
  - failure during cleanup.

  Each case asserts that the slot is gone within 30 s of the failure and that a new permit for the same manager is admitted. It also asserts that "Another test is active" (`manager_busy`) is never returned after the release (SC-001, SC-002).
- [X] T012 [P] [US1] Add to `code/backend/tests/unit/test_admission.py`:
  - `heartbeat` writes only its own `owners` entry and prunes entries older than 1 hour;
  - `fence_for_cleanup` sets `fencedAt`;
  - `release` accepts `released_unconfirmed` after local disposal;
  - writes from a released session fail with `session_stale`;
  - limits stay one slot per manager and 5 slots (FR-018).
- [X] T013 [P] [US1] Add to `code/backend/tests/unit/test_recovery.py`:
  - the sweep releases slots fenced ≥ 20 s ago;
  - it fences and releases slots whose owner heartbeat is ≥ 20 s old;
  - it never touches an unfenced slot whose owner was seen in the last 20 s (G5);
  - the manual recovery keeps the "fenced and expired 5 minutes" rule;
  - settlements use the `released-unconfirmed-` reference.
- [X] T014 [P] [US1] Add to `code/backend/tests/contract/test_gpt_live.py`:
  - ping interval 10 s, timeout 5 s;
  - `close()` waits at most 5 s for `session.closed`, then closes the socket and reports `live` as unconfirmed.

  Add to `code/backend/tests/contract/test_voice_endpoint.py`: 10 s without any client frame ends the voice test as a lost browser connection, and a page that streams capture audio or pings never hits it.
- [X] T015 [P] [US1] Add to `code/backend/tests/unit/test_observability.py`:
  - `test.slot` `released` with `failure` in `live_start, live_connection, live_unconfirmed, model, state_store, browser, restart, cleanup, other`, `unconfirmed` (bool), `by` in `close, sweep_fenced, sweep_owner`, and measurement `slot_release_seconds`;
  - `test.cleanup` reason `unconfirmed` with `unconfirmed` in `live, model, live+model`;
  - no content in any of them.
- [X] T016 [P] [US1] Write `code/backend/tests/load/test_slot_release_capacity.py` (new). It runs 5 concurrent voice sessions at the slot limit with injected failures of every kind, and asserts:
  - every slot is released within 30 s;
  - ETag conflicts are retried and counted;
  - no extra `capacity_unavailable` or `manager_busy` refusals (Constitution VI).

### Implementation for User Story 1

- [X] T017 [US1] In `code/backend/src/caller_runtime/services/admission.py`:
  - add `heartbeat(now)`;
  - set `fencedAt` in `fence_for_cleanup`;
  - accept `released_unconfirmed` evidence in `release`;
  - add `sweep(now)`: release slots fenced ≥ 20 s ago, and fence then release slots whose owner was not seen for ≥ 20 s. Reuse the recovery settlement rules.

  All writes stay ETag-conditioned with up to 4 attempts.
- [X] T018 [US1] In `code/backend/src/caller_runtime/recovery.py`, share the candidate and settlement rules with `admission.sweep`:
  - fenced ≥ 20 s;
  - owner stale ≥ 20 s;
  - settlement reference `released-unconfirmed-` for unconfirmed resources.

  Keep the 5-minute rule for the manual command only. Update the module docstring: the runtime now sweeps every 5 s, and a candidate found by the manual command is a defect. The docstring keeps "never creates or deletes the authority item"; a rollback deletes it by hand (T027).
- [X] T019 [US1] In `code/backend/src/caller_runtime/adapters/gpt_live.py`:
  - set `ping_interval=10` (timeout stays 5);
  - in `GptLiveSession.close`, wait at most 5 s for `session.closed` after `session.close`, then close the socket and return an unconfirmed result instead of raising.
- [X] T020 [US1] In `ConversationExecutor.close` (`code/backend/src/caller_runtime/services/conversation.py`), keep the 10 s deadline. When GPT-Live or a model attempt is unconfirmed at the deadline:
  1. cancel the model attempt locally;
  2. settle the unconfirmed attempts with a `released-unconfirmed-` reference;
  3. build `CleanupEvidence(kind="released_unconfirmed", unconfirmed=[...])`;
  4. release, instead of leaving the slot in `cleanup_pending`.

  Emit `test.cleanup` `unconfirmed`.
- [X] T021 [US1] In `code/backend/src/caller_runtime/composition.py`:
  - replace the 60 s `release_live_slots` loop with a 5 s `admission.sweep` loop (`RELEASE_SWEEP_SECONDS = 5`);
  - add a heartbeat task that writes every 10 s while this owner holds a slot;
  - keep the shutdown order (fence, close with 10 s), so a SIGTERM releases through T020.
- [X] T022 [US1] In `code/backend/src/caller_runtime/api/voice.py`, end the voice test as a lost browser connection after 10 s without any client frame (use `VoiceWire.client_at`). Map the failure to the `browser` category.
- [X] T023 [US1] In `code/backend/src/caller_runtime/services/text_conversation.py`, make sure every failure path fences before the shielded `close()`, so the text slot is released by T020, or by the sweep within 25 s.
- [X] T024 [US1] In `code/backend/src/caller_runtime/observability.py`, add `test.slot` with the closed sets of T015 and measurement `slot_release_seconds`, plus the `test.cleanup` reason `unconfirmed`. Emit `test.slot` from `close` (T020) and `sweep` (T017) with the failure category mapped from the ending error.
- [X] T025 [P] [US1] Management: after an `error` that ends a test, show "You can start a new test in a few seconds." under the error in `code/management/management_app/state/test_console.py` and `code/management/management_app/components/live_audio_js.py` (FR-017). Add the case to `code/management/tests/unit/test_test_console.py`.
- [X] T026 [P] [US1] Add the "slot release above 30 s" query alert of [observability.md](contracts/observability.md#alert-slot-release-above-30-s-sc-001) to `local.query_alerts` in `code/infra/terraform/modules/monitoring/main.tf`, with a test in `code/infra/terraform/modules/monitoring/tests/monitoring.tftest.hcl`.
- [X] T027 [P] [US1] Document the slot release in `docs/runbooks/scaling.md`:
  - the four mechanisms and the per-failure worst cases;
  - the slot state diagram from [data-model.md](data-model.md#slot-state);
  - manual recovery as a defect signal;
  - the manual rollback step of [test-authority.md](contracts/test-authority.md#rollback): its preconditions, the exact portal steps, the verification, and the owner (the platform owner). It notes that Principle VIII allows it from constitution 2.3.0 (T086). Also list it as an administrative step with its owner in `docs/runbooks/terraform-delivery.md`.

  Document `test.slot`, `test.cleanup` `unconfirmed` and the alert response (`#slow-slot-release`) in `docs/runbooks/monitoring.md`.

**Checkpoint**: US1 tests pass. A failed test frees its slot within 30 s.

---

## Phase 4: User Story 2 - The voice session says goodbye before the server ends it (Priority: P1)

**Goal**: On inactivity, the time limit or another server reason, the conversation moves to the Goodbye agent, the goodbye is spoken in full, and the session ends normally. Idle time counts only while the caller is expected to respond ([research R8, R9](research.md#r9-graceful-server-side-end-of-a-voice-session), [voice-session](contracts/voice-session.md)).

**Independent Test**: Stay silent until the idle limit, and in another test run close to the maximum duration. Both end with a complete goodbye and no error message.

### Tests for User Story 2

- [X] T028 [P] [US2] Write `code/backend/tests/unit/test_listening_state.py` (new) for `services/listening.py`:
  - busy while a delegation is in flight, output arrived in the last 0.5 s, playback is pending (`pending_bytes > 0`), or a greeting or goodbye is being produced;
  - busy → listening calls `renew_idle`; while busy, `renew_idle` runs every 10 s;
  - a 30 s wait plus a 10 s answer with a 30 s idle limit never reaches the idle limit.
- [X] T029 [P] [US2] Write `code/backend/tests/integration/test_voice_session_end.py` (new), with a scripted GPT-Live double and a fake clock:
  - the idle goodbye starts at the limit and ends within 15 s; `ended` `inactivity`;
  - the time-limit goodbye starts at `expiresAt` − 25 s and ends before `expiresAt`; `ended` `time_limit`;
  - the Goodbye agent's text is used when ready within 5 s, otherwise the fallback guidance;
  - `closeBy` reached → `goodbye` `not_delivered`;
  - an open delegation is cancelled at a time-limit closing and the goodbye note says the request could not be finished; a later answer is dropped;
  - caller audio is not forwarded while closing, and caller speech does not reset the idle clock;
  - `other`: the context limit and `authExpiresAt` − 25 s;
  - a broken GPT-Live connection and a restart end without a goodbye (FR-023, Q6);
  - delivered = output seen and playback drained for 0.5 s;
  - the goodbye's spoken transcript is in the shared history and relayed as assistant `transcript.delta` (FR-022).
- [X] T030 [P] [US2] Add to `code/backend/tests/unit/test_admission.py`:
  - `renew_idle` is refused outside `active`;
  - `begin_closing` only from `active` and with valid `closeBy`;
  - in `closing`, gates use `closeBy` and refuse new attempts except the goodbye's model attempt.
- [X] T031 [P] [US2] Add to `code/backend/tests/contract/test_voice_endpoint.py`: the `ended` `code` accepts exactly `stopped`, `inactivity`, `time_limit`, `ended_by_server`. Add to `code/backend/tests/unit/test_observability.py`: `test.session.end` with reasons `inactivity`, `time_limit`, `other`, `goodbye` in `delivered, fallback, not_delivered`, `cancelled_wait` (bool) and measurement `goodbye_seconds`, without content.
- [X] T032 [P] [US2] Add to `code/management/tests/integration/test_live_test_console.py` and `code/management/tests/unit/test_test_console.py`: the relay passes the four `ended` codes and closes the browser socket with 1000. Add to `code/management/tests/browser/test_test_page.py` the status rows:
  - "The call ended because there was no response.";
  - "The call reached its time limit and ended.";
  - "The call was ended by the service."

  Also assert that the goodbye appears as an assistant row before the status row (FR-022).

### Implementation for User Story 2

- [X] T033 [US2] In `code/backend/src/caller_runtime/services/admission.py`:
  - add `renew_idle(session, now)`: sets `lastUserAt = now`, refused in `closing`, `ending` and `cleanup_pending`;
  - add `begin_closing(session, reason, closeBy)` with the `closeBy` rules of T008;
  - make the deadline checks in `closing` use `closeBy` instead of `idleExpiresAt` and refuse every new attempt except the goodbye's model attempt.

  Text keeps `user_activity`.
- [X] T034 [US2] Create `code/backend/src/caller_runtime/services/listening.py` with the busy/listening state of T028. It is fed by delegation start and end, GPT-Live output deltas, `AudioFlow.pending_bytes`, and greeting and goodbye production. It calls `admission.renew_idle` on busy → listening and every 10 s while busy.
- [X] T035 [US2] Add `goodbye_text(reason, budget, cancelled_request)` to `code/backend/src/caller_runtime/services/conversation.py`:
  - it runs the Goodbye agent of the published configuration with the shared history, no tools, low effort and a 5 s budget;
  - the application note says: the reason; "say a short goodbye of at most two sentences"; and, when `cancelled_request`, that the request could not be finished in this call;
  - it records a quiet `lifecycle` handover to Goodbye in the shared history.
- [X] T036 [US2] Create `code/backend/src/caller_runtime/services/session_end.py`:
  - **triggers**: inactivity when the idle limit is reached while listening; `time_limit` at `expiresAt` − 25 s; `other` at `authExpiresAt` − 25 s or on `conversation_context_limit`;
  - **steps 1–9 of research R9**, with the fallback constant "End the call now: thank the caller and say goodbye in one short sentence, in the language of the conversation.";
  - **delivery check**: output seen and `pending_bytes == 0` for 0.5 s, bounded by `closeBy`;
  - **normal close**, then the `ended` code.

  It returns the server-side end record (`reason`, `startedAt`, `closeBy`, `goodbye`, `cancelledWait`).
- [X] T037 [US2] Wire the session end into `code/backend/src/caller_runtime/api/voice.py`:
  - feed `listening` from the voice and play tasks;
  - start `session_end` from the watcher instead of failing with `session_expired` while the GPT-Live connection works;
  - stop forwarding caller audio to GPT-Live in `closing`, while still crediting capture;
  - allow the four `ended` codes in `server_control`;
  - keep the error path for broken connections and shutdown.
- [X] T038 [US2] In `code/backend/src/caller_runtime/services/conversation.py`, route caller speech to `admission.renew_idle` for voice (keep `user_activity` for text) and refuse new delegations once `closing` begins.
- [X] T039 [US2] Add `test.session.end` (reasons `inactivity`, `time_limit`, `other`; fields `goodbye`, `cancelled_wait`; measurement `goodbye_seconds`; `failure` when not delivered) to `code/backend/src/caller_runtime/observability.py`, and emit it from `session_end.py`.
- [X] T040 [P] [US2] Management relay: accept and pass through the `ended` codes `inactivity`, `time_limit` and `ended_by_server` in `code/management/management_app/adapters/relay_frames.py` and `code/management/management_app/adapters/test_session_client.py`, and close the browser with 1000. Keep accepting an older runtime's frames.
- [X] T041 [P] [US2] Test page: in `code/management/management_app/components/live_audio_js.py`, change the rule "`ended` ⇔ `stopped`" to "`ended` ⇔ one of the four codes". Add the status rows of T032 through `code/management/management_app/state/test_console.py`.
- [X] T042 [P] [US2] Document in `docs/conversation-endpoints.md` the graceful server-side end with the Mermaid sequence from [voice-session.md](contracts/voice-session.md#server-side-end-sequence), the idle time rule and the `ended` codes (FR-030). Document the end status rows in `docs/management-frontend.md`.

**Checkpoint**: US2 tests pass. Server-side ends speak a goodbye; idle never fires during a wait or an answer.

---

## Phase 5: User Story 5 - Dependencies are current and known vulnerabilities are resolved (Priority: P1)

**Goal**: Every dependency is at its latest compatible version, every security finding is fixed or an approved exception, and the service behaves as before ([research R3, R4](research.md#r3-dependency-upgrades)).

**Independent Test**: Run the dependency and image audits and review the repository's findings. Nothing is left without a documented exception, and every check passes.

- [X] T043 [US5] Upgrade the Python dev tools to their latest versions (ruff, mypy 2.x, pytest) in `code/backend/pyproject.toml`, `code/management/pyproject.toml`, `code/tools/pyproject.toml` and `code/e2e/pyproject.toml`, and relock. Fix new lint and type findings without behavior changes; any rule change is recorded in `docs/library-decisions.md`.
- [X] T044 [US5] Upgrade the runtime libraries in `code/backend/pyproject.toml` and `uv.lock`: fastapi, openai, openai-agents, websockets 17, httpx, azure-identity, pydantic-settings and the rest to the latest. Adapt `adapters/gpt_live.py` (websockets client options) and any SDK API changes in `services/conversation_agents.py` and `adapters/foundry_text.py`. All backend suites pass unchanged.
- [X] T045 [US5] Upgrade Reflex to 0.11 in `code/management/pyproject.toml`, its frontend packages (`code/management/reflex.lock/bun.lock`), and the vite pin in `code/management/rxconfig.py`. Remove the pin if Reflex 0.11 pins a non-vulnerable vite; otherwise set it to the latest patched vite. Adapt the components and pages to API changes. All management suites, including the browser tests, pass.
- [X] T046 [US5] Upgrade mcp to 2.x, granian, markdown-it-py, websockets 17 and the remaining packages in `code/management/pyproject.toml` and `uv.lock`. Adapt `code/management/management_app/adapters/` to the mcp 2 and websockets 17 APIs (see "Management upstream `websockets` usage" in `docs/library-decisions.md`).
- [X] T047 [US5] Upgrade `code/tools` (pyyaml 6.0.4, types-*, httpx, websockets, cel-python) and `code/e2e` (httpx, pytest) to the latest, and relock both.
- [X] T048 [P] [US5] Update the images to the latest versions, pinned by digest: `ghcr.io/astral-sh/uv`, `python:3.15.<latest>-alpine<latest>` and `node:24.<latest>-alpine<latest>` in `code/backend/Dockerfile` and `code/management/Dockerfile`. Update the expectations in `code/tools/scripts/test_images.py` and `code/tools/tests/test_management_image.py`.
- [X] T049 [P] [US5] Update every action in `.github/workflows/*.yml` to its latest release, pinned by full SHA with a version comment: `actions/checkout`, `actions/setup-node`, `actions/setup-python`, `astral-sh/setup-uv`, `azure/login`. Set `node-version` in `.github/workflows/ci.yml` to the latest 24.x.
- [X] T050 [P] [US5] Update Terraform to the latest 1.17.x in every `required_version` under `code/infra/terraform/` and in the workflows. Update the providers to their latest versions, pinned exactly (`hashicorp/azurerm`, `Azure/azapi`, `hashicorp/tls`) in `versions.tf`, `providers.tf` and every `.terraform.lock.hcl`, with `terraform init -upgrade` per root and module. `verify_terraform.py prepare` and `check` pass, with no plan change other than provider defaults that are reviewed and recorded.
- [X] T051 [P] [US5] Update the Trivy image in `code/tools/scripts/audit_dependencies.py` to the latest version by digest, and adjust `code/tools/tests/test_static_checks.py`.
- [X] T052 [US5] Read the open code scanning and secret scanning alerts:
  - `gh api repos/marvinbuss/caller-ai/code-scanning/alerts?state=open`;
  - `gh api repos/marvinbuss/caller-ai/secret-scanning/alerts?state=open`;
  - Dependabot through GraphQL, as in research R4.

  Fix each one in code, or record it as an exception in `docs/security.md` with reason, risk, owner and review date. A leaked secret is revoked and rotated first, and the owner is told.
- [X] T053 [US5] Run `audit_dependencies.py --images`. Update `code/dependency-mirror-gaps.yaml`: remove the `minimatch` GHSA-g3hv-75wg-m249 gap if Reflex 0.11 resolves it; otherwise the owner renews it with a new date. Add an entry for every new finding without a fix, in the enforced schema. Critical and high findings need an approved, time-limited exception. *(Done: audits pass with the minimatch gap, renewed by the owner until 2026-12-07; no new finding. The image scan cannot run on the workstation, where containers cannot reach PyPI or npm; it runs in CI with T054.)*
- [X] T054 [US5] Run the full CI (`ci.py check`, browser tests, image builds, audits) after T043–T053. For each upgrade that fails or changes behavior and cannot be fixed without a behavior change, revert that package to its last working version. *(Local part done: `ci.py check`, all suites including the 117 browser tests, and the audits pass; no upgrade was reverted. The image builds and scan need the branch pushed.)* *(Done on 2026-12-01: every CI job passed on PR run 46542644858 and `main` run 46544629438 after removing the base image's `pip` (HIGH findings) and keeping the saved frontend lock; no upgrade was reverted.)*
- [X] T055 [US5] Write the dependency record: a new section "Versions kept below the latest" in `docs/library-decisions.md`, with columns Ecosystem, Package, Kept, Latest, Reason, Revisit. It covers every kept-back version, including Python 3.14 for `code/tools` (`google-re2` has no cp315 wheel) and any fallback from T007. Update the version lists in the same document.
- [X] T056 [US5] Add the section "Feature 008 security review" to `docs/security.md`: the date, the five sources, the findings fixed, the exceptions (with owner and review date) and the audit result. Update `docs/setup.md` for Python 3.15 and 3.14.

**Checkpoint**: SC-006 met. `uv tree --outdated` lists only packages in the record; the audits pass.

---

## Phase 6: User Story 3 - The caller knows the work is still in progress (Priority: P2)

**Goal**: During voice waits the caller hears a first remark within 5 s and varied remarks every 10 s. One sentence in the existing voice prompt asks the voice model to fill the pauses with a soft, wordless background sound; the P4 listening check (T099) decides whether it stays ([research R10, R11](research.md#r10-feedback-while-the-caller-waits), [voice-session](contracts/voice-session.md)).

**Independent Test**: Voice requests whose answers take 5, 15 and 25 s. A new varied remark every 10 s; no more than 5 s of silence with the waiting sound in use (10 s without it).

### Tests for User Story 3

- [X] T057 [P] [US3] Write `code/backend/tests/unit/test_wait_feedback.py` (new) with a fake clock:
  - the first remark at 2.5 s, then "every 10 s after the last remark or agent progress report"; an agent `still_working` report restarts the timer;
  - no remark while the caller speaks, or while GPT-Live speaks words (an output transcript delta in the last 0.5 s); output audio without a transcript, such as the waiting sound, does not delay a remark;
  - remark cues rotate, no cue repeats twice in a row, at most 10 remarks per wait;
  - end reasons `answer`, `failed`, `cancelled`, `budget`, `closing`; no remark after the end;
  - a wait answered before 2.5 s gets no remark;
  - cue texts are constants, ≤ 500 bytes, with no caller or model text.
- [X] T058 [P] [US3] Write `code/backend/tests/integration/test_voice_wait_feedback.py` (new) with a scripted GPT-Live double. During a wait, remarks are appended as `session.commentary.append` with the delegation id. They stop at the answer, are cancelled at a time-limit closing, and give way to the failure line when the work fails (FR-028).
- [X] T059 [P] [US3] Add to `code/backend/tests/unit/test_observability.py`: `test.wait` with `remarks` (0–10), measurements `wait_seconds` and `first_remark_seconds`, the end reasons, and no content.
- [X] T060 [P] [US3] Add to `code/backend/tests/contract/test_modality_defaults.py` and `code/management/tests/unit/test_default_prompts.py`: the shipped voice instructions (the GPT-Live prompt) contain the waiting-sound sentence of [research R11](research.md#r11-waiting-sound-in-the-voice-prompt), byte-equal between runtime and management. *(Corrected during implementation: the voice platform rules go to the text agents, not to GPT-Live.)*

### Implementation for User Story 3

- [X] T061 [US3] Add the waiting-sound sentence of [research R11](research.md#r11-waiting-sound-in-the-voice-prompt) to the shipped voice instructions (`VOICE_INSTRUCTIONS`) in `code/backend/src/caller_runtime/services/modality_defaults.py`. No setting and no other code for the sound (FR-027).
- [X] T062 [P] [US3] Add the same sentence, byte-equal, to the default voice instructions in `code/management/management_app/services/default_prompts.py`.
- [X] T063 [US3] Create `code/backend/src/caller_runtime/services/wait_feedback.py`:
  - the `WaitFeedback` scheduler of T057, one per open delegation;
  - "speaking words" for GPT-Live = an output transcript delta in the last 0.5 s; output audio without a transcript never delays a remark;
  - the closed remark cue list (one short sentence, the conversation's language, wording different from earlier remarks, no results or promises);
  - remarks sent as `session.commentary.append` with the delegation id;
  - `cancel(reason)` for session closing.
- [X] T064 [US3] Integrate `WaitFeedback` in `code/backend/src/caller_runtime/services/conversation.py`:
  - start it at `session.delegation.created`;
  - feed it agent `still_working` reports, caller speech and the first answer output;
  - end it on failure, cancellation and the 30 s budget, keeping the existing failure line (FR-028).
- [X] T065 [US3] In `code/backend/src/caller_runtime/services/session_end.py`, cancel an open `WaitFeedback` with reason `closing` when a time-limit closing begins.
- [X] T066 [US3] Add `test.wait` to `code/backend/src/caller_runtime/observability.py` and emit it from `wait_feedback.py`:
  - end reasons as the reason;
  - field `remarks`;
  - measurements `wait_seconds` and `first_remark_seconds`;
  - `failure` for `failed` and `budget`.
- [X] T067 [P] [US3] Document the waiting-sound sentence in `docs/configuration-guide.md`: what it does, that it is the only source of the sound, and that editors who replace the voice instructions decide whether to keep it.
- [X] T068 [P] [US3] Document waits in `docs/conversation-endpoints.md`: the Mermaid wait sequence from [voice-session.md](contracts/voice-session.md#wait-sequence), the remark schedule, and the waiting sound as a voice prompt instruction.
- [X] T069 [P] [US3] Document `test.wait` and its query in `docs/runbooks/monitoring.md`.

**Checkpoint**: US3 tests pass. Waits give spoken remarks, and the voice prompt asks for the waiting sound. Whether the sentence stays is decided by P4 (T099).

---

## Phase 7: User Story 4 - Text agents use the newer text model (Priority: P2)

**Goal**: Every text model use runs on GPT 6.2-sol with the reasoning settings unchanged ([research R1](research.md#r1-text-model-gpt-62-sol), [delivery](contracts/delivery.md#text-model-int-environment-file)).

**Independent Test**: After the upgrade, the feature 007 acceptance set A1–A9 by voice and by text on int passes as before, on `gpt-6.2-sol`, with the reasoning setting unchanged.

- [X] T070 [P] [US4] Update the fixtures in `code/infra/terraform/modules/model-access/tests/model_access.tftest.hcl` and `code/infra/terraform/app_environment/tests/composition.tftest.hcl` to `gpt-6.2-sol`, `2026-11-17`, `DataZoneStandard`, 50, and add a run that keeps the rollback values (`gpt-6.1-sol`, `2026-09-29`, `GlobalStandard`, 50) valid. Update `code/backend/tests/unit/test_live_settings.py` and `code/tools/tests/test_probes.py` to accept `gpt-6.2-sol`.
- [X] T071 [US4] Set `app_environment.model.text` in `code/infra/environments/int/int.tfvars.json` to `{ "deployment": "gpt-6.2-sol", "model": "gpt-6.2-sol", "version": "2026-11-17", "sku": "DataZoneStandard", "capacity": 50 }`. Leave the reasoning setting and the output limits as they are (FR-002). `validate_environment.py` and `verify_terraform.py check` pass.
- [X] T072 [P] [US4] Document in `docs/runbooks/platform.md`:
  - the text model `gpt-6.2-sol` with DataZoneStandard and why (the GlobalStandard quota is used by `ais-axzl2jktdnrbe`);
  - the deprecation date 2027-11-17;
  - "Switching the text model back", with the rollback values and the rerun of the infrastructure deployment.

**Checkpoint**: Model change ready for the int apply (T094).

---

## Phase 8: User Story 6 - The product is called Allegro (Priority: P3)

**Goal**: "Allegro" everywhere the product name is display text, and the repository is renamed to `allegro` with everything still working ([research R5](research.md#r5-product-name-and-repository-rename), [delivery](contracts/delivery.md)).

**Independent Test**: Open every management page and read the documentation: "Allegro" everywhere, "Caller AI" nowhere. Checks, image publication and an int deployment work from the renamed repository.

### Tests for User Story 6

- [X] T073 [P] [US6] Add to `code/management/tests/browser/test_frame.py` and `code/management/tests/unit/test_frame_components.py`: the header, logo alt text, aria label, every page title (`… | Allegro`) and the sign-in page show "Allegro" and never "Caller AI".
- [X] T074 [P] [US6] Create `code/tools/scripts/check_product_name.py`. It fails when the old product name (case-insensitive) appears in a tracked file outside `specs/` and `docs/acceptance/`. The checker and its tests build the name from parts (for example `"Caller" + " AI"`), so they never contain it literally and need no exclusion. Add it to `ci.py check` in `code/tools/scripts/ci.py`, with tests in `code/tools/tests/test_static_checks.py` (SC-007).
- [X] T075 [P] [US6] Add to `code/tools/tests/test_terraform_delivery.py`:
  - `GITHUB_REPOSITORY_ID == "1430241032"` is required;
  - API URLs are built from `GITHUB_REPOSITORY` for both `marvinbuss/caller-ai` and `marvinbuss/allegro`;
  - an invalid repository value is refused.
- [X] T076 [P] [US6] Write `code/infra/scripts/identity/tests/Set-DeploymentFederation.Tests.ps1` (new) with the existing `FakeAz.ps1`:
  - preview changes nothing;
  - adding an identical credential and removing a missing one are no-ops;
  - a same-named credential with another subject stops with exit code 1;
  - the subject is exactly `repo:<owner/name>:environment:<environment>`, with issuer `https://token.actions.githubusercontent.com` and audience `api://AzureADTokenExchange`.

  Register it in `code/tools/scripts/run_pester.py` and `code/tools/tests/test_run_pester.py`.

### Implementation for User Story 6

- [X] T077 [P] [US6] Change the management display text to "Allegro":
  - the header text and aria label in `code/management/management_app/components/frame.py`;
  - the page titles in `code/management/management_app/management_app.py`;
  - the logo alt text, sign-in sentence and docstring in `code/management/management_app/pages/login.py`;
  - the API title `Allegro Management` in `code/management/management_app/health.py`.
- [X] T078 [P] [US6] Change the wordmark in `code/management/assets/caller-ai-logo.svg` to one word "Allegro" in the current two-tone style, and the `<title>` of both `caller-ai-logo.svg` and `caller-ai-mark.svg`. Keep the file names (FR-011).
- [X] T079 [P] [US6] Change the runtime and contract display text:
  - `title="Allegro Runtime"` in `code/backend/src/caller_runtime/main.py`;
  - the module docstring in `code/backend/src/caller_runtime/__init__.py`;
  - the title `Allegro Foundation Health Contract` in `code/contracts/foundation.openapi.json`;
  - the descriptions in `code/backend/pyproject.toml` and `code/tools/pyproject.toml`.

  Update any contract test that compares the titles (`code/backend/tests/contract/test_health.py`, `code/management/tests/`).
- [X] T080 [US6] Replace the repository-name guards with `github.repository_id == '1430241032'` in `.github/workflows/images.yml` and `.github/workflows/terraform-deploy.yml`. Keep `IMAGE: ghcr.io/marvinbuss/caller-ai/${{ matrix.image }}`.
- [X] T081 [US6] In `code/tools/scripts/terraform_delivery.py`:
  - check `GITHUB_REPOSITORY_ID == "1430241032"`;
  - build the branch-protection and environment API URLs from `GITHUB_REPOSITORY`, validated against `^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$`.

  T075 passes.
- [X] T082 [US6] Create `code/infra/scripts/identity/Set-DeploymentFederation.ps1` per [delivery.md](contracts/delivery.md#set-deploymentfederationps1-administrative-script-constitution-viii):
  - parameters `-ApplicationId`, `-Repository`, `-Environment`, `-Remove`, `-Apply` (without `-Apply` it only previews);
  - credential name `github-<name>-<environment>`; idempotent; one Graph call per run;
  - it states the required rights and prints the result.

  T076 passes.
- [X] T083 [US6] Set `runbook_url` in `code/infra/environments/int/int.tfvars.json` to `https://github.com/marvinbuss/allegro/blob/main/docs/runbooks/monitoring.md`. *(The environment validator's secret heuristic flagged the address as a long encoded value; https addresses are now checked part by part, with a test.)*
- [X] T084 [P] [US6] Replace "Caller AI" with "Allegro" in `README.md`, `docs/environments.md`, `docs/repository-layout.md`, `docs/architecture.md` and `docs/management-frontend.md`. Replace `github.com/marvinbuss/caller-ai` links with `github.com/marvinbuss/allegro` in `docs/` outside `docs/acceptance/` and in `README.md`. Leave `docs/acceptance/` and `specs/` unchanged (FR-008).
- [X] T085 [P] [US6] Update the runbooks for the rename:
  - `docs/runbooks/terraform-delivery.md`: repository ID guards; the federated credential subject for `marvinbuss/allegro`; a new section "Renaming the repository" with the six steps of [delivery.md](contracts/delivery.md#rename-steps-runbook-docsrunbooksterraform-deliverymd-renaming-the-repository);
  - `docs/runbooks/environment-bring-up.md`: the subject and the script, with its owner;
  - `docs/runbooks/image-publishing.md` and `docs/containers.md`: image paths unchanged after the rename;
  - `docs/runbooks/platform-security.md`: the federated credential;
  - `docs/setup.md`: `git remote set-url origin https://github.com/marvinbuss/allegro.git`.
- [X] T086 [US6] Verify that constitution 2.3.0 is adopted in `.specify/memory/constitution.md` before the merge. It is adopted separately with `/speckit-constitution` and maintainer approval, before implementation starts. Check that it contains:
  - "Allegro" in the title and the architecture section;
  - the Principle VIII paragraph: "A one-time manual data-plane step during a rollback, such as deleting a stored item that an earlier release cannot read, MAY be performed by an operator when the rollback runbook documents its preconditions, exact steps, verification and owner.";
  - version 2.3.0 (MINOR) and its last-amended date;
  - no occurrence of the old name, including in the Sync Impact Report, so that T074 passes.

  If it is not adopted, the feature does not merge (plan, Principle VIII).

**Checkpoint**: US6 code ready. The rename itself runs after the merge (T107–T110).

---

## Phase 9: User Story 7 - Every community has a description (Priority: P3)

**Goal**: Blank community descriptions are refused on save and publish, and Routing and the voice assistant always use the description ([research R6](research.md#r6-required-community-descriptions), [community-descriptions](contracts/community-descriptions.md)).

**Independent Test**: Saving or publishing a configuration with an empty or blank description is refused, naming the community; complete configurations publish as before.

### Tests for User Story 7

- [X] T087 [P] [US7] Add to `code/management/tests/contract/test_configuration_api.py`: save and publish refuse empty or only-whitespace `routingDescription` with `community_description_required` and the message `Community "<name>" needs a description.`, one per community. Complete configurations publish as before (SC-008). *(The API refusal carries only the path, code and rule, like every refusal; the editor builds the message from its draft.)*
- [X] T088 [P] [US7] Add to `code/management/tests/browser/test_configuration_editor.py`: the field label "Description (required)", `aria-required="true"`, and the error under the field.
- [X] T089 [P] [US7] Add to `code/backend/tests/unit/test_delegation_update.py` that the description is always used and the name fallback is gone. Add to `code/backend/tests/unit/test_configuration_cache.py` that a stored revision with a blank description still loads (FR-014).

### Implementation for User Story 7

- [X] T090 [US7] Add the rule `community_description_required` to `code/management/management_app/services/configuration_validation.py`, for save and publish: blank after trimming fails, with the message naming each community. *(Applied with `validate(..., publishing=True)` only, so reading a stored revision with a blank description still works.)*
- [X] T091 [P] [US7] Label the field "Description (required)" with `aria-required="true"` in `code/management/management_app/pages/communities.py`.
- [X] T092 [P] [US7] Remove the `or community["name"]` fallback in `code/backend/src/caller_runtime/services/delegation_update.py`. Add `"minLength": 1, "pattern": "\\S"` to `routingDescription` in `code/contracts/configuration.schema.json`. Leave the runtime domain model accepting any string. *(The management model carries them as schema-only metadata, because the contract test compares the schema with the model.)*
- [X] T093 [P] [US7] Document the required description in `docs/configuration-guide.md` and `docs/runbooks/communities.md`.

**Checkpoint**: US7 tests pass.

---

## Phase 10: Polish, rollout and acceptance

**Purpose**: Cross-cutting checks, deployment, probes, acceptance on int and the rename.

- [X] T094 With owner approval, merge and deploy (state account public access re-enabled right before the apply):
  1. before the runtime deployment, open each community of the published int configuration in the editor and confirm none has a blank description;
  2. management first, then the runtime with no test active, with the model change of T071 in the same infrastructure apply;
  3. run P1 (T002) in the int runtime container. If a call is refused, roll back with the values in `docs/runbooks/platform.md`.

  Record P1 under R14 in `specs/008-allegro-platform-hardening/research.md`.
- [X] T095 Extend `code/backend/tests/load/test_slot_release_capacity.py` with waits and goodbyes in the 5 concurrent sessions (remarks, `closing`). Assert no extra refusals and all slots released (Constitution VI).
- [X] T096 [P] Update `docs/architecture.md` with the slot lifecycle and the server-side end in the overview diagram, and `docs/capacity.md` with the authority write rate (heartbeats, idle renewals) and the remark and goodbye model use.
- [X] T097 Run the full checks from [quickstart.md](quickstart.md#2-automated-tests-ci): backend, management (then `git checkout -- code/management/reflex.lock`), tools, `ci.py check`, `verify_docs.py` and `audit_dependencies.py --images`. Fix anything red. *(Local part done on 2026-11-30: backend 1077, management 1161 plus 118 browser tests, tools 541, `ci.py check`, `verify_docs.py` (136 documents, 75 diagrams) and the Python and frontend audits pass. The image audit needs the branch pushed: containers on the workstation cannot reach PyPI or npm.)* *(Done on 2026-12-01: `audit_dependencies.py --images` passed in CI. Three red items were fixed: the base image's `pip` (HIGH findings), Reflex's npm fallback rewriting the saved frontend lock on Windows, and a timing race in a voice contract test.)*
- [X] T098 Run P3 (T003) on int and record it under R14. If the first remark starts later than 5 s, move the first cue from 2.5 s to 1.5 s in `services/wait_feedback.py` and rerun. If the goodbye takes longer than 15 s, shorten the goodbye note in `services/conversation.py`. *(Done on 2026-12-01: first remark at 3.0 to 3.2 s in 6 of 6 waits, goodbye within 4.5 s; no change needed. The first run's timings were invalid because the probe timed speech by audio; PR #80 times it by the transcript.)*
- [X] T099 P4, the listening check of the waiting sound (manual, int, loudspeakers): five waits of about 25 s, in English and German, speaking over the sound in two of them. The waiting-sound sentence stays only if:
  - the sound is soft and wordless in 5 of 5 waits;
  - no sound text appears in the transcript;
  - it stops within about 1 s when the answer starts and when the caller speaks;
  - no caller transcript appears while the caller is silent.

  Otherwise:
  - remove the sentence from `services/modality_defaults.py` and `services/default_prompts.py` and their tests (T060–T062);
  - update `docs/configuration-guide.md` and `docs/conversation-endpoints.md` to say the sound is not available;
  - add a note under FR-026 in `specs/008-allegro-platform-hardening/spec.md`.

  Record the result under R14.

  *(Done on 2026-12-05: failed, the sentence was removed. The first sentence gave no audible sound; the more specific one of T112 stopped GPT-Live from hearing the caller. Removed from both prompt files, tests now guard its absence, docs say there is no waiting sound, FR-026 outcome note, R11 and R14 updated.)*
- [X] T100 Acceptance on int, failure release (SC-001, SC-002): voice and text, each with a closed tab, 20 s network loss, and a runtime revision restart. A new test starts within 30 s in 6 of 6 runs. Record `slot_release_seconds` from the SC-001 query. Run the slow-slot-release alert query over these runs and record its result (alert delivery evidence, Constitution VII). *(Done on 2026-12-07, 10:33 to 10:41 UTC: a new test started within 30 s in 6 of 6 runs, never refused. Closed tab and network loss ended as clean stops through the management relay; the restarts released their slots in 0.86 s (voice, category `browser`) and under 0.001 s (text, `restart`). The slow-slot-release alert query returned 0 over these runs.)*
- [X] T101 Acceptance on int, server-side ends (SC-003):
  - idle goodbye with idle limit 30 s;
  - time-limit goodbye;
  - a slow request at the end, with the "could not finish" goodbye;
  - no goodbye during a wait or an answer.

  Record `test.session.end`.

  *(Done on 2026-12-07 with an owner waiver. The third attempt (18:56 to 18:57 UTC, images `sha-3d585e3a…`, after T113 and T114) passed the idle goodbye: `inactivity`, goodbye `delivered` in 7.0 s, no goodbye during the wait before it. The owner waived the time-limit goodbye and the slow request at the end, because a manual 10-minute call is too tedious; they are covered by `test_the_time_limit_goodbye_cancels_the_open_request_and_drops_its_answer` and are left to an automated voice caller in a later feature. Recorded in the acceptance record.)*
- [X] T102 Acceptance on int, waits (SC-004):
  - three long requests, one in German;
  - remarks within 5 s and every 10 s;
  - no more than 5 s of silence with the waiting sound kept, 10 s without it.

  Record `test.wait`. *(Done on 2026-12-07, 01:01 to 01:04 UTC, without the waiting sound (T099): waits of 11.4, 2.9 and 3.2 s, first remark at 2.5 s in each, every answer spoken, German remarks and answer in German. No wait reached 12.5 s; the 10 s repeat is covered by P3.)*
- [X] T103 Acceptance on int, model (SC-005): the feature 007 acceptance set A1–A9 by voice and by text. Every scenario that passed in feature 007 passes, with no `work_deadline_exceeded`. Record it in `docs/acceptance/` as feature 007 did. *(Done on 2026-12-07, 02:30 to 10:30 UTC: 16 of 16 runs (A6 waived as in feature 007) reached the expected destination, quietly, with no `work_deadline_exceeded`; recorded in the acceptance record of T105.)*
- [X] T104 Acceptance, descriptions and name (SC-007, SC-008):
  - clear a description in the editor and try to publish (refused, naming the community);
  - open every management page and the sign-in page ("Allegro");
  - `check_product_name.py` passes.
- [X] T105 [P] Write the acceptance record `docs/acceptance/allegro-platform-hardening.md` with the results of T094 and T098–T104, and the evidence queries of [observability.md](contracts/observability.md#queries-for-the-success-criteria). For the new alert, cite the alert query result of T100 and the earlier delivery evidence of the existing action group (Constitution VII).
- [X] T106 Fill R14 (probe results) in `specs/008-allegro-platform-hardening/research.md`. Set the spec status to Implemented in `specs/008-allegro-platform-hardening/spec.md` once T100–T104 pass.
- [X] T107 Owner, after the merge: `code/infra/scripts/identity/Set-DeploymentFederation.ps1 -IdentityName <deployment identity> -ResourceGroup <its resource group> -Repository marvinbuss/allegro -OwnerId 34542414 -RepositoryId 1430241032 -Environment int`, first as a preview, then with `-Apply`. *(Done on 2026-12-01 with owner approval: `marvinbuss-allegro-environment-int` created on the deployment managed identity, subject `repo:marvinbuss@34542414/allegro@1430241032:environment:int`.)*
- [X] T108 Owner: rename the repository to `allegro` in the GitHub settings. *(Done on 2026-12-01 with `gh repo rename allegro`; repository ID 1430241032 and owner ID 34542414 unchanged; the old address redirects.)*
- [X] T109 Verify after the rename (SC-007):
  - CI runs on `main`;
  - `images.yml` publishes to `ghcr.io/marvinbuss/caller-ai/runtime` and `/management` (`verify_published_images.py` passes);
  - `terraform-deploy` plans and applies on int (state account public access re-enabled right before);
  - an alert's runbook link opens.

  Record it in the acceptance record of T105.

  *(Done on 2026-12-01, recorded under R14 until T105 is written: Foundation CI run 46693860390 and Publish Images run 46693860517 on `main` (`7528faf`) passed, and both images pull anonymously; Terraform App Environment run 46694841728 signed in with `repo:marvinbuss@34542414/allegro@1430241032:environment:int`, planned, applied and passed the environment check; the runbook link `https://github.com/marvinbuss/allegro/blob/main/docs/runbooks/monitoring.md` opens.)*
- [X] T110 Owner: remove the old subject with `Set-DeploymentFederation.ps1 -IdentityName <deployment identity> -ResourceGroup <its resource group> -Repository marvinbuss/caller-ai -OwnerId 34542414 -RepositoryId 1430241032 -Environment int -Remove -Apply`. Everyone runs `git remote set-url origin https://github.com/marvinbuss/allegro.git`. *(Done on 2026-12-01 with owner approval: `marvinbuss-caller-ai-environment-int` removed. The owner keeps the hand-made `github-caller-ai-int`, which the workflows do not use.)*
- [X] T111 [US3] Found in the first T099/T102 attempt on int (2026-12-03): an answer appended 0.34 s after a remark cue was never spoken, and GPT-Live kept saying it was still checking. Hold the answer in `ConversationExecutor._speak` until a remark sent before it has been spoken (`services/conversation.py`, `WaitFeedback.remarked_at` in `services/wait_feedback.py`), with a unit test and an integration test in `tests/integration/test_voice_wait_feedback.py` that fails without the hold. Record it in research R10 and `docs/conversation-endpoints.md`.
- [X] T112 [US3] Requester, after the first P4 attempt heard no waiting sound (2026-12-03): make the waiting-sound sentence more specific in `services/modality_defaults.py` and management `services/default_prompts.py`, their tests, `docs/configuration-guide.md`, `docs/conversation-endpoints.md` and research R11, then repeat T099.
- [X] T113 [US2] Found in T101 on int (2026-12-07): no idle goodbye ever came, because GPT-Live streams silent output audio for the whole call (probe in the int runtime container: 10 deltas per second, sample peaks 0 to 34). In `api/voice.py`, only audible output (a sample of at least 256) feeds the listening state, the greeting timing and goodbye delivery, and only audible unplayed bytes keep the call busy. Integration test `test_gpt_live_streaming_silence_does_not_keep_the_call_busy` (fails without the change), unit test of the audible accounting, test doubles' speech audio made audible; research R8 and `docs/conversation-endpoints.md` updated; then repeat T101.
- [X] T114 [US2] Found in the second T101 attempt on int (2026-12-07): the idle goodbye was due 1 s before the idle limit, when the admission gates already refuse under int's 1 s clock skew, so the next caller audio frame ended the call (`session_expired`, `live_unavailable`) without a goodbye. `INACTIVITY_LEAD` in `services/session_end.py` is now 3 s. Integration test `test_the_idle_goodbye_starts_before_the_gates_refuse_with_a_clock_skew` (skew 1 s; fails without the change), `test_due_names_the_reason_the_service_ends_a_call` updated; `docs/conversation-endpoints.md` and research R9/R14 updated; then repeat T101.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none. T003 and T004 are started here and finished after T036 and T063, whose texts they import.
- **Foundational (Phase 2)**: after Setup; blocks all stories. T007 (P2) can send applications back to 3.14 before story work starts.
- **US1 (Phase 3)**: after Phase 2.
- **US2 (Phase 4)**: after Phase 2. It uses `release` from US1 for the normal close, but its tests run against the existing release path, so it can proceed in parallel with US1. Both edit `services/admission.py`, `api/voice.py` and `observability.py`: serialize those edits.
- **US5 (Phase 5)**: after Phase 2. It is best done after US1 and US2 merge locally, so the upgrades are verified against the new code; T054 runs every suite.
- **US3 (Phase 6)**: after Phase 2. T065 integrates with `session_end.py` (US2) for the `closing` cancellation; without US2, that one hook is skipped. The waiting sound is decided by P4 (T099) after the deployment.
- **US4 (Phase 7)**: independent; the apply happens in T094.
- **US6 (Phase 8)**: independent; the rename (T107–T110) happens after the merge.
- **US7 (Phase 9)**: independent.
- **Polish (Phase 10)**: after all stories. T094 needs T040 and T041 deployed in management first.

### User Story Dependencies

- **US1 (P1)**: none beyond Foundational. MVP.
- **US2 (P1)**: Foundational; integrates with US1's release.
- **US5 (P1)**: Foundational; verifies everything else.
- **US3 (P2)**: Foundational; one hook into US2.
- **US4 (P2)**, **US6 (P3)**, **US7 (P3)**: independent.

### Within Each User Story

- Tests first; they must fail before the implementation.
- Domain before services, services before endpoints, runtime before management for producers, management before runtime for deployment.

## Parallel Opportunities

- Phase 1: T002, T003 and T004 in parallel.
- Phase 2: T008 in parallel with T005–T007.
- US1: tests T011–T016 in parallel; T025, T026 and T027 in parallel with the runtime work.
- US2: tests T028–T032 in parallel; T040, T041 and T042 in parallel with the runtime work.
- US5: T048, T049, T050 and T051 in parallel after T043–T047.
- US3: tests T057–T060 in parallel; T062, T067, T068 and T069 in parallel with the runtime work.
- US4, US6 and US7 can run in parallel with each other and with US3.

### Parallel Example: User Story 1

```text
Task: "T011 Write tests/integration/test_slot_release_failures.py"
Task: "T012 Add heartbeat/fencedAt/released_unconfirmed cases to tests/unit/test_admission.py"
Task: "T013 Add sweep cases to tests/unit/test_recovery.py"
Task: "T014 Add ping, close-confirmation and client-silence cases to tests/contract/"
Task: "T015 Add test.slot cases to tests/unit/test_observability.py"
Task: "T016 Write tests/load/test_slot_release_capacity.py"
```

### Parallel Example: User Story 6

```text
Task: "T077 Management display text"
Task: "T078 Logo and mark SVG text"
Task: "T079 Runtime and contract titles"
Task: "T084 Docs product name and links"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 and Phase 2 (including P2).
2. Phase 3 (US1): slots are released within 30 s.
3. **STOP and VALIDATE**: T011 and T016 pass. This alone removes the most frequent blocker of the feature 007 acceptance runs.

### Incremental Delivery

1. US1 → US2 → US5 (all P1).
2. US3 → US4 (P2).
3. US6 → US7 (P3).
4. Phase 10: deployment, probes and acceptance, then the rename.

Each story is independently testable; the code merges as one change (Constitution III).

## Notes

- [P] tasks touch different files and have no dependency on incomplete tasks.
- Owner-only steps: T094 (approval and apply), T107, T108 and T110. Before implementation: adopt constitution 2.3.0 with `/speckit-constitution` (maintainer approval); T086 verifies it.
- Do not merge other PRs between T108 and T109.

## Phase 11: Convergence

- [X] T115 Reconcile the inactivity goodbye start with the requester: either record the 3 s lead of T114 (`INACTIVITY_LEAD` in `services/session_end.py`, needed because int's admission gates refuse from the idle limit minus the clock skew) as an FR-020 outcome note in `specs/008-allegro-platform-hardening/spec.md`, or start the goodbye at the idle limit by keeping the gates open until the closing write lands, with a regression test, and update `docs/conversation-endpoints.md` and research R9 to match, per FR-020 (contradicts) *(Done on 2026-12-07: the requester kept the 3 s lead; FR-020 outcome note in spec.md, R9 and the server-side end diagram in `docs/conversation-endpoints.md` updated. No code change.)*
- [X] T116 In `code/backend/src/caller_runtime/api/voice.py`, record a lost GPT-Live connection as failure `live_connection` even when the slot watcher finishes before or together with the relay task (today `AdmissionError("terminal")` makes it `other`), and make `test_five_failing_voice_tests_free_every_slot_within_thirty_seconds` in `code/backend/tests/load/test_slot_release_capacity.py` deterministic with a regression test that fails without the change, per FR-029 (partial) *(Done on 2026-12-07: `GptLiveSession` and `SpeechSegments` expose `lost` (the GPT-Live transport failed or the provider closed the session, not a fence, retirement or expiry), and the voice handler names an `AdmissionError("terminal")` as `live_unavailable` when GPT-Live was lost, whichever task reported the fence first. `test_a_lost_live_connection_is_named_even_when_the_watcher_sees_the_fence_first` in `tests/integration/test_slot_release_failures.py` recorded `other` without the change; backend 1083 passed, the load tests passed 8 of 8 runs.)*
