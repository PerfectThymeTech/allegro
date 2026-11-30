# Quickstart: Validating Allegro platform hardening

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

## 0. Prerequisites

- A working copy with the local environment from `docs/setup.md` (`.venv` per application; `code/.local/feeds.ps1` for the package feeds).
- For int steps: owner approval, a deployed build of this feature, and Log Analytics access as in `docs/runbooks/monitoring.md`.
- A published int configuration in which every community has a description. Check it before the runtime deployment: open each community in the editor; once management with this feature is deployed, saving the draft unchanged runs the new check (FR-012).

## 1. Probes

Probes P1 and P3 run against int like the feature 007 probes: inside the int runtime container, with owner approval, using `/app/.venv/bin/python`. P4 is a manual listening check on the Test page. Record the results under R14 in [research.md](research.md).

| Probe | When | How | Pass |
|-------|------|-----|------|
| P1 | Right after the infrastructure apply of the model change | `python code/tools/scripts/probes/text_model_compat.py` (10 calls with low effort, one function tool, one handoff, `max_output_tokens`, `store=false`) | All accepted; first-token p50 and p90 recorded next to the 6.1 baseline. Otherwise roll back ([contracts/delivery.md](contracts/delivery.md#text-model-int-environment-file)). |
| P2 | First implementation step, on the feature branch | Push with Python 3.15 pins; watch CI, `images.yml` builds (no push on a branch) and audits | All green on 3.15 for runtime, management and e2e; otherwise the failing application falls back to 3.14 and the gap is recorded |
| P3 | After the voice changes reach int | `python code/tools/scripts/probes/wait_feedback_timing.py --delays 5,15,25 --languages en,de` (synthetic delegations with controlled delays against GPT-Live) and `--goodbye` | First remark within 5 s in 6 of 6 runs; no remark repeated word for word; German remarks in German; goodbye written and spoken within 15 s |
| P4 | int acceptance, after the deployment (manual) | Test page with loudspeakers: five waits of about 25 s, in English and German; speak over the sound in two of them | Keep the waiting-sound sentence only if: soft and wordless in 5/5; no sound text in the transcript; stops within about 1 s on the answer and on caller speech; no caller transcript while silent. Otherwise remove it (research R11). |

## 2. Automated tests (CI)

Runtime (`code/backend`): `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`

| Test file | Covers | Requirements |
|-----------|--------|--------------|
| `tests/integration/test_slot_release_failures.py` (new) | One case per failure kind (voice start, Live connection, unconfirmed end, model call, state store, browser, restart, cleanup) in voice and text; a new test by the same manager is admitted within 30 s on a fake clock; no operator action | FR-015–FR-017, SC-001, SC-002 |
| `tests/unit/test_admission.py` | `renew_idle`, `heartbeat`, `begin_closing`, `fencedAt`, `released_unconfirmed` evidence, writes of a released session refused | FR-016, FR-018 |
| `tests/unit/test_recovery.py` | Sweep: fenced ≥ 20 s, stale owner ≥ 20 s, live owner untouched, manual recovery rules | FR-015, G5 |
| `tests/unit/test_conversation_slot.py` (new) | Authority 1.1.0 and 1.0.0 load; `closing` and `closeBy` invariants; `fencedAt` | FR-020, G6 |
| `tests/integration/test_voice_session_end.py` (new) | Idle goodbye at the limit within 15 s; time-limit goodbye before `expiresAt`; Goodbye agent text vs fallback after 5 s; `closeBy` reached → not delivered; wait cancelled with the "could not finish" note; caller audio not forwarded while closing; broken connection and restart end without goodbye; `ended` codes; the goodbye is in the shared history and relayed as assistant transcript | FR-019–FR-023, SC-003 |
| `tests/unit/test_listening_state.py` (new) | Busy and listening from delegations, output and playback; idle renewed on busy → listening and every 10 s while busy; a 30 s wait with a 30 s idle limit starts no goodbye | FR-019 (idle), edge cases |
| `tests/unit/test_wait_feedback.py` (new) | First remark at 2.5 s, then every 10 s; agent progress restarts the timer; no remark while the caller or GPT-Live speaks words; cue rotation without repeats; end reasons; budget end | FR-024, FR-025, FR-028 |
| `tests/integration/test_voice_wait_feedback.py` (new) | Remarks are appended as commentary with the delegation id during a scripted wait, stop at the answer, are cancelled at a time-limit closing, and give way to the failure line | FR-024, FR-028 |
| `tests/contract/test_voice_endpoint.py` | New `ended` codes; 10 s client silence ends the test; Live ping 10 s | FR-022 |
| `tests/unit/test_delegation_update.py` | No name fallback; description always used | FR-013 |
| `tests/unit/test_configuration_cache.py` | Blank description in a stored revision still loads | FR-014 |
| `tests/contract/test_modality_defaults.py` | The waiting-sound sentence in the shipped voice platform rules | FR-026 |
| `tests/unit/test_observability.py` | `test.slot`, `test.session.end`, `test.wait`, `test.cleanup` `unconfirmed`: closed sets, no content | FR-029 |
| `tests/load/test_slot_release_capacity.py` (new) | 5 concurrent voice sessions with waits, goodbyes and injected failures at the slot limit; every slot released within 30 s; authority conflicts retried; no extra refusals | Constitution VI, SC-001 |
| `tests/unit/test_live_settings.py` | Text deployment name `gpt-6.2-sol` accepted | FR-001 |

Management (`code/management`): `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --deselect tests/integration/test_foundation_recovery.py`, then `git checkout -- code/management/reflex.lock`.

| Test file | Covers | Requirements |
|-----------|--------|--------------|
| `tests/contract/test_configuration_api.py` | Blank description refused on save and publish, naming each community | FR-012, SC-008 |
| `tests/browser/test_configuration_editor.py` | "Description (required)" label and `aria-required`; error under the field | FR-012 |
| `tests/unit/test_default_prompts.py` | The waiting-sound sentence in the voice platform rules, byte-equal with the runtime copy | FR-026, FR-027 |
| `tests/browser/test_test_page.py` | `ended` status rows; the goodbye shown as an assistant row | FR-022 |
| `tests/integration/test_live_test_console.py`, `tests/unit/test_test_console.py` | Relay passes the new `ended` codes; older runtime frames still accepted | Rollout |
| `tests/browser/test_frame.py`, `tests/unit/test_frame_components.py` | Header, logo, browser titles and sign-in page show "Allegro" | FR-007 |

Tools (`code/tools`): `uv run --project code/tools --locked pytest -q`

| Test file | Covers | Requirements |
|-----------|--------|--------------|
| `tests/test_terraform_delivery.py` | Repository ID check; API URLs from `GITHUB_REPOSITORY` under both names | FR-009 |
| `tests/test_static_checks.py` | New check: "Caller AI" appears nowhere outside `specs/` and `docs/acceptance/`; the checker and its tests never contain the name literally | SC-007 |
| `tests/test_run_pester.py` + `Set-DeploymentFederation.Tests.ps1` (new) | Preview changes nothing; add and remove are idempotent; conflicting subject stops | FR-009, Constitution VIII |

Infrastructure: `verify_terraform.py check` runs `model_access.tftest.hcl` and `composition.tftest.hcl` with the new and the rollback model values, and the new query alert.

Full checks: `. .\code\.local\feeds.ps1; Remove-Item Env:UV_DEFAULT_INDEX -ErrorAction SilentlyContinue; uv run --project code/tools --locked python code/tools/scripts/ci.py check`, `verify_docs.py`, and `audit_dependencies.py --images` (SC-006).

## 3. Dependencies and security (SC-006)

1. `uv tree --outdated --depth 1 --frozen --project code/<app>` lists only packages that are in the dependency record.
2. The record in `docs/library-decisions.md` covers every version kept back, Python 3.14 for `code/tools` included.
3. `audit_dependencies.py --images` passes with no finding outside `code/dependency-mirror-gaps.yaml`.
4. GitHub: 0 open Dependabot alerts; every open code and secret scanning alert is fixed or listed in `docs/security.md` with owner and review date.

## 4. Acceptance on int

Run after the management and runtime deployments and P1.

| Run | Steps | Pass |
|-----|-------|------|
| Failure release (SC-001, SC-002) | Voice and text, each: (a) close the browser tab mid-test; (b) disconnect the network for 20 s; (c) restart the runtime revision during a test (`az containerapp revision restart`). Each time, start a new test with the same manager. Then run the alert query of [observability.md](contracts/observability.md#alert-slot-release-above-30-s-sc-001) over these runs. | A new test starts within 30 s of the failure in 6 of 6 runs; `test.slot` shows `slot_release_seconds ≤ 30`; no "Another test is active" message; the alert query returns the expected rows (none above 30 s) |
| Idle goodbye (SC-003) | Voice, idle limit 30 s: ask one question, then stay silent | No goodbye during the wait or the answer; the goodbye starts about 30 s after the answer ends and is heard in full; status row "no response"; `test.session.end` `inactivity`, `delivered` |
| Time-limit goodbye (SC-003) | Voice: keep a conversation going until the limit; once, ask a slow question about 30 s before the end | The goodbye is heard in full before 600 s; in the slow case it says the request could not be finished; `time_limit`, `delivered` |
| Waits (SC-004) | Voice: three requests whose answers take noticeably long (P3 covers the controlled 5/15/25 s timing); once in German | A remark within 5 s; varied remarks every 10 s; German remarks in German. The waiting sound is judged by P4. |
| Model (SC-005) | Feature 007 acceptance set A1–A9 by voice and by text | Every scenario that passed in feature 007 passes; no `work_deadline_exceeded` |
| Name (SC-007) | Open every management page and the sign-in page; read README and `docs/` | "Allegro" everywhere; static check green |
| Rename (SC-007) | The steps in [contracts/delivery.md](contracts/delivery.md#rename-steps-runbook-docsrunbooksterraform-deliverymd-renaming-the-repository) | CI green on `main` of `allegro`; images published to the existing path; int plan and apply succeed; old subject removed |
| Descriptions (SC-008) | Editor: clear one community's description and publish | Refused, naming the community |
