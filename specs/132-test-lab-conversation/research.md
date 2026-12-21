# Design decisions: Test Lab conversation

Baseline: `4dea47d`, [#132](https://github.com/PerfectThymeTech/allegro/issues/132)
and the [three answers](spec.md#clarifications). Findings from source inspection,
not evidence of implementation or live qualification.

| Decision | Evidence and alternative rejected |
| --- | --- |
| Bind the candidate only in the local v2 editor fixture. | `management_app/page_registry.py` uses `_test` for both `V2` and its legacy projection. `tests/editor_app.py` already copies the registry for synthetic export and serving. Changing `_test`, or gating on shell selection alone, could change the shipped console or accidentally release the page with [#295](https://github.com/PerfectThymeTech/allegro/issues/295), which covers only the shell. |
| Keep a single `CallerTestEngine` per mount. | `components/live_audio_js.py` validates and sequences events and owns Web Audio, credits and teardown. Use candidate-only rendering and control bindings around that engine, not a second socket, a second protocol parser or content in Reflex state. `start()` purges the previous view; hold one validated first send separately until `ready`. `adapters/text_relay.py` queues early input behind the greeting; never send a second opener. |
| Use neutral attribution when no authorized match exists. | `ready` and `agent.changed` carry identifiers, not names. No name source is guaranteed. Never fetch editor configuration, infer from draft data or extend the event schema. Re-evaluate on handover rather than leaving the previous name. |
| Close voice **display** rows on the agreed boundary. | [Timed fragments](../../docs/configuration-guide.md#speech-device-and-buffer-behavior) do not prove a completed utterance. Waiting for a different speaker can leave the last reply silent. Use the [human decision](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7897162907), not audio silence or a new runtime event. Text has `text.completed`; later formatting must not speak again. |
| Summarize levels locally, without replay. | [#128](../128-charts-audio-visuals/contracts/visuals.md) supplies a decorative waveform and duration, not live samples. Use its layout with browser-local updates, not real peaks passed to Python. Fragments and PCM are not guaranteed to align; show duration alone when levels are unavailable rather than fabricate a waveform. |
| Separate normal End from departure. | `stop()` purges messages today; `finish()` already keeps service goodbyes. Keep only the bounded rendered thread on normal End while the authorized view remains. Copying it into another store extends its lifetime. Socket close and the [30 s recovery target](../../docs/runbooks/scaling.md#slot-release-after-a-failure) are not cleanup receipts. |

Source paths above are under `code/management/` (application modules under
`management_app/`). Preserve [recording controls](../../docs/configuration-guide.md#optional-test-recording)
and [the existing formatting allowlist](../../docs/library-decisions.md).

## Fixture isolation

At `4dea47d`, [the local runner](../../code/tools/scripts/smoke.py) and
[editor host](../../code/management/tests/editor_app.py) reject non-local
mode. The runner gives the same disposable fixture to export and server.
Require an explicit true test-only input plus valid synthetic v2 settings;
missing or false keeps the original binding, malformed or incompatible
opt-in fails closed. Never select by shell, environment, URL, role or client.

The [wheel](../../code/management/pyproject.toml) packages `management_app`;
the [image context](../../code/management/.dockerignore) excludes tests and
the [build](../../code/management/Dockerfile) exports the application without
the test host. The earlier lazy factory and shared engine edits would ship
even if unselected. Instead, compose the existing `LiveAudio.add_custom_code`
inputs in the test component and specialize only that engine instance's
presentation. Keep the original console's Stop and purge behavior intact.
This supports proposing Constitution X for the fixture, not for a live page.
Recheck packaging, selectors and the [environment baseline](../../docs/environments.md#console-v2-display-settings)
at the actual merge revision; a shell change is not proof of page isolation.
