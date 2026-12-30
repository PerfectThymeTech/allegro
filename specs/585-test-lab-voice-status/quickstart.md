# Quickstart: check the voice status

Everything runs locally with a stand-in for the voice model. No Azure access is needed. In a new
environment, first run `<ci> prepare` and `<ci> frontend`, where `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`.

```bash
uv run --directory code/backend --no-sync python -m pytest -q \
  tests/unit/test_connection_contract.py tests/integration/test_request_status.py \
  tests/integration/test_turn_timing.py tests/contract/test_voice_endpoint.py
uv run --directory code/management --no-sync python -m pytest -q \
  tests/unit/test_request_status.py tests/unit/test_turn_timing.py tests/unit/test_backend_connection.py \
  tests/integration/test_live_composition.py tests/browser/test_lab_voice_status.py \
  tests/browser/test_lab_voice_bars.py tests/browser/test_test_lab.py tests/browser/test_test_page.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| One voice test shows Listening, Hearing you, Checking, Speaking and Muted, each in time | FR-001 to FR-003, SC-001 |
| "Checking" has no seconds at 3.0 s, shows "3 s" just after that, and goes on counting after a remark | FR-004, SC-002 |
| The end of a request 1.3 seconds before the answer sounds: no "Listening" in between | FR-003 |
| A pause of 500 ms between words changes nothing, and silent packets aren't "Speaking" | FR-003, edge cases |
| Muted during a request: "Checking 7 s, muted". Muted replies still show "Speaking" | FR-001, FR-002 |
| The invisible region gets only the announcements of FR-007, never a number | FR-007, SC-004 |
| The status sends nothing to the server, and writes nothing to the browser's storage or console | FR-008, FR-010 |
| Bars follow the microphone, stand still when muted, and don't move with reduced motion | FR-005, FR-006, SC-003 |
| Light, dark and 320 px: Axe finds nothing, and the controls stay in place | FR-006, SC-003 |
| Answered, failed and dropped requests: one start and one end while the call goes on. Without the setting: none | FR-009, FR-012, SC-006 |
| The previous test page and text tests pass unchanged | FR-009, SC-005 |

In `int`, after the runtime and then the console are deployed: start a voice test, say a sentence quietly
and one normally, ask something that takes long, and mute while waiting. If "Hearing you" doesn't show for
a quiet voice, or shows without one, change the level constant.
