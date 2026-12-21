# Tasks: Test Lab conversation

[Spec](spec.md) · [Plan](plan.md) · [UI contract](contracts/test-lab.md) · [Fixture matrix](quickstart.md)

After Enhanced review and explicit intent approval only. Application paths
below are relative to `code/management/`; `docs/` is at the repository root.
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

- [ ] T001 [P] Pin existing `/test` content, access, aliases and load binding for both unmodified registries in `tests/unit/test_frame_components.py` before adding a candidate. Check + Test: default export and plain v2 retain the old console; browser and display settings cannot select a redesign (FR-001, FR-009).
- [ ] T002 [P] Cover missing cases in `tests/contract/test_browser_tests.py` for the role/switch matrix across availability, ticket, socket and data access; reuse the existing owner, second-tab, five-slot, origin, CSRF and snapshot checks. Check + Test: unauthorized calls fail without data and no excess admission occurs (FR-001, FR-008, SC-001).

## Phase 2: Foundation — isolated, accessible mount

- [ ] T003 Test the candidate registry and layout first in `tests/unit/test_frame_components.py` and `tests/browser/test_test_lab.py`. Add a lazy candidate binding factory in `management_app/page_registry.py` returning `management_app/pages/test_lab.py` content with `TestConsoleState.enter_view`. Do not select it yet. Use the existing authorization guard, notices and shared header, controls, tabs and empty states; test rendered markup in isolation. Check + Test: reachable documented modules, role denial, keyboard focus and responsive shell structure without changing existing exports (FR-001, FR-009).

## Phase 3: US1 — keyboard Text (P1, first demonstrable slice)

Independent check: open the isolated page, send a multiline message and read the formatted reply without a microphone.

- [ ] T004 [US1] In `tests/browser/test_test_lab.py` test authorized idle/reload, first send, repeated starts, multibyte limits, IME, Space, Shift+Enter, empty input and wrong-channel actions first. Wire `management_app/pages/test_lab.py`, `management_app/components/live_audio.py`, `management_app/components/live_audio_js.py` and candidate-only `management_app/components/test_lab_js.py` to one engine. Bind only in `tests/editor_app.py`'s local v2 copy; adapt the candidate heading, Text start and departure checks in `tests/browser/test_frame.py` together. Respect [data-model.md](data-model.md) `Session.identity`, `Session.mode` and `Intent.firstSend`. Check + Test: no implicit start or mic, one valid submit after ready, no overlap and intact legacy exit notice (FR-001–003, SC-001).
- [ ] T005 [US1] Test streaming, greeting, safe and hostile formatting, handover, attribution fallback, scrolling, notices and boundary overflow in `tests/browser/test_test_console_formatting.py` and `tests/browser/test_test_lab.py`. Implement the candidate session bar, thread and separate completion region in `management_app/pages/test_lab.py` and `management_app/components/test_lab_js.py` using [data-model.md](data-model.md) `Session.display`, `Thread.rows` and `Thread.replies`. Check + Test: no ID or extra lookup, one announcement per completed row even after formatting, stable scroll and bounded content (FR-003, FR-005, FR-006, FR-008, SC-002).

## Phase 4: US2 — Voice and local controls (P1)

Independent check: use simulated speech, then deny permission and recover to Text.

- [ ] T006 [US2] Test permission ordering, late permission, recording probe failure, fresh opt-in, device fallback, Space focus exclusions and both mutes in `tests/browser/test_test_lab.py` before connecting the mic, device popover and recording controls in `management_app/pages/test_lab.py` and `management_app/components/test_lab_js.py`. Check + Test: no voice ticket on denial, Text remains usable, no retained consent or mute commands, transcripts and playback pacing continue (FR-002, FR-004, FR-008, SC-001–002).
- [ ] T007 [US2] Add deterministic clock and synthetic PCM tests in `tests/unit/test_test_console.py` and `tests/browser/test_test_lab.py` before implementing [data-model.md](data-model.md) `Voice.openRow`, `Voice.deadline` and `Voice.peaks` in `management_app/components/test_lab_js.py` with validated event/frame hooks in `management_app/components/live_audio_js.py`. Use the #128 waveform and duration presentation. Check + Test: the [timing matrix](quickstart.md) passes including deadline races, rearming, speaker and end flush, no repeats, no audio retention, no new protocol events (FR-004–006, FR-008, SC-002).

## Phase 5: US3 — review End and start fresh (P1)

Independent check: cancel and confirm replacement in each direction; inspect the stopped thread, then leave.

- [ ] T008 [US3] Test End, service goodbye, expiry, device loss, navigation, hide, cached return, revocation and pending/failed cleanup in `tests/browser/test_test_lab.py` and `tests/unit/test_test_console.py`. Separate candidate media disposal from normal read-only display and final purge in `management_app/components/live_audio_js.py` and `management_app/components/test_lab_js.py`. Check + Test: stop promptly, freeze [data-model.md](data-model.md) `Session.display` only on confirmed normal end, preserve reasons, clear private data on departure and ignore stale events (FR-006–008, SC-003).
- [ ] T009 [US3] Test New session from idle, ended and active states, Cancel/Escape, focus return, repeated confirmation and delayed or missing receipts in `tests/browser/test_test_lab.py`. Add the channel chooser and confirmation to `management_app/pages/test_lab.py` and serialize [data-model.md](data-model.md) `Intent.replacement` in `management_app/components/test_lab_js.py`. Check + Test: both directions preserve the current test on cancel and create one fresh identity after complete cleanup only, with fresh voice consent and no inherited content (FR-002, FR-004, FR-007, SC-003).

## Phase 6: Cross-cutting verification and guidance

- [ ] T010 [P] Complete the [fixture matrix](quickstart.md) in `tests/browser/test_test_lab.py` and `tests/unit/test_frame_components.py` for both themes, keyboard, reduced motion, responsive boundaries, privacy markers, expiry and rollback. Check + Test; compare base/head settings, exports and all environment bindings per quickstart: unchanged shipped behavior, no new live effects or sensitive output. Block on any missing proof (FR-001–009, SC-001–003).
- [ ] T011 [P] Update `docs/configuration-guide.md`, `docs/management-frontend.md` and `docs/testing.md` with the isolated page, accessible controls, flow diagram, announcement example, privacy, cleanup/retry and rollback. Docs: valid links and rendered diagram; manually verify guidance distinguishes current Stop from candidate End, contains no activation step and assigns actual device and screen-reader checks to the page owner before release.

## Dependencies and delivery

T001 and T002 → T003 → T004 → T005 → T006 → T007 → T008 → T009 → T010 and T011.
The independent pairs touch separate files. Within each story the bridge
and browser tests overlap, so serialize commits; parallelize only read-only
case preparation (US1 markup/input, US2 timing/media, US3 cleanup/focus).
Demonstrate Text first, then Voice, then replacement. All three and the
cross-cutting evidence are required for merge; none authorizes rollout.
