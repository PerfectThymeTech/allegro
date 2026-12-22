# Tasks: Test Lab conversation

[Spec](spec.md) · [Plan](plan.md) · [UI contract](contracts/test-lab.md) · [Fixture matrix](quickstart.md)

Only after explicit intent approval with both independent reviews completed
or explicitly deferred under the [fixture-only proposal](plan.md#constitution-check).
No deferral is assumed. Stop if isolation or reversibility is uncertain.
Paths are relative to `code/management/` except root `code/tools/` and `docs/`.
Do not edit shipped modules, registries, assets or environment settings.
One green commit per task. Write failing assertions first, demonstrate the
gap, then make them pass in that task. Preserve existing legacy tests.
Record observed results against the revision in ledger history or the PR.

Run the named checks from the root with prepared environments, sequentially:

- **Check**: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py check`
  (source: [testing](../../docs/testing.md), including strict production module reachability, types and tokens where applicable).
- **Test**: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  (source: [management tests](../../docs/testing.md#running-management-tests); includes browser hosts and legacy regressions).
- **Docs**: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`
  (source: [Project checks](../../.github/workflows/ci.yml); links resolve and Mermaid renders).

## Phase 1: Setup — preserve the shipped baseline

- [X] T001 [P] Pin existing `/test` content, access, aliases and load binding for every shipped registry in `tests/unit/test_frame_components.py`. Extend upgrade and rollback coverage in `tests/contract/test_entrypoint.py` per the [inactivity matrix](quickstart.md#inactivity-before-merge). Check + Test: default, legacy and plain v2 including the simulated `int` shell retain the old console or baseline refusal; browser and display settings cannot select a redesign (FR-001, FR-009).
- [X] T002 [P] Cover missing cases in `tests/contract/test_browser_tests.py` for the role/switch matrix across availability, ticket, socket and data access; reuse the existing owner, second-tab, five-slot, origin, CSRF and snapshot checks. Check + Test: unauthorized calls fail without data and no excess admission occurs (FR-001, FR-008, SC-001).

## Phase 2: Foundation — isolated, accessible mount

- [X] T003 Test an isolated registry copy and layout first in `tests/unit/test_frame_components.py`. Define the fixture binding in `tests/lab_page.py` with `TestConsoleState.enter_view`, existing authorization guard, notices, shared header, controls, tabs and empty states. Do not select it yet. Check + Test: only the copy's `test` binding differs; rendered markup preserves denial, focus order and responsive shell structure without changing exports (FR-001, FR-009).

## Phase 3: US1 — keyboard Text (P1, first demonstrable slice)

Independent check: open the isolated page, send a multiline message and read the formatted reply without a microphone.

- [X] T004 [US1] Test host selection in `code/tools/tests/test_smoke.py` and `tests/browser/test_test_lab.py` first. Pass a default-off fixture input from `code/tools/scripts/smoke.py` to `tests/editor_app.py` for both compile and serve. Require explicit true, local mode and synthetic v2; reject invalid opt-in or live mode. Preserve plain v2 tests in `tests/browser/test_frame.py`.
  Test authorized idle/reload, focus, first send, repeated starts, multibyte limits, IME, Space, Shift+Enter, empty input, wrong-channel actions and departure before wiring `tests/lab_page.py` and `tests/lab_audio_js.py` to one unchanged engine. Respect [data-model.md](data-model.md) `Session.identity`, `Session.mode` and `Intent.firstSend`. Check + Test: only the opted-in host changes, no implicit start or mic, one valid submit after ready, no overlap and intact exit notice (FR-001–003, FR-009, SC-001).
- [X] T005 [US1] Test streaming, greeting, safe and hostile formatting, handover, attribution fallback, scrolling, notices and boundary overflow in `tests/browser/test_test_console_formatting.py` and `tests/browser/test_test_lab.py`. Implement the candidate session bar, thread and separate completion region in `tests/lab_page.py` and `tests/lab_audio_js.py` using [data-model.md](data-model.md) `Session.display`, `Thread.rows` and `Thread.replies`. Check + Test: authorized name or neutral label, no ID or extra lookup, one announcement per completed row even after formatting, stable scroll and bounded content (FR-003, FR-005, FR-006, FR-008, SC-002).

## Phase 4: US2 — Voice and local controls (P1)

Independent check: use simulated speech, then deny permission and recover to Text.

- [X] T006 [US2] Test permission ordering, late permission, recording probe failure, fresh opt-in, device fallback, Space focus exclusions and both mutes in `tests/browser/test_test_lab.py` before connecting the simulated mic, device popover and mock recording controls in `tests/lab_page.py` and `tests/lab_audio_js.py`. Check + Test: no voice ticket on denial, Text remains usable, no retained consent or mute commands, transcripts and playback pacing continue (FR-002, FR-004, FR-008, SC-001–002).
- [X] T007 [US2] Add deterministic clock and synthetic PCM tests in `tests/unit/test_test_console.py` and `tests/browser/test_test_lab.py` before implementing [data-model.md](data-model.md) `Voice.openRow`, `Voice.deadline` and `Voice.peaks` in `tests/lab_audio_js.py` using validated events and frames from the existing engine. Use the #128 waveform and duration presentation. Check + Test: the [timing matrix](quickstart.md) passes including one second since last new text, deadline races, rearming, speaker and end flush, no repeats, no audio retention, no new protocol events (FR-004–006, FR-008, SC-002).

## Phase 5: US3 — review End and start fresh (P1)

Independent check: cancel and confirm replacement in each direction; inspect the stopped thread, then leave.

- [X] T008 [US3] Test End, service goodbye, expiry, device loss, navigation, hide, cached return, revocation and pending/failed cleanup in `tests/browser/test_test_lab.py` and `tests/unit/test_test_console.py`. Separate candidate media disposal from normal read-only display and final purge in `tests/lab_audio_js.py`. Check + Test: stop promptly, freeze [data-model.md](data-model.md) `Session.display` only on confirmed normal end, preserve reasons, purge even ended views and announcements on departure or revocation and ignore stale events (FR-006–008, SC-003).
- [X] T009 [US3] Test New session from idle, ended and active states, Cancel/Escape, focus return, repeated confirmation and delayed or missing receipts in `tests/browser/test_test_lab.py`. Add the channel chooser and confirmation to `tests/lab_page.py` and serialize [data-model.md](data-model.md) `Intent.replacement` in `tests/lab_audio_js.py`. Check + Test: both directions preserve the current test on cancel and create one fresh identity after complete cleanup only, with fresh voice consent and no inherited content (FR-002, FR-004, FR-007, SC-003).

## Phase 6: Cross-cutting verification and guidance

- [X] T010 [P] Complete the [fixture matrix](quickstart.md) in `tests/browser/test_test_lab.py` and `tests/unit/test_frame_components.py` for both themes, keyboard, reduced motion, responsive boundaries, privacy markers, expiry and teardown. Run Check + Test and the quickstart frontend export. Compare packages, registry bindings, exports, server and environment configuration through upgrade and rollback for every row including `int` v2. Require unchanged shipped behavior and no new live effects or sensitive output. Block on missing proof (FR-001–009, SC-001–003).
- [X] T011 [P] Update `docs/configuration-guide.md`, `docs/management-frontend.md` and `docs/testing.md` with the isolated page, accessible controls, flow diagram, announcement example, privacy, cleanup/retry and rollback. Docs: valid links and rendered diagram; manually verify guidance distinguishes current Stop from candidate End, contains no activation step and assigns actual device and screen-reader checks to the page owner before release.

## Dependencies and delivery

T001 and T002 → T003 → T004 → T005 → T006 → T007 → T008 → T009 → T010 and T011.
The independent pairs touch separate files. Within each story the bridge
and browser tests overlap, so serialize commits; parallelize only read-only
case preparation (US1 markup/input, US2 timing/media, US3 cleanup/focus).
Demonstrate Text first, then Voice, then replacement. All three and the
cross-cutting evidence are required for merge; none authorizes rollout.

## Phase 7: Convergence

- [X] T012 [US3] Preserve the service ending reason when the thread cannot fit another notice per FR-007, FR-008 and SC-003 (partial). First reproduce the missing reason in `tests/browser/test_test_lab.py` with a confirmed service ending at 128 rows and with insufficient space in the 256 KiB budget. In `tests/lab_audio_js.py` and, if needed, `tests/lab_page.py`, show the existing public reason once even when a status row cannot fit, without changing the shared engine. Check + Test: the bounded read-only thread, goodbye and final time survive, no turn is reannounced, ordinary endings do not duplicate the reason, and replacement or departure clears it.
